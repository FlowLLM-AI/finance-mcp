from flowllm import BaseComponent


class BaseSearch(BaseComponent):
    component_type = "search"

    async def search(self, query):
        raise NotImplementedError
