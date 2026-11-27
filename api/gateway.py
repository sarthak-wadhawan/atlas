"""Vercel native Python function; no socket server is started."""
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Handler, ApiFailure
import cloud_store

# The rewrite target can be presented with either the original or rewritten path.
ROUTE = re.compile(r'/(?:api/(?:auth/[a-z_]+|calculate/[a-z_]+|[a-z_]+)|auth/callback|source/(?:course|perplexity))$')


class handler(Handler):
    def _origin(self):
        origin = os.environ.get('ATLAS_PUBLIC_ORIGIN', '').strip().rstrip('/')
        if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::[0-9]+)?', origin):
            raise ApiFailure('Set ATLAS_PUBLIC_ORIGIN to the production HTTPS URL.', 503)
        return origin

    def _check_host(self):
        if not cloud_store.enabled():
            raise ApiFailure('Cloud runtime is not enabled. Enable Vercel system environment variables.', 503)
        if self.headers.get('Host', '').lower() != urlsplit(self._origin()).netloc.lower():
            raise ApiFailure('Use the configured Atlas production domain.', 403)

    def _run(self, method):
        url = urlsplit(self.path)
        params = parse_qsl(url.query, keep_blank_values=True)
        targets = [v for k, v in params if k == '__atlas_route']
        path = url.path
        if path in ('/api/gateway', '/api/gateway.py'):
            if len(targets) != 1:
                return self._json({'error': 'Not found.'}, 404)
            path = targets[0]
        if not ROUTE.fullmatch(path) or path == '/api/gateway':
            return self._json({'error': 'Not found.'}, 404)
        query = urlencode([(k, v) for k, v in params if k != '__atlas_route'])
        self.path = path + ('?' + query if query else '')
        return super()._run(method)
