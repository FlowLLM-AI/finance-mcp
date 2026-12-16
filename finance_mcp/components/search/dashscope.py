import os

from flowllm import register

from ...providers.http import ProviderError, request
from .base import BaseSearch


@register("dashscope")
class DashscopeSearch(BaseSearch):
    async def search(self, query):
        token = os.getenv(self.settings.get("credential_ref", "DASHSCOPE_API_KEY"))
        if not token:
            raise ProviderError("dashscope_token_missing")
        model = self.settings.get("model", "qwen-plus")
        body = {
            "model": model,
            "input": {
                "messages": [
                    {
                        "role": "system",
                        "content": "Answer in English unless the user requests another language. Preserve original quotations.",
                    },
                    {"role": "user", "content": query},
                ]
            },
            "parameters": {
                "enable_search": True,
                "search_options": {"forced_search": True, "enable_source": True},
                "result_format": "message",
            },
        }
        result = await request(
            "POST",
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
            headers={"Authorization": "Bearer " + token},
            json=body,
        )
        output = result["output"]
        return (
            {
                "content": output["choices"][0]["message"]["content"],
                "search_info": output.get("search_info", {}),
            },
            {
                "usage": result.get("usage", {}),
                "provider_request_id": result.get("request_id"),
                "model": model,
            },
        )
