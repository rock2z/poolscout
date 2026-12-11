"""Direct Solana JSON-RPC checks — the chain itself is the source of truth
for the two risks CoinGecko does not adjudicate:

  * mint authority still held  -> issuer can print new supply at will
  * freeze authority still held -> issuer can freeze holder accounts
  * holder concentration        -> getTokenLargestAccounts vs total supply

No API key, no wallet, read-only. If the RPC is unreachable the checks
return status "unknown" and the rules engine downgrades to WATCH instead
of pretending the check passed.
"""
from __future__ import annotations

import time
from typing import Optional

import requests

from .config import Config


class SolanaRPC:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.session = requests.Session()
        self._id = 0
        self._available: bool | None = None

    def available(self) -> bool:
        """Probe once per run; if the RPC is unreachable, callers skip fast
        instead of stalling on every check (checks report 'unknown')."""
        if self._available is None:
            try:
                r = self.session.post(
                    self.cfg.solana_rpc,
                    json={"jsonrpc": "2.0", "id": 1, "method": "getHealth"},
                    timeout=8,
                )
                self._available = r.status_code == 200
            except requests.RequestException:
                self._available = False
        return self._available

    def _call(self, method: str, params: list) -> Optional[dict]:
        if not self.available():
            return None
        self._id += 1
        try:
            r = self.session.post(
                self.cfg.solana_rpc,
                json={"jsonrpc": "2.0", "id": self._id, "method": method, "params": params},
                timeout=15,
            )
            if r.status_code != 200:
                return None
            return r.json().get("result")
        except requests.RequestException:
            return None

    def mint_authorities(self, mint: str) -> dict:
        """{status, mint_authority, freeze_authority, supply, decimals}"""
        res = self._call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        if not res or not res.get("value"):
            return {"status": "unknown"}
        info = (((res["value"].get("data") or {}).get("parsed") or {}).get("info") or {})
        if not info:
            return {"status": "unknown"}
        try:
            supply = float(info.get("supply", 0)) / (10 ** int(info.get("decimals", 0)))
        except (TypeError, ValueError):
            supply = None
        return {
            "status": "ok",
            "mint_authority": info.get("mintAuthority"),      # None == renounced
            "freeze_authority": info.get("freezeAuthority"),  # None == renounced
            "supply": supply,
            "decimals": info.get("decimals"),
            "source": f"Solana RPC getAccountInfo({mint}) via {self.cfg.solana_rpc}",
        }

    def holder_concentration(self, mint: str, supply: Optional[float], decimals) -> dict:
        """Top-1 / top-10 share of supply from getTokenLargestAccounts.

        The public mainnet-beta endpoint throttles this specific method
        hard (429 on shared egress IPs), so pace one retry after a pause;
        still throttled -> honest "unknown", verdict caps at WATCH.
        """
        res = self._call("getTokenLargestAccounts", [mint])
        if not res or not res.get("value"):
            time.sleep(self.cfg.request_pause_s)
            res = self._call("getTokenLargestAccounts", [mint])
        if not res or not res.get("value") or not supply:
            return {"status": "unknown"}
        try:
            dec = int(decimals or 0)
            amounts = sorted(
                (float(a["amount"]) / (10 ** dec) for a in res["value"]),
                reverse=True,
            )
        except (TypeError, ValueError, KeyError):
            return {"status": "unknown"}
        if not amounts:
            return {"status": "unknown"}
        return {
            "status": "ok",
            "top1_pct": round(100.0 * amounts[0] / supply, 2),
            "top10_pct": round(100.0 * sum(amounts[:10]) / supply, 2),
            "accounts_seen": len(amounts),
            "note": "Largest accounts include the pool/bonding-curve vault itself; "
                    "treat top-1 as an upper bound on single-holder control.",
            "source": f"Solana RPC getTokenLargestAccounts({mint}) via {self.cfg.solana_rpc}",
        }
