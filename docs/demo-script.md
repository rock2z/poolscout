# Demo Video Script — PoolScout (≤ 3 minutes)

Format: screen recording with voiceover (or captions). Total ≈ 2:40.
Record at 1080p. Have a terminal and the brief page ready before recording.

## 0:00–0:25 — The problem
**Screen:** CoinGecko/GeckoTerminal new-pools firehose scrolling, or the
brief's summary pills.
**VO:** "Solana gets new liquidity pools every minute. Most of them are
traps: the issuer kept the mint key and can print supply, kept the freeze
key and can freeze your wallet, or one wallet holds most of the tokens.
By the time a human checks all that by hand, the pool is an hour old.
PoolScout checks it in the first minutes — automatically, and it shows
its work."

## 0:25–1:05 — The agent runs
**Screen:** terminal.
```
$ cp .env.example .env        # no key needed — free tier works
$ PYTHONPATH=src python -m poolscout.main --pages 2 --out briefs
Scanned 37 pools (12 enriched) -> {'WATCH': 2, 'REJECT': 35}
```
**VO:** "One command. PoolScout pulls the newest Solana pools from the
CoinGecko onchain API, pre-filters on liquidity and real trading
activity, then enriches the top candidates. No API key required — with
one, it also uses CoinGecko's token info endpoints."

## 1:05–2:05 — The brief, and tracing a verdict
**Screen:** `briefs/index.html`. Scroll to a REJECT card.
**VO:** "Every pool gets a verdict. REJECT means a hard filter failed —
here: reserve under five thousand dollars, straight from the CoinGecko
new-pools endpoint. And here is the part that matters: mint and freeze
authority are read from the Solana chain itself, with getAccountInfo on
the mint. If the issuer kept either key, that's a reject — the brief
shows the authority address. Holder concentration comes from
getTokenLargestAccounts."
**Screen:** click/zoom on a check row's source column.
**VO:** "Every check cites the exact endpoint its number came from. If a
check couldn't be performed — say the RPC is down — the pool lands in
WATCH, never in PASS. The agent doesn't guess."

## 2:05–2:40 — Wrap
**Screen:** summary pills + GitHub Actions workflow file.
**VO:** "The score is PoolScout's own heuristic and it's labelled that
way — it is not CoinGecko's. A GitHub Actions cron re-runs the scan
daily and publishes the brief to Pages, so it keeps scouting with nobody
at the keyboard. PoolScout: every new pool, hard-filtered, every number
traceable. Data by CoinGecko API."

## Recording notes
- Use the real brief generated on recording day (numbers will differ —
  that's the point, it's live data).
- If Solana RPC egress is unavailable in the recording environment, the
  WATCH verdicts demonstrate the honesty mechanic; narrate it as written.
- Upload: YouTube (unlisted is fine if the listing accepts link access)
  or Loom. Link goes into the Superteam submission form.
