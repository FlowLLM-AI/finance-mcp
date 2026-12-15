import os

from .http import ProviderError, request


class Tushare:
    def __init__(self, credential_ref="TUSHARE_API_TOKEN", url="https://api.tushare.pro"):
        self.credential_ref = credential_ref
        self.url = url

    async def query(self, api, **params):
        token = os.environ.get(self.credential_ref)
        if not token:
            raise ProviderError("tushare_token_missing")
        payload = await request(
            "POST", self.url, json={"api_name": api, "token": token, "params": params, "fields": ""}
        )
        if not isinstance(payload, dict) or type(payload.get("code")) is not int:
            raise ProviderError("invalid_provider_response")
        if payload["code"] != 0:
            raise ProviderError(f"tushare_{payload['code']}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ProviderError("invalid_provider_response")
        if data.get("has_more"):
            raise ProviderError("truncated_page")
        fields, rows = data.get("fields"), data.get("items")
        if (
            not isinstance(fields, list)
            or not fields
            or not all(isinstance(field, str) and field for field in fields)
            or len(set(fields)) != len(fields)
            or not isinstance(rows, list)
            or any(not isinstance(row, list) or len(row) != len(fields) for row in rows)
        ):
            raise ProviderError("invalid_provider_response")
        return [dict(zip(fields, item, strict=True)) for item in rows]
