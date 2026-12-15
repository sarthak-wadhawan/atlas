"""Isolated demo state. Signed cookies contain only public ticker symbols.
No Supabase user, database row, provider token or private account ID is created.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from http.cookies import SimpleCookie, CookieError

import cloud_store

COOKIE = 'atlas_demo'
TTL = 7200
MAX_SYMBOLS = 50
SEED = ('ZM', 'TSLA', 'SPY', 'PLTR', 'MU', 'NVDA', 'GOOG', 'NOK', 'AMD', 'SIVEF', 'INDI', 'AMZN', 'LLY', 'LULU', 'JPM', 'META', 'MSFT', 'WMT', 'AAPL', 'ACN', 'TSM', 'INTC', 'NBIS', 'DRAM', 'AAOI', 'SKHY', 'ADBE', 'IBM', 'KO', 'COKE', 'RDDT', 'SPCX')
SYMBOL = re.compile(r'[A-Z][A-Z0-9.\-]{0,9}', re.ASCII)
LOCAL_KEY = secrets.token_bytes(32)


def key():
    if cloud_store.enabled():
        # Domain-separated signing key, stable across Vercel workers.
        _, secret = cloud_store.config()
        return hmac.new(secret.encode(), b'atlas-demo-cookie-v1', hashlib.sha256).digest()
    return LOCAL_KEY


def encode(raw):
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


class Session:
    def __init__(self, nonce, deadline, symbols):
        self.nonce, self.deadline, self.symbols = nonce, deadline, list(symbols)

    @property
    def user(self):
        return {'id': 'demo', 'email': '', 'demo': True}

    def cookie(self):
        payload = encode(json.dumps([self.nonce, self.deadline, self.symbols], separators=(',', ':')).encode())
        signature = encode(hmac.new(key(), payload.encode('ascii'), hashlib.sha256).digest())
        return cookie(payload + '.' + signature, max(0, self.deadline - int(time.time())))


def cookie(value='', ttl=0):
    return f'{COOKIE}={value}; Path=/; Max-Age={ttl}; HttpOnly; SameSite=Lax' + ('; Secure' if cloud_store.enabled() else '')


def new():
    return Session(secrets.token_urlsafe(18), int(time.time()) + TTL, SEED)


def load(header):
    try:
        jar = SimpleCookie(); jar.load(header or '')
        token = jar[COOKIE].value if COOKIE in jar else ''
        if not token or len(token) > 2048:
            return None
        payload, signature = token.split('.')
        if not re.fullmatch(r'[A-Za-z0-9_-]+', payload) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', signature):
            return None
        expected = encode(hmac.new(key(), payload.encode('ascii'), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return None
        nonce, deadline, symbols = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        if not isinstance(nonce, str) or not re.fullmatch(r'[A-Za-z0-9_-]{24}', nonce):
            return None
        if type(deadline) is not int or not int(time.time()) < deadline <= int(time.time()) + TTL:
            return None
        if not isinstance(symbols, list) or len(symbols) > MAX_SYMBOLS or any(not isinstance(s, str) or not SYMBOL.fullmatch(s) for s in symbols) or len(set(symbols)) != len(symbols):
            return None
        return Session(nonce, deadline, symbols)
    except (ValueError, TypeError, CookieError, UnicodeError):
        return None
