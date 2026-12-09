"""Brief rendering: one scan -> one JSON record, one Markdown brief,
one self-contained static HTML page. No JS, no external assets, so the
page can be hosted anywhere (GitHub Pages) and screenshotted as-is.

Every number on the page comes from the scan record and each pool card
lists the source endpoint under every check. CoinGecko attribution is
shown in the footer, per the CoinGecko attribution guide.
"""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

VERDICT_STYLE = {
    "PASS": ("#0e7a3d", "✅ PASS"),
    "WATCH": ("#9a6a00", "👀 WATCH"),
    "REJECT": ("#b3261e", "⛔ REJECT"),
}
CHECK_ICON = {"pass": "✓", "fail": "✗", "warn": "!", "unknown": "?"}


def pool_card(p: dict) -> str:
    ev = p["evaluation"]
    color, label = VERDICT_STYLE[ev["verdict"]]
    rows = "".join(
        f"<tr><td>{CHECK_ICON.get(c['status'], '?')}</td><td><b>{html.escape(c['check'])}</b></td>"
        f"<td>{html.escape(c['detail'])}</td><td class='src'>{html.escape(c['source'])}</td></tr>"
        for c in ev["checks"]
    )
    reserve = p.get("reserve_in_usd")
    vol = p.get("volume_h24")
    return f"""
<article class="card" style="border-left:6px solid {color}">
  <h3>{html.escape(p.get('name') or '?')} <span class="verdict" style="color:{color}">{label}</span></h3>
  <p class="meta">Pool <code>{html.escape(p['pool_address'] or '')}</code> · DEX {html.escape(p.get('dex') or '?')}
  · created {html.escape(p.get('created_at') or '?')}
  · reserve {"$" + format(reserve, ",.0f") if reserve is not None else "n/a"}
  · 24h volume {"$" + format(vol, ",.0f") if vol is not None else "n/a"}
  · PoolScout score <b>{ev['score']}/100</b> <span class="src">(our own heuristic, not CoinGecko's)</span></p>
  <table>{rows}</table>
</article>"""


def render_html(record: dict) -> str:
    pools = record["pools"]
    counts = {v: sum(1 for p in pools if p["evaluation"]["verdict"] == v) for v in VERDICT_STYLE}
    cards = "\n".join(pool_card(p) for p in pools)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PoolScout Brief — {html.escape(record['generated_at'])}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:2rem auto;max-width:960px;padding:0 1rem;color:#14213d;background:#fafafa}}
h1{{margin-bottom:.2rem}} .sub{{color:#555;margin-top:0}}
.card{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:1rem 1.2rem;margin:1rem 0}}
.card h3{{margin:.2rem 0}} .meta{{color:#444;font-size:.92rem}} code{{background:#f0f0f0;padding:.1rem .3rem;border-radius:4px}}
table{{border-collapse:collapse;width:100%;font-size:.88rem}} td{{border-top:1px solid #eee;padding:.35rem .4rem;vertical-align:top}}
.src{{color:#777;font-size:.8rem}} footer{{color:#666;font-size:.85rem;margin-top:2rem}}
.summary{{display:flex;gap:1rem;flex-wrap:wrap}} .pill{{background:#fff;border:1px solid #ddd;border-radius:999px;padding:.4rem .9rem}}
</style></head><body>
<h1>🔭 PoolScout — Solana New-Pool Brief</h1>
<p class="sub">Generated {html.escape(record['generated_at'])} · scanned {record['scanned']} new pools on Solana ·
mode: {"API key (Pro/Analyst)" if record['used_api_key'] else "free tier, no API key"}</p>
<div class="summary">
<span class="pill">✅ PASS: {counts['PASS']}</span><span class="pill">👀 WATCH: {counts['WATCH']}</span><span class="pill">⛔ REJECT: {counts['REJECT']}</span>
</div>
<p>Hard filters: liquidity floor, real trading activity, mint &amp; freeze authority renounced on-chain,
holder concentration limits. A pool is only a PASS when every check was actually performed and passed —
unverifiable checks land in WATCH, never silently in PASS.</p>
{cards}
<footer>
<p>Data by <b>CoinGecko API</b> (onchain endpoints) and the Solana JSON-RPC. PoolScout scores are our own
heuristic, not CoinGecko's. This brief is research tooling, not financial advice. Verify before you act:
every check above cites the endpoint its number came from.</p>
</footer></body></html>"""


def render_markdown(record: dict) -> str:
    lines = [f"# PoolScout Brief — {record['generated_at']}", "",
             f"Scanned {record['scanned']} new Solana pools · mode: "
             f"{'API key' if record['used_api_key'] else 'free tier (no key)'}", ""]
    for p in record["pools"]:
        ev = p["evaluation"]
        lines.append(f"## {p.get('name')} — {ev['verdict']} (PoolScout score {ev['score']}/100, ours, not CoinGecko's)")
        lines.append(f"- Pool: `{p['pool_address']}` · DEX {p.get('dex')} · created {p.get('created_at')}")
        for c in ev["checks"]:
            lines.append(f"- [{c['status']}] **{c['check']}**: {c['detail']} — source: {c['source']}")
        lines.append("")
    lines.append("Data by CoinGecko API (onchain endpoints) and the Solana JSON-RPC. Not financial advice.")
    return "\n".join(lines)


def write_outputs(record: dict, out_dir: Path, stamp: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    jp = out_dir / f"brief-{stamp}.json"
    jp.write_text(json.dumps(record, indent=2, ensure_ascii=False))
    paths["json"] = str(jp)
    mp = out_dir / f"brief-{stamp}.md"
    mp.write_text(render_markdown(record))
    paths["md"] = str(mp)
    hp = out_dir / f"brief-{stamp}.html"
    hp.write_text(render_html(record))
    paths["html"] = str(hp)
    # index.html always points at the latest brief for the live demo
    ip = out_dir / "index.html"
    ip.write_text(render_html(record))
    paths["index"] = str(ip)
    return paths


def stamp_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
