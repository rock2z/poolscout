# 🔭 PoolScout — Solana New-Pool Scout Agent

**PoolScout is an autonomous agent that scouts newly created Solana liquidity
pools, runs them through hard on-chain risk filters, and publishes a brief in
which every single verdict can be traced back to the data it came from.**

New Solana pools are created every minute, and most of them are traps:
issuers who kept the mint authority (they can print new supply), kept the
freeze authority (they can freeze your wallet), paper-thin liquidity, or one
wallet holding most of the supply. PoolScout screens for exactly those
failure modes — with facts pulled from CoinGecko's onchain API and verified
against the Solana chain itself — and writes up the survivors.

![Brief page 1](assets/brief-01.png)

## What it does

1. **Scans** the newest Solana pools via the CoinGecko onchain API.
2. **Pre-filters** on pool-level data (liquidity, volume, trader count, age).
3. **Enriches** the most liquid candidates: token info (CoinGecko) and direct
   Solana RPC checks — mint/freeze authority and holder concentration.
4. **Judges** with a rules engine: `REJECT` (a hard filter failed), `WATCH`
   (no hard failure, but a check could not be performed or a soft signal is
   weak), `PASS` (every check was actually performed and passed). A pool can
   never PASS on unverified data.
5. **Publishes** a self-contained brief (HTML + Markdown + JSON) where every
   check shows its number *and* the endpoint that produced it.

![Brief page 2](assets/brief-02.png)

## Quickstart

```bash
git clone <this repo> && cd longtail-poolscout
pip install -r requirements.txt
cp .env.example .env        # optional — everything runs without a key
PYTHONPATH=src python -m poolscout.main --pages 2 --out briefs
open briefs/index.html
```

![Terminal run](assets/terminal-run.png)

No API key is required. With a CoinGecko Pro / Analyst key in
`COINGECKO_API_KEY`, the key-gated token endpoints adjudicate mint/freeze
authority and holder concentration directly; without one, token info
falls back to the GeckoTerminal public API (the same CoinGecko onchain
dataset) and the Solana RPC checks carry the authority/concentration
verdicts. Either way, a check that could not be performed reports
`unknown` and caps the verdict at WATCH. Thresholds are configurable via env
vars — see `.env.example`.

A GitHub Actions workflow (`.github/workflows/brief.yml`) can re-run the
scan on a schedule and publish `briefs/index.html` to GitHub Pages, so the
brief stays live with zero servers.

## How Coingecko API is used

PoolScout is built on the CoinGecko onchain API (`api.coingecko.com/api/v3`):

| Endpoint | Used for |
|---|---|
| `GET /onchain/networks/solana/new_pools` | The scan itself: new pools with creation time, reserve/liquidity, volume, transaction counts, price change, and base/quote token + DEX relationships. Works on the free tier without a key. |
| `GET /onchain/networks/solana/tokens/{address}/info` | Project-presence check (websites, socials, `gt_score`) **plus mint/freeze authority and holder count/distribution** for Solana tokens. Key-gated (Pro/Analyst); sent as the `x-cg-pro-api-key` header when `COINGECKO_API_KEY` is set (base auto-switches to `pro-api.coingecko.com`). |
| `GET /onchain/networks/solana/tokens/{address}/top_holders` | Holder concentration: top-1 / top-10 share of supply. Analyst tier and above. |
| GeckoTerminal public API (`api.geckoterminal.com/api/v2`, CoinGecko's onchain data network) | No-key fallback for the token-info endpoint, so the agent degrades gracefully instead of failing. |

Every API call the agent makes is recorded in the brief's JSON
(`api_calls`: URL + status), and every check on the brief page cites the
endpoint its number came from. PoolScout's 0–100 score is **our own
heuristic, not CoinGecko's** — it is labelled as such wherever it appears.

## How Solana is used

Solana is not a logo on the page — the chain itself adjudicates the two
risks that decide most new-pool outcomes, via read-only JSON-RPC calls to
a Solana RPC endpoint (`SOLANA_RPC_URL`, public mainnet-beta by default;
no wallet is ever used):

| RPC method | Used for |
|---|---|
| `getAccountInfo` (jsonParsed) on the token mint | Reads the SPL Mint layout directly: `mintAuthority` and `freezeAuthority`. Non-null mint authority → REJECT (issuer can print supply). Non-null freeze authority → REJECT (issuer can freeze holders). |
| `getTokenLargestAccounts` on the token mint | Holder concentration: top-1 and top-10 share of total supply (supply also from the mint account). Over the configured limits → REJECT. |
| `getHealth` | One reachability probe per run; if the RPC is down, authority checks report `unknown` and the best possible verdict is WATCH. |

The subject of the scan is Solana onchain data end-to-end: Solana pools,
Solana tokens, Solana mint accounts.

## Rules engine (defaults, all configurable)

| Check | Hard fail when | Source |
|---|---|---|
| Liquidity | reserve < $5,000 | CoinGecko new_pools |
| Activity | 24h volume < $1,000 or < 10 unique traders | CoinGecko new_pools |
| Age | pool older than 48h (outside the new-pool window) | CoinGecko new_pools |
| Mint authority | still held (non-null on-chain) | Solana RPC |
| Freeze authority | still held (non-null on-chain) | Solana RPC |
| Holder concentration | top-1 > 30% or top-10 > 70% of supply | Solana RPC |
| Project presence | *(soft)* no website/socials on file | CoinGecko token info |

## Layout

```
src/poolscout/
  config.py      env-driven config + thresholds
  coingecko.py   CoinGecko onchain client (+ GeckoTerminal fallback)
  solana_rpc.py  mint authority / freeze authority / holder checks
  filters.py     rules engine: checks, verdicts, PoolScout score
  brief.py       HTML / Markdown / JSON brief rendering
  main.py        CLI: one scan run
briefs/          generated briefs (JSON + MD + HTML, index.html = latest)
assets/          screenshots from a real run
```

## Notes & limits

- Free-tier rate limits are real: the client paces requests and retries
  once with a long backoff on 401/429. A 2-page scan takes a few minutes.
- The largest token account is often the pool/bonding-curve vault itself;
  the concentration check says so on the brief and treats top-1 as an
  upper bound on single-holder control.
- This is research tooling, **not financial advice**. The point of the
  brief is that you don't have to trust it — every number cites its source.

*Built for the Superteam × CoinGecko "Long Tail" hackathon, AI Agents
track (December 2026 build window; all code in this repo was written for
this competition). Data by CoinGecko API.*
