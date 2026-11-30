"""Transport-only client for LspQuote pricing sync (REQ-001 POST /quote/price_sync).

断言留在用例层；本类只负责 URL / Method / 入参 / 返回。
"""

from api_clients.base_client import BaseApiClient


class PriceSyncClient(BaseApiClient):
    """Wraps POST /quote/price_sync."""

    def __init__(self, base_url: str, timeout: float, path: str, headers=None):
        super().__init__(base_url, timeout=timeout, headers=headers)
        self.path = path

    def price_sync(self, payload: dict, **kwargs):
        """POST the quote task payload to the configured price-sync route."""
        return self.post(self.path, json=payload, **kwargs)
