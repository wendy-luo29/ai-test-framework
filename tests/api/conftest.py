"""API 层公共前置：被测环境未配置时整体失败，而不是静默 skip。

原问题：services.<module>.<env> 为空时每条用例各自 skip，pytest 退出码仍为 0，
形成"全部跳过 = 全部通过"的假绿。这里在会话开始前统一校验，缺配置直接失败。
"""

from __future__ import annotations

import pytest

from api_clients.lsp_quote.price_sync_client import PriceSyncClient
from config.config_loader import get_config, get_module_config, get_service_url


@pytest.fixture(scope="session", autouse=True)
def require_api_environment():
    cfg = get_config()
    env = cfg.get("env", "local")
    quote_url = (cfg.get("services") or {}).get("lsp_quote", {}).get(env, "")
    if not quote_url:
        pytest.fail(
            f"API 被测环境未配置：services.lsp_quote.{env} 为空。"
            f"请在 config/base.yaml 填写该环境地址，或把 config/env.yaml 的 env 改到已配置环境。",
            pytrace=False,
        )


# ──────────────────────────────────────────────────────────
# LspQuote / quote price_sync（REQ-001）
# 配置来源：config/base.yaml + env.yaml + config/lsp_quote/price_sync.yaml
# ──────────────────────────────────────────────────────────


@pytest.fixture(scope="session")
def quote_config(config):
    """模块+功能级配置（承运商注册表、夹具、仓库白名单、路径、超时）。"""
    return get_module_config("lsp_quote", "price_sync")


@pytest.fixture()
def quote_client(config, quote_config):
    """Transport-only client for POST /quote/price_sync."""
    base_url = get_service_url("lsp_quote", config)
    timeout = quote_config.get("api_timeout") or config.get("api_timeout")
    client = PriceSyncClient(
        base_url,
        timeout=float(timeout),
        path=quote_config["price_sync_path"],
    )
    yield client
    client.close()
