"""Rules engine: hard filters first, score second.

Every verdict is a list of checks, and every check carries the number it
was computed from plus the endpoint that produced it — a reader can
re-derive each verdict from the cited sources. Verdicts:

  REJECT  at least one hard filter failed (fact, not opinion)
  WATCH   no hard failure, but a check could not be performed or a soft
          signal is weak — the honest middle state
  PASS    all hard filters passed and every check was actually performed

The 0-100 score is PoolScout's own heuristic. It is labelled as such
everywhere it appears; it is not a CoinGecko metric.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .config import Config


def _age_hours(created_at: str | None, now: datetime) -> float | None:
    if not created_at:
        return None
    try:
        t = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        return (now - t).total_seconds() / 3600.0
    except ValueError:
        return None


def evaluate(pool: dict, cfg: Config, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    checks: list[dict] = []
    hard_fail = False
    incomplete = False

    def add(name, status, detail, source):
        nonlocal hard_fail, incomplete
        checks.append({"check": name, "status": status, "detail": detail, "source": source})
        if status == "fail":
            hard_fail = True
        if status == "unknown":
            incomplete = True

    src_pool = pool["source"]

    # 1. Liquidity floor ------------------------------------------------------
    reserve = pool.get("reserve_in_usd")
    if reserve is None:
        add("Liquidity", "unknown", "CoinGecko reports no reserve for this pool yet", src_pool)
    elif reserve < cfg.min_reserve_usd:
        add("Liquidity", "fail", f"reserve ${reserve:,.0f} < floor ${cfg.min_reserve_usd:,.0f}", src_pool)
    else:
        add("Liquidity", "pass", f"reserve ${reserve:,.0f}", src_pool)

    # 2. Real trading activity --------------------------------------------------
    vol = pool.get("volume_h24") or 0.0
    tx = pool.get("txns_h24") or {}
    traders = tx.get("unique_traders") or 0
    if vol < cfg.min_volume_h24_usd or traders < cfg.min_unique_traders_h24:
        add("Activity", "fail",
            f"24h volume ${vol:,.0f}, {traders} unique traders "
            f"(floor ${cfg.min_volume_h24_usd:,.0f} / {cfg.min_unique_traders_h24} traders)", src_pool)
    else:
        add("Activity", "pass", f"24h volume ${vol:,.0f} from {traders} unique traders", src_pool)

    # 3. Pool age window ---------------------------------------------------------
    age = _age_hours(pool.get("created_at"), now)
    if age is None:
        add("Age", "unknown", "no creation timestamp", src_pool)
    elif age > cfg.max_pool_age_hours:
        add("Age", "fail", f"pool is {age:.1f}h old — outside the new-pool window ({cfg.max_pool_age_hours:.0f}h)", src_pool)
    else:
        add("Age", "pass", f"pool created {age:.1f}h ago", src_pool)

    # 4/5. Mint & freeze authority (CoinGecko Analyst token info, RPC fallback) ----------------------------------
    mint = pool.get("mint") or {}
    if mint.get("status") != "ok":
        add("Mint authority", "unknown", "authority check unavailable this run", "CoinGecko token info / Solana RPC getAccountInfo")
        add("Freeze authority", "unknown", "authority check unavailable this run", "CoinGecko token info / Solana RPC getAccountInfo")
    else:
        if mint.get("mint_authority"):
            add("Mint authority", "fail",
                f"still held by {mint['mint_authority']} — issuer can mint new supply", mint["source"])
        else:
            add("Mint authority", "pass", "renounced (mintAuthority is null on-chain)", mint["source"])
        if mint.get("freeze_authority"):
            add("Freeze authority", "fail",
                f"still held by {mint['freeze_authority']} — issuer can freeze holder accounts", mint["source"])
        else:
            add("Freeze authority", "pass", "renounced (freezeAuthority is null on-chain)", mint["source"])

    # 6. Holder concentration (CoinGecko top_holders, RPC fallback) ---------------------------------------
    holders = pool.get("holders") or {}
    if holders.get("status") != "ok":
        add("Holder concentration", "unknown", "holder-concentration check unavailable this run",
            "CoinGecko top_holders / Solana RPC getTokenLargestAccounts")
    elif holders["top1_pct"] > cfg.max_top1_holder_pct or holders["top10_pct"] > cfg.max_top10_holder_pct:
        add("Holder concentration", "fail",
            f"top-1 account holds {holders['top1_pct']}% of supply, top-10 hold {holders['top10_pct']}% "
            f"(limits {cfg.max_top1_holder_pct:.0f}% / {cfg.max_top10_holder_pct:.0f}%)", holders["source"])
    else:
        add("Holder concentration", "pass",
            f"top-1 {holders['top1_pct']}% / top-10 {holders['top10_pct']}% of supply", holders["source"])

    # 7. Soft signal: project presence (CoinGecko token info) ---------------------
    info = pool.get("token_info") or {}
    if not info.get("ok"):
        add("Project presence", "unknown", "token info unavailable (needs CoinGecko API key or GT fallback)", "CoinGecko token info")
    else:
        has_site = bool(info.get("websites"))
        has_social = bool(info.get("twitter") or info.get("telegram"))
        if has_site or has_social:
            add("Project presence", "pass",
                f"website/socials on file (gt_score: {info.get('gt_score')})", info["via"])
        else:
            add("Project presence", "warn", "no website or socials on file", info["via"])

    verdict = "REJECT" if hard_fail else ("WATCH" if incomplete or any(c["status"] == "warn" for c in checks) else "PASS")
    return {"verdict": verdict, "checks": checks, "score": _score(pool, checks), "age_hours": age}


def _score(pool: dict, checks: list[dict]) -> int:
    """PoolScout's own 0-100 heuristic — NOT a CoinGecko metric."""
    s = 0
    reserve = pool.get("reserve_in_usd") or 0
    vol = pool.get("volume_h24") or 0
    tx = pool.get("txns_h24") or {}
    buys, sells = tx.get("buys") or 0, tx.get("sells") or 0
    if reserve >= 100_000: s += 25
    elif reserve >= 50_000: s += 20
    elif reserve >= 10_000: s += 12
    elif reserve >= 5_000: s += 6
    if vol >= 100_000: s += 20
    elif vol >= 25_000: s += 15
    elif vol >= 5_000: s += 9
    elif vol >= 1_000: s += 4
    if buys + sells > 0:
        s += round(10 * min(buys, sells) / max(buys, sells))  # balanced flow beats one-way flow
    passed = sum(1 for c in checks if c["status"] == "pass")
    s += min(30, passed * 6)
    info = pool.get("token_info") or {}
    gt = info.get("gt_score")
    if isinstance(gt, (int, float)):
        s += round(15 * max(0.0, min(1.0, gt / 100.0)))
    return max(0, min(100, s))
