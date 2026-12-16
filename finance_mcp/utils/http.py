"""Provider adapter. No account or global SDK state is created on import."""

import asyncio

import httpx


class ProviderError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


async def request(method, url, **options):
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.request(method, url, **options)
                if response.status_code < 500 and response.status_code != 429:
                    if response.status_code != 200:
                        raise ProviderError("provider_http_" + str(response.status_code))
                    try:
                        return response.json()
                    except ValueError:
                        raise ProviderError("invalid_provider_response") from None
        except httpx.TransportError:
            if attempt == 2:
                raise ProviderError("provider_unreachable") from None
        if attempt < 2:
            await asyncio.sleep(0.4 * 2**attempt)
    raise ProviderError("provider_busy")
