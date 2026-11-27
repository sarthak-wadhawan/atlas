"""Local Atlas auth gateway: Supabase Auth, PKCE, opaque in-memory sessions.
Provider tokens never enter browser JS or browser storage. Loopback HTTP only.
"""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
import uuid
from http.cookies import SimpleCookie, CookieError
from urllib import request, parse, error
from market_events import setting
import cloud_store

SESSION_COOKIE = 'atlas_session'
FLOW_COOKIE = 'atlas_flow'
SESSION_TTL = 86400
FLOW_TTL = 3600
LOCK = threading.RLock()
SESSIONS = {}
FLOWS = {}

class AuthError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message); self.status = status

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = request.build_opener(NoRedirect())

def config():
    url = setting('SUPABASE_URL').rstrip('/')
    key = setting('SUPABASE_PUBLISHABLE_KEY')
    if not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co', url) or not key.startswith('sb_publishable_'):
        raise AuthError('Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in .env.', 503)
    return url + '/auth/v1', key

def provider(path, body=None, *, token=None, method=None):
    base, key = config()
    headers = {'apikey': key, 'Accept': 'application/json'}
    if token: headers['Authorization'] = 'Bearer ' + token
    data = None
    if body is not None:
        data = json.dumps(body).encode(); headers['Content-Type'] = 'application/json'
    req = request.Request(base+path, data=data, headers=headers, method=method or ('POST' if data is not None else 'GET'))
    try:
        with OPENER.open(req, timeout=15) as res:
            raw = res.read(1_000_001)
        if len(raw)>1_000_000: raise AuthError('Invalid authentication response.',502)
        return json.loads(raw) if raw else {}
    except error.HTTPError as exc:
        if exc.code == 429: raise AuthError('Too many attempts. Please try again later.',429) from None
        if exc.code >= 500: raise AuthError('Authentication service unavailable. Try again later.',502) from None
        if exc.code in (400,401,403,422):
            raise AuthError('Authentication could not be completed. Check your credentials or request a new link.',401) from None
        raise AuthError('Authentication request failed.',502) from None
    except (OSError, ValueError):
        raise AuthError('Unable to connect to Supabase. Check your connection.',502) from None

def cookie_value(header, name):
    try:
        cookies=SimpleCookie(); cookies.load(header or '')
        value=cookies[name].value if name in cookies else ''
        return value if re.fullmatch(r'[A-Za-z0-9_-]{32,100}',value) else ''
    except CookieError: return ''

def cookie(name, value, ttl):
    # HTTP is intentionally loopback-only; production requires HTTPS + Secure.
    return f'{name}={value}; Path=/; Max-Age={ttl}; HttpOnly; SameSite=Lax' + ('; Secure' if cloud_store.enabled() else '')

def prune():
    now=time.time()
    for items in (SESSIONS,FLOWS):
        for key in list(items):
            if items[key]['deadline']<=now: items.pop(key,None)

def safe_next(value):
    return value if isinstance(value,str) and value in ('stocks','analyze','news') else 'stocks'

def new_flow(kind, next_view, old=''):
    fid=secrets.token_urlsafe(32); verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    if cloud_store.enabled():
        cloud_store.save_flow(fid, {'verifier':verifier,'kind':kind,'next':safe_next(next_view),'deadline':time.time()+FLOW_TTL},old)
        return fid, {'code_challenge':challenge,'code_challenge_method':'s256'}
    with LOCK:
        prune(); FLOWS.pop(old,None)
        if len(FLOWS)>=1000: raise AuthError('Too many pending sign-ins.',429)
        FLOWS[fid]={'verifier':verifier,'kind':kind,'next':safe_next(next_view),'deadline':time.time()+FLOW_TTL}
    return fid, {'code_challenge':challenge,'code_challenge_method':'s256'}

def drop_flow(fid):
    if cloud_store.enabled():
        cloud_store.delete('atlas_oauth_flows',fid); return
    with LOCK: FLOWS.pop(fid,None)

def consume_flow(fid):
    if cloud_store.enabled():
        flow=cloud_store.consume_flow(fid)
    else:
        with LOCK:
            prune(); flow=FLOWS.pop(fid,None)
    if not flow: raise AuthError('Sign-in link expired or opened in a different browser. Please start again.',401)
    return flow

def user_from_provider(token):
    user=provider('/user',token=token)
    try:
        uid=str(uuid.UUID(user['id']))
        email=user.get('email') or ''
    except (KeyError,ValueError,TypeError,AttributeError): raise AuthError('Invalid account identity.',502) from None
    return {'id':uid,'email':str(email)}

