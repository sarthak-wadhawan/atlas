"""Server-only Supabase persistence for Atlas on Vercel. No browser access."""
import hashlib
import json
import os
import re
import secrets
import time
from urllib import error, parse, request


def enabled():
    return os.environ.get('VERCEL') == '1'


def fail(message, status=503):
    from atlas_auth import AuthError
    return AuthError(message, status)


def config():
    url = os.environ.get('SUPABASE_URL', '').strip().rstrip('/')
    key = os.environ.get('SUPABASE_SECRET_KEY', '').strip()
    if not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co', url) or not key.startswith('sb_secret_'):
        raise fail('Configure SUPABASE_URL and SUPABASE_SECRET_KEY in Vercel.')
    return url + '/rest/v1/', key


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = request.build_opener(NoRedirect())


def rest(path, method='GET', params=None, body=None):
    base, key = config()
    url = base + path + ('?' + parse.urlencode(params) if params else '')
    headers = {'apikey': key, 'Accept': 'application/json', 'Content-Type': 'application/json',
               'Prefer': 'return=representation', 'User-Agent': 'AtlasServer/3.1'}
    req = request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=12) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise fail('Invalid storage response.', 502)
        return json.loads(raw) if raw else None
    except error.HTTPError as exc:
        # Do not expose database errors, credentials or provider tokens.
        print('Atlas storage HTTP', exc.code, path.split('?')[0])
        raise fail('Cloud storage unavailable. Verify the Supabase migration and server secret.') from None
    except (OSError, ValueError):
        raise fail('Could not connect to cloud storage.', 502) from None


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def select(table, token):
    if not token: return None
    rows = rest(table, params={'id': 'eq.' + digest(token), 'deadline': 'gt.' + str(time.time()), 'limit': '1'})
    return rows[0] if rows else None


def delete(table, token, *, valid_only=False):
    if not token: return None
    params = {'id': 'eq.' + digest(token)}
    if valid_only: params['deadline'] = 'gt.' + str(time.time())
    rows = rest(table, 'DELETE', params)
    return rows[0] if rows else None


def insert(table, token, data):
    rest(table, 'POST', body={'id': digest(token), 'deadline': data['deadline'], 'data': data})


def save_flow(token, data, old):
    delete('atlas_oauth_flows', old)
    insert('atlas_oauth_flows', token, data)


def consume_flow(token):
    row = delete('atlas_oauth_flows', token, valid_only=True)
    return row['data'] if row else None


def save_session(token, data, old):
    insert('atlas_sessions', token, data)
    delete('atlas_sessions', old)


def get_session(token):
    import atlas_auth as auth
    row = select('atlas_sessions', token)
    if not row: return None
    data = row['data']
    now = time.time()
    if data['expires'] > now + 20: return data
    # A database lease prevents concurrent refreshes across warm and cold instances.
    lease = now + 45
    filters = {'id': 'eq.' + digest(token), 'deadline': 'gt.' + str(now), 'refresh_lease': 'lt.' + str(now)}
    claimed = rest('atlas_sessions', 'PATCH', filters, {'refresh_lease': lease})
    if not claimed:
        if data['expires'] > now: return data
        raise fail('Session is refreshing. Please retry shortly.', 503)
    data = claimed[0]['data']
    finish = {'id': 'eq.' + digest(token), 'refresh_lease': 'eq.' + str(lease)}
    try:
        if data['expires'] <= time.time() + 20:
            fresh = auth.session_data(auth.provider('/token?grant_type=refresh_token', {'refresh_token': data['refresh']}))
            if fresh['user']['id'] != data['user']['id']:
                raise auth.AuthError('Account identity changed.', 401)
            data.update(fresh)
        rows = rest('atlas_sessions', 'PATCH', finish, {'data': data, 'refresh_lease': 0})
        return data if rows else None  # A concurrent logout may have deleted the row.
    except auth.AuthError as exc:
        if exc.status == 401:
            rest('atlas_sessions', 'DELETE', finish)
            return None
        rest('atlas_sessions', 'PATCH', finish, {'refresh_lease': 0})
        raise


def drop_session(token):
    row = delete('atlas_sessions', token)
    return row['data'] if row else None


def watchlist(user_id, action='list', symbols=None):
    if not user_id: raise fail('Sign in to continue.', 401)
    result = rest('rpc/atlas_watchlist_change', 'POST', body={
        'p_user': user_id, 'p_action': action, 'p_symbols': symbols or []})
    if not isinstance(result, dict): raise fail('Invalid watchlist response.', 502)
    if result.get('error'): raise fail(result['error'], 400)
    return result
