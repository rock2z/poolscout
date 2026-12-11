# Superteam Earn Submission — Pre-filled Fields (Long Tail, AI Agents track)

Deadline: **2026-12-15 23:59 UTC**. Submission is a user-account action on
Superteam Earn; everything below is ready to paste. Fields marked
[PENDING] need a main-line/user step first.

- **Listing:** https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/
- **Project name:** PoolScout — Solana New-Pool Scout Agent
- **Live demo link:** [PENDING — GitHub Pages URL of `briefs/index.html` after repo push + Pages enable; until then the repo's `briefs/index.html` is the demo]
- **GitHub repo:** https://github.com/rock2z/poolscout (public, pushed 2026-12-09)
- **Demo video (≤3 min):** recorded (`docs/demo.mp4`, 2:40, subtitled); [PENDING — upload to YouTube/Loom on a user account]
- **One-liner:** An autonomous agent that scans new Solana pools via the
  CoinGecko onchain API, hard-filters them on liquidity, activity, mint &
  freeze authority and holder concentration (CoinGecko Analyst
  onchain endpoints, Solana RPC fallback), and
  publishes a brief where every verdict cites its data source.
- **What it does (long form):** see README.md intro + "What it does".
- **How CoinGecko API is used:** README section of the same name (also in repo).
- **How Solana is used:** README section of the same name (also in repo).
- **Screenshots:** repo `assets/brief-01.png`, `assets/brief-02.png`,
  `assets/terminal-run.png` (real run, 2026-12-08).
- **CoinGecko attribution:** "Data by CoinGecko API" in brief footer + README.

## Open items before final submit
1. ~~Push repo public~~ — done 2026-12-09 (repo contains **no wallet
   addresses and no API keys** — verified: keys only via env, `.env` is
   gitignored).
2. ~~CoinGecko Analyst key claim~~ — form submitted 2026-12-11, key
   received by email same day (valid to 2026-12-31; stored outside the
   repo, mode 600). Code upgraded so the Analyst token-info +
   top_holders endpoints adjudicate mint/freeze authority and holder
   concentration directly (Solana RPC is now the fallback).
   Live brief regenerated 2026-12-11 via the keyless route (free-tier
   new_pools + GeckoTerminal + Solana RPC direct): mint/freeze authority
   now real on-chain verdicts for all enriched pools; holder
   concentration still unknown (public RPC 429s getTokenLargestAccounts
   from shared egress; Analyst key egress remains approval-blocked).
   See LOG.md 2026-12-11.
3. Earn talent profile claim (if not done) so prizes can be received.
4. Possible form field for team X handle (third-party summary only;
   user has no X account) — verify in the live form; fallback: enter the
   Superteam username.
5. Upload demo video (recorded; user account) and paste the link above.
