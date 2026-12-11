"""PoolScout CLI: one scan run.

    python -m poolscout.main [--pages 2] [--out briefs]

Pipeline: CoinGecko new_pools -> pre-filter by liquidity/activity ->
enrich the top candidates (CoinGecko token info + Solana RPC authority &
holder checks) -> rules engine -> brief (JSON + Markdown + HTML).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from .brief import stamp_now, write_outputs
from .coingecko import CoinGeckoClient
from .config import Config
from .filters import evaluate
from .solana_rpc import SolanaRPC


def run(pages: int | None = None, out_dir: str = "briefs") -> dict:
    cfg = Config()
    if pages:
        cfg.pages = pages
    cg = CoinGeckoClient(cfg)
    rpc = SolanaRPC(cfg)

    pools: list[dict] = []
    for page in range(1, cfg.pages + 1):
        pools.extend(cg.new_pools(page))
    seen = set()
    pools = [p for p in pools if not (p["pool_address"] in seen or seen.add(p["pool_address"]))]

    # Pre-filter cheaply on pool-level data, then spend enrichment calls
    # (token info + 2 RPC calls each) only on the most liquid candidates.
    def rank(p):
        return (p.get("reserve_in_usd") or 0) + (p.get("volume_h24") or 0)

    candidates = sorted(pools, key=rank, reverse=True)[: cfg.enrich_top_n]
    rest = [p for p in pools if p not in candidates]

    def enrich(p: dict) -> dict:
        token = p.get("base_token")
        if token:
            info = cg.token_info(token)
            p["token_info"] = info
            # Analyst token info adjudicates mint/freeze authority directly;
            # Solana RPC is the fallback when CoinGecko does not report them.
            if info.get("mint_authority_known") and info.get("freeze_authority_known"):
                p["mint"] = {
                    "status": "ok",
                    "mint_authority": info.get("mint_authority"),
                    "freeze_authority": info.get("freeze_authority"),
                    "supply": None, "decimals": None,
                    "source": info["via"],
                }
            else:
                p["mint"] = rpc.mint_authorities(token)
            # Holder concentration: Analyst top_holders first, RPC fallback.
            p["holders"] = cg.top_holders(token)
            if p["holders"].get("status") != "ok" and p["mint"].get("status") == "ok":
                p["holders"] = rpc.holder_concentration(
                    token, p["mint"].get("supply"), p["mint"].get("decimals"))
        p["evaluation"] = evaluate(p, cfg)
        return p

    evaluated = [enrich(p) for p in candidates]
    for p in rest:  # evaluated on pool-level data only; authority checks stay "unknown" -> WATCH at best
        p["evaluation"] = evaluate(p, cfg)
    evaluated.extend(rest)
    evaluated.sort(key=lambda p: ({"PASS": 0, "WATCH": 1, "REJECT": 2}[p["evaluation"]["verdict"]],
                                  -p["evaluation"]["score"]))

    record = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "network": cfg.network,
        "used_api_key": bool(cfg.cg_api_key),
        "scanned": len(pools),
        "enriched": len(candidates),
        "api_calls": cg.calls,
        "pools": evaluated,
    }
    paths = write_outputs(record, Path(out_dir), stamp_now())
    record["outputs"] = paths
    return record


def main() -> None:
    ap = argparse.ArgumentParser(prog="poolscout")
    ap.add_argument("--pages", type=int, default=None, help="new_pools pages to scan (20 pools/page)")
    ap.add_argument("--out", default="briefs", help="output directory")
    args = ap.parse_args()
    rec = run(pages=args.pages, out_dir=args.out)
    counts = {}
    for p in rec["pools"]:
        counts[p["evaluation"]["verdict"]] = counts.get(p["evaluation"]["verdict"], 0) + 1
    print(f"Scanned {rec['scanned']} pools ({rec['enriched']} enriched) -> {counts}")
    for k, v in rec["outputs"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
