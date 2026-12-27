"""Provider adapter. No account or global SDK state is created on import."""

import asyncio
from typing import Any

import httpx


class ProviderError(Exception):
    def __init__(self, code, *, retryable=True):
        self.code = code
        self.retryable = retryable
        super().__init__(code)


async def request(method, url, *, before_attempt=None, raw=False, **options) -> Any:
    for attempt in range(3):
        if before_attempt is not None:
            await before_attempt()
        try:
            # Client construction loads the TLS trust store synchronously.
            async with await asyncio.to_thread(httpx.AsyncClient, timeout=20) as client:
                response = await client.request(method, url, **options)
                if response.status_code < 500 and response.status_code not in (408, 429):
                    if response.status_code != 200:
                        raise ProviderError(f"provider_http_{response.status_code}", retryable=False)
                    if raw:
                        return response.content
                    try:
                        return await asyncio.to_thread(response.json)
                    except ValueError:
                        raise ProviderError("invalid_provider_response") from None
        except httpx.RequestError:
            if attempt == 2:
                raise ProviderError("provider_unreachable") from None
        if attempt < 2:
            await asyncio.sleep(0.4 * 2**attempt)
    raise ProviderError("provider_busy")
