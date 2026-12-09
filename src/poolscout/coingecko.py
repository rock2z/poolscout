"""CoinGecko onchain client (free tier friendly).

Endpoints used:
  - GET /onchain/networks/{network}/new_pools            (works without a key)
  - GET /onchain/networks/{network}/tokens/{addr}/info   (key-gated: Pro/Analyst)
  - GET /onchain/networks/{network}/tokens/{addr}        (key-gated: Pro/Analyst)

No-key degradation: token info falls back to the GeckoTerminal public API,
which serves the same CoinGecko onchain dataset. Every returned record keeps
the URL it came from so briefs can cite the exact source of each number.
"""
from __future__ import annotations

import time
from typing import Any, Optional

import requests

from .config import Config


class CoinGeckoClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.session = requests.Session()
        self.calls: list[dict] = []  # audit trail: every request we made

    def _get(self, url: str, headers: dict, params: Optional[dict] = None) -> Optional[dict]:
        for attempt in range(2):
            try:
                r = self.session.get(url, headers=headers, params=params, timeout=30)
                self.calls.append({"url": r.url, "status": r.status_code})
                if r.status_code == 200:
                    return r.json()
                # Free tier on a shared egress IP rate-limits aggressively
                # (401/429). One slow retry beats failing the whole scan.
                if r.status_code in (401, 429) and attempt == 0:
                    time.sleep(45)
                    continue
                return None
            except requests.RequestException as e:
                self.calls.append({"url": url, "status": f"error: {type(e).__name__}"})
                return None
            finally:
                time.sleep(self.cfg.request_pause_s)
        return None

    # -- pools ---------------------------------------------------------------
    def new_pools(self, page: int) -> list[dict]:
        url = f"{self.cfg.cg_base}/onchain/networks/{self.cfg.network}/new_pools"
        body = self._get(url, self.cfg.cg_headers, {"page": page})
        if not body:
            return []
        out = []
        for item in body.get("data", []):
            attrs = item.get("attributes", {})
            rel = item.get("relationships", {})
            out.append({
                "pool_address": attrs.get("address"),
                "name": attrs.get("name"),
                "created_at": attrs.get("pool_created_at"),
                "reserve_in_usd": _num(attrs.get("reserve_in_usd")),
                "fdv_usd": _num(attrs.get("fdv_usd")),
                "base_token_price_usd": _num(attrs.get("base_token_price_usd")),
                "volume_h24": _num((attrs.get("volume_usd") or {}).get("h24")),
                "volume_h1": _num((attrs.get("volume_usd") or {}).get("h1")),
                "price_change_h24": _num((attrs.get("price_change_percentage") or {}).get("h24")),
                "txns_h24": (attrs.get("transactions") or {}).get("h24", {}),
                "base_token": _addr(rel.get("base_token")),
                "quote_token": _addr(rel.get("quote_token")),
                "dex": (rel.get("dex", {}).get("data") or {}).get("id"),
                "source": f"CoinGecko API GET /onchain/networks/{self.cfg.network}/new_pools?page={page}",
            })
        return out

    # -- token enrichment ------------------------------------------------------
    def token_info(self, token: str) -> dict:
        """Best-effort token info. Tries CoinGecko (key) then GeckoTerminal."""
        if self.cfg.cg_api_key:
            url = f"{self.cfg.cg_base}/onchain/networks/{self.cfg.network}/tokens/{token}/info"
            body = self._get(url, self.cfg.cg_headers)
            if body and body.get("data"):
                a = body["data"].get("attributes", {})
                return {"ok": True, "via": f"CoinGecko API GET /onchain/networks/{self.cfg.network}/tokens/{token}/info",
                        "name": a.get("name"), "symbol": a.get("symbol"),
                        "gt_score": a.get("gt_score"), "holders": a.get("holders"),
                        "websites": a.get("websites") or [],
                        "twitter": a.get("twitter_handle"), "telegram": a.get("telegram_handle"),
                        "description": (a.get("description") or "")[:280]}
        url = f"{self.cfg.gt_base}/networks/{self.cfg.network}/tokens/{token}/info"
        body = self._get(url, {"accept": "application/json"})
        if body and body.get("data"):
            a = body["data"].get("attributes", {})
            return {"ok": True, "via": f"GeckoTerminal API (CoinGecko onchain data) GET /networks/{self.cfg.network}/tokens/{token}/info",
                    "name": a.get("name"), "symbol": a.get("symbol"),
                    "gt_score": a.get("gt_score"), "holders": None,
                    "websites": a.get("websites") or [],
                    "twitter": a.get("twitter_handle"), "telegram": a.get("telegram_handle"),
                    "description": (a.get("description") or "")[:280]}
        return {"ok": False, "via": None}


def _num(v) -> Optional[float]:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _addr(rel) -> Optional[str]:
    if not rel:
        return None
    rid = (rel.get("data") or {}).get("id") or ""
    return rid.split("_", 1)[1] if "_" in rid else None