def session_data(payload):
    try:
        access=payload['access_token']; refresh=payload['refresh_token']; expires=int(payload['expires_in'])
        if not isinstance(access,str) or not access or not isinstance(refresh,str) or not refresh or expires<=0: raise ValueError()
    except (KeyError,TypeError,ValueError): raise AuthError('Supabase did not return a session.',502) from None
    return {'access':access,'refresh':refresh,'expires':time.time()+min(expires,86400),'user':user_from_provider(access)}

def create_session(payload, old='', recovery=False):
    session=session_data(payload); sid=secrets.token_urlsafe(32)
    session.update(deadline=time.time()+SESSION_TTL,recovery=recovery)
    if cloud_store.enabled():
        cloud_store.save_session(sid,session,old)
        return sid
    with LOCK:
        prune(); SESSIONS.pop(old,None)
        if len(SESSIONS)>=1000: raise AuthError('Too many active sessions.',429)
        SESSIONS[sid]=session
    return sid

def get_session(sid):
    if not sid: return None
    if cloud_store.enabled(): return cloud_store.get_session(sid)
    with LOCK:
        prune(); session=SESSIONS.get(sid)
        if not session: return None
        if session['expires'] <= time.time()+20:
            try:
                fresh=session_data(provider('/token?grant_type=refresh_token',{'refresh_token':session['refresh']}))
                if fresh['user']['id'] != session['user']['id']: raise AuthError('Account identity changed.',401)
                session.update(fresh)
            except AuthError as exc:
                if exc.status==401: SESSIONS.pop(sid,None); return None
                raise
        return dict(session)

def require_user(sid):
    session=get_session(sid)
    if not session or session['recovery']: raise AuthError('Sign in to continue.',401)
    return session['user']['id']

def logout(sid):
    if cloud_store.enabled(): session=cloud_store.drop_session(sid)
    else:
        with LOCK: session=SESSIONS.pop(sid,None)
    if session:
        try: provider('/logout?scope=local',{},token=session['access'])
        except AuthError: pass # Local session always invalidated, even when provider is offline.

def email_address(value):
    if not isinstance(value,str) or len(value)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value.strip()):
        raise AuthError('Enter a valid email address.')
    return value.strip()

def password(value, new=False):
    if not isinstance(value,str) or len(value)>1024 or len(value)<(8 if new else 1):
        raise AuthError('Use at least 8 characters for your password.' if new else 'Enter your password.')
    return value

def start(kind, data, origin, old_flow, old_session):
    """Return JSON payload and cookies. Callback is restricted to known local origin."""
    next_view=safe_next(data.get('next'))
    if kind=='login':
        payload=provider('/token?grant_type=password',{'email':email_address(data.get('email')),'password':password(data.get('password'))})
        sid=create_session(payload,old_session)
        return {'redirect':'/#'+next_view},[cookie(SESSION_COOKIE,sid,SESSION_TTL)]
    if kind not in ('google','signup','recover'): raise AuthError('Unknown authentication action.',404)
    fid, challenge=new_flow(kind,next_view,old_flow)
    callback=origin+'/auth/callback'
    try:
        if kind=='google':
            base,_=config()
            url=base+'/authorize?'+parse.urlencode({'provider':'google','redirect_to':callback,**challenge})
            return {'redirect':url},[cookie(FLOW_COOKIE,fid,FLOW_TTL)]
        body={'email':email_address(data.get('email')),**challenge}
        if kind=='signup': body['password']=password(data.get('password'),True)
        payload=provider(('/signup' if kind=='signup' else '/recover')+'?'+parse.urlencode({'redirect_to':callback}),body)
        if kind=='signup' and payload.get('access_token'):
            sid=create_session(payload,old_session);drop_flow(fid)
            return {'redirect':'/#'+next_view},[cookie(SESSION_COOKIE,sid,SESSION_TTL),cookie(FLOW_COOKIE,'',0)]
        message='Check your email for a confirmation link.' if kind=='signup' else 'If an account exists, a password reset link will arrive by email.'
        return {'message':message+' Open it in this same browser.'},[cookie(FLOW_COOKIE,fid,FLOW_TTL)]
    except Exception:
        drop_flow(fid); raise

def callback(code, fid, old_session):
    flow=consume_flow(fid)
    if not isinstance(code,str) or not code or len(code)>2048: raise AuthError('Missing sign-in code.',401)
    payload=provider('/token?grant_type=pkce',{'auth_code':code,'code_verifier':flow['verifier']})
    recovery=flow['kind']=='recover';sid=create_session(payload,old_session,recovery=recovery)
    return ('/login?mode=reset' if recovery else '/#'+flow['next']),[cookie(SESSION_COOKIE,sid,SESSION_TTL),cookie(FLOW_COOKIE,'',0)]

def update_password(sid, value):
    session=get_session(sid)
    if not session or not session['recovery']: raise AuthError('Request a new password reset link.',401)
    provider('/user',{'password':password(value,True)},token=session['access'],method='PUT')
    logout(sid)
