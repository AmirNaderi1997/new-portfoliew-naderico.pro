"""Jarvis image adapter. Credentials stay on the server; only validated PNG bytes leave it."""
import base64
import binascii
import logging

import httpx

from .upstream import UpstreamError, _error_code

log = logging.getLogger('art-proxy.image')


class JarvisImageClient:
    MAX_IMAGE_BYTES = 12 * 1024 * 1024

    def __init__(self, *, api_key, base_url, model, timeout, transport=None):
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.timeout = timeout
        self.transport = transport

    async def generate(self, prompt, *, size="1536x1024"):
        if not self.api_key:
            raise UpstreamError('image provider is not configured')
        payload = {'model': self.model, 'prompt': prompt, 'n': 1,
                   'size': size, 'response_format': 'b64_json'}
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport, trust_env=False) as client:
                response = await client.post(self.base_url + '/images/generations', json=payload,
                                             headers={'Authorization': 'Bearer ' + self.api_key})
        except httpx.HTTPError as exc:
            log.warning('jarvis image unreachable: %s', type(exc).__name__)
            raise UpstreamError('image provider unreachable') from exc
        if response.status_code != 200:
            log.warning('jarvis image HTTP %s (%s)', response.status_code, _error_code(response))
            raise UpstreamError('image provider failed')
        try:
            encoded = response.json()['data'][0]['b64_json']
            if not isinstance(encoded, str) or len(encoded) > (self.MAX_IMAGE_BYTES + 2) // 3 * 4:
                raise ValueError('invalid image length')
            image = base64.b64decode(encoded, validate=True)
            if not image.startswith(b'\x89PNG\r\n\x1a\n') or len(image) > self.MAX_IMAGE_BYTES:
                raise ValueError('invalid PNG')
            return image
        except (ValueError, TypeError, KeyError, IndexError, binascii.Error) as exc:
            raise UpstreamError('image provider returned invalid image data') from exc
