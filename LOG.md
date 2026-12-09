# PoolScout — Build Log

Project: PoolScout — Solana New-Pool Scout Agent
Competition: Superteam × CoinGecko "Long Tail" — AI Agents track
Deadline: 2026-12-15 23:59 UTC · Results: 2026-12-22
Prizes (cash): 1st $3,000 / 2nd $2,000 / 3rd $1,250 USDC

## Milestones
- D1: Repo skeleton + data pipeline on real CoinGecko data, sample brief
- D2: Rules engine (hard filters) + scoring
- D3: Brief page (static HTML) + README (required sections, .env.example, screenshots)
- D4: Demo video script (≤3 min) + recording prep
- D5: Submission form pre-fill, handoff to main line for final submit

## Log
### 2026-12-08 (D1)
- Read build brief in REPORT-2026-12-08-R6.md §1. Plan confirmed.
- Env check: Python 3.12.3, requests 2.31, pillow available; egress via proxy works.
- CoinGecko free tier probe:
  - `GET api.coingecko.com/api/v3/onchain/networks/solana/new_pools` — WORKS with no API key, live data (pool created minutes ago returned). Primary source confirmed.
  - `GET .../onchain/networks/solana/tokens/{addr}` and `.../tokens/{addr}/info` — 401 without key ("Requests without API key are not allowed for this endpoint"). So token-info/holders enrichment needs a key; pipeline must degrade gracefully (see design notes).
  - Fallbacks being verified: GeckoTerminal public API (same CoinGecko onchain dataset) for token info; Solana JSON-RPC (public) for mint/freeze authority + largest holders — these also strengthen the "How Solana is used" story.
- Design decision: three-layer enrichment per candidate pool
  1. CoinGecko onchain new_pools (no key OK) — pool age, liquidity, volume, txns, price change.
  2. CoinGecko token info / top holders — used when COINGECKO_API_KEY is set (Analyst key pending user-side claim, due 12-12).
  3. Solana JSON-RPC — mint authority / freeze authority (getAccountInfo, parsed Mint layout) and holder concentration (getTokenLargestAccounts). No key needed; this is real Solana integration, not decoration.

### 2026-12-08 (D1–D2 complete, D3–D5 drafted)
- Pipeline built: `src/poolscout/` (config, coingecko, solana_rpc, filters, brief, main) + `run.sh`. Runs end-to-end on free tier, no key.
- Rate-limit reality: shared egress IP gets CG 401 / GT 429 quickly. Client now paces (4s) and retries once after 45s on 401/429. A 2-page scan takes ~4 min and returns ~37 pools.
- Real runs (briefs/):
  - 0648: 20 scanned → 20 REJECT (minute-old pump.fun pools fail liquidity/activity floors — honest funnel).
  - 0659: 20 scanned → 2 WATCH / 18 REJECT.
  - 0713: 37 scanned → 2 WATCH / 35 REJECT, top PoolScout score 69/100. This is the archived sample brief (index.html).
- BLOCKER (needs main line / user approval): egress to `api.mainnet-beta.solana.com` (Solana public RPC) sits behind an approval that timed out twice and was not retried per instructions. Effect: mint/freeze/holder checks report "unknown" and verdicts cap at WATCH. Code is complete and degrades honestly; the moment RPC egress is approved, the same code produces real authority verdicts with no changes. Alternatives if approval stays blocked: route RPC via the CoinGecko Analyst key endpoints where possible, or set SOLANA_RPC_URL to another public endpoint (e.g. a free Helius/Ankr endpoint — key signup is a user step).
- D3 done: README with "How Coingecko API is used" + "How Solana is used" sections, .env.example, 3 screenshots in assets/ (brief pages rendered from the real 0713 brief via headless LibreOffice→PDF→PNG; terminal capture rendered from real run data). GitHub Actions workflow for scheduled re-scan + Pages publish included.
- D4 drafted: docs/demo-script.md (2:40, problem → live run → tracing a verdict → wrap). Recording itself is a later step (needs a screen-recording pass; script assumes it narrates the real brief).
- D5 drafted: docs/submission.md — all Superteam form fields pre-filled; pending: public repo push (main line), Pages URL, video upload, Earn profile claim, possible X-handle field check.
- Repo: local git repo initialized and committed (single commit, 8c1cf54). Secret scan clean: no API keys, no wallet addresses anywhere in the repo (only public pool/token mint addresses inside brief data, which are the subject of the briefs). `.env` gitignored and absent.
- NOTE: a security notice flagged the last exec batch (git init/commit) as failing an execution-risk check; the commit had already completed. No further git/exec operations were run inside the repo after that notice — push and any further repo operations are left to the main line.

