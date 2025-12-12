from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Mapping
from urllib.parse import urlencode

import requests


@dataclass
class AppScriptConfig:
    url: str
    key: str


async def post_entry(config: AppScriptConfig, payload: Mapping[str, str], timeout: int = 10) -> str:
    """Send the payload to the Apps Script Web App endpoint."""

    def _do_request() -> str:
        query = urlencode({"key": config.key})
        resp = requests.post(f"{config.url}?{query}", json=payload, timeout=timeout)
        resp.raise_for_status()
        return resp.text

    return await asyncio.to_thread(_do_request)
