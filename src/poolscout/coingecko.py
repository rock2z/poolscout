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
                # Solana token info also carries mint/freeze authority and
                # holder distribution. Presence of the key matters: null ==
                # renounced (known), absent == not reported (unknown).
                holders = a.get("holders") or {}
                dist = holders.get("distribution_percentage") or {}
                return {"ok": True, "via": f"CoinGecko API GET /onchain/networks/{self.cfg.network}/tokens/{token}/info",
                        "name": a.get("name"), "symbol": a.get("symbol"),
                        "gt_score": a.get("gt_score"),
                        "holders_count": holders.get("count"),
                        "holders_top10_pct": _num(dist.get("top_10")),
                        "mint_authority_known": "mint_authority" in a,
                        "mint_authority": a.get("mint_authority"),
                        "freeze_authority_known": "freeze_authority" in a,
                        "freeze_authority": a.get("freeze_authority"),
                        "websites": a.get("websites") or [],
                        "twitter": a.get("twitter_handle"), "telegram": a.get("telegram_handle"),
                        "description": (a.get("description") or "")[:280]}
        url = f"{self.cfg.gt_base}/networks/{self.cfg.network}/tokens/{token}/info"
        body = self._get(url, {"accept": "application/json"})
        if body and body.get("data"):
            a = body["data"].get("attributes", {})
            return {"ok": True, "via": f"GeckoTerminal API (CoinGecko onchain data) GET /networks/{self.cfg.network}/tokens/{token}/info",
                    "name": a.get("name"), "symbol": a.get("symbol"),
                    "gt_score": a.get("gt_score"), "holders_count": None,
                    "holders_top10_pct": None,
                    "mint_authority_known": False, "mint_authority": None,
                    "freeze_authority_known": False, "freeze_authority": None,
                    "websites": a.get("websites") or [],
                    "twitter": a.get("twitter_handle"), "telegram": a.get("telegram_handle"),
                    "description": (a.get("description") or "")[:280]}
        return {"ok": False, "via": None}


    def top_holders(self, token: str) -> dict:
        """Holder concentration from the Analyst top_holders endpoint.

        Returns the same shape as SolanaRPC.holder_concentration so the
        rules engine does not care which source adjudicated.
        """
        if not self.cfg.cg_api_key:
            return {"status": "unknown"}
        url = f"{self.cfg.cg_base}/onchain/networks/{self.cfg.network}/tokens/{token}/top_holders"
        body = self._get(url, self.cfg.cg_headers, {"holders": 10})
        attrs = ((body or {}).get("data") or {}).get("attributes") or {}
        rows = attrs.get("holders") or []
        pcts = sorted((p for p in (_num(r.get("percentage")) for r in rows) if p is not None),
                      reverse=True)
        if not pcts:
            return {"status": "unknown"}
        return {
            "status": "ok",
            "top1_pct": round(pcts[0], 2),
            "top10_pct": round(sum(pcts[:10]), 2),
            "accounts_seen": len(pcts),
            "note": "CoinGecko top_holders (beta); largest holder may be the "
                    "pool/bonding-curve vault — top-1 is an upper bound.",
            "source": f"CoinGecko API GET /onchain/networks/{self.cfg.network}/tokens/{token}/top_holders",
        }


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