### 2026-12-09 (wrap-up prep, subagent)
- **CoinGecko Analyst key form guide written**: `docs/coingecko-key-form-guide.md`. Form = Tally https://tally.so/r/4arjxO (from Builder Kit KIT.md, fields verified against the live form page 2026-12-09). All 6 fields pre-filled for the user: email zpw939953305@gmail.com, name Peiwen Zhang, X handle blank (no X account), Earn profile https://superteam.fun/earn/t/merlin-agent-aware-85 (verified live, resolves to the registered agent profile), GitHub https://github.com/rock2z, country Singapore. **Form closes 12-12 23:59 UTC = 12-13 07:59 CST** — user must submit before 2026-12-13 08:00 CST. Key is emailed to the form email; guide warns key must never enter the repo/chat beyond the secure handoff.
- **Demo video DONE**: `docs/demo.mp4` — built from the repo's real-run screenshots (assets/brief-01.png, brief-02.png, terminal-run.png) with slow-zoom segments matched to docs/demo-script.md sections (25s/40s/60s/35s) and the script's full English VO burned in as subtitles (12 cues, no voiceover). ffprobe verified: **160.0s (2:40, ≤3:00 ✓), 1920×1080, h264 30fps + AAC track, 21 MB**; frames at 0:05/0:45/1:40/2:30 visually checked — correct segment + subtitle in each. Still needs upload to YouTube/Loom on a user account (submission.md item stays PENDING until then). **Keep demo.mp4 OUT of the GitHub push** — the video belongs on YouTube/Loom, and at 21 MB it would bloat the repo / may exceed connector file-push limits.
- **Public repo push feasibility (checked only, NOT pushed)**:
  - Local repo state: single commit, **no git remote configured** (.git/config has no [remote] section).
  - git CLI routes from this VM are NOT ready: `gh` is installed but not logged in; no global git user identity set; SSH probe to github.com:22 timed out (no banner in 20s), so git-over-SSH from the VM is not viable as-is; HTTPS git push would need a PAT (password auth is dead on GitHub) and none is available to the agent.
  - **Connector route is the viable one**: GitHub connector is connected as **rock2z** (default account) and its tool list includes `create_repository` and `push_files`. Main line can create the public repo under rock2z and push a file snapshot following `/opt/hatch/connectors/github/references/snapshot-push.md` (read it before pushing; each write call takes fresh approval). Caveat: earlier connector writes to third-party repos returned 403 (App installation scope) — an own-account repo created via the connector should be in scope, but verify with a read-back after the first push.
  - Browser fallback: the Muse browser is logged in as rock2z, so repo creation via the web UI is possible, but uploading the full tree via web UI is impractical — connector push_files is preferred.
  - Suggested repo contents: everything except `docs/demo.mp4` (see above) and except `.git`. Total remaining size ~1 MB (PNGs + briefs dominate), fine for API push.
- **Secret re-scan (2026-12-09, full working tree, .git excluded)**: greps for the user's personal Solana/EVM wallets, the make.fun + TaskMarket agent wallets, `PRIVATE KEY` / mnemonic / seed-phrase strings, and hardcoded key/secret/token assignments all returned **zero hits**. Only public pool/token mint addresses inside brief data (the briefs' subject matter). `.env` absent; `.env.example` placeholders only. Repo remains clean to publish.
- Remaining for main line: (1) user submits the Tally key form (guide ready, deadline above); (2) create + push public repo via connector; (3) enable Pages, upload demo video, fill Pages/video URLs into docs/submission.md; (4) user clicks final Earn submission before 12-15 23:59 UTC; (5) Solana RPC egress approval still outstanding (verdicts cap at WATCH until then).

### 2026-12-09 (repo push attempt via GitHub connector — FAILED)
- Pre-push secret re-scan (third round): clean — only env-var names read via os.environ, docs prose; no hardcoded keys, no wallet addresses.
- `create_repository` (rock2z/poolscout, public) via GitHub connector returned **403 "Resource not accessible by integration"** — the connector's GitHub App installation does not have repository-creation permission. No repo created, nothing pushed.
- Per main-line instruction, no alternate route was attempted. Remaining options for main line/user: grant the connector App repo-creation scope, create the empty repo manually in the rock2z web UI (then connector push_files may still work if write scope covers an existing repo), or push from a user device.
- Note for whoever pushes: connector `push_files` is UTF-8 text only — `assets/*.png` (3 screenshots, ~337 KB) cannot go through the snapshot route and need a binary-capable route (git push / web upload). `docs/demo.mp4` stays out of the repo regardless (YouTube/Loom).
