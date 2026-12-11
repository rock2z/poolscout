"""PoolScout configuration: env-driven, everything has a sane default.

The agent runs with zero secrets on the CoinGecko free tier. If
COINGECKO_API_KEY is set (CoinGecko Pro / Analyst key), it is sent as the
`x-cg-pro-api-key` header and unlocks the key-gated token endpoints.
"""
import os
from dataclasses import dataclass, field


def _f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _i(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Config:
    # --- CoinGecko ---
    cg_api_key: str = field(default_factory=lambda: os.environ.get("COINGECKO_API_KEY", "").strip())
    cg_base: str = field(default_factory=lambda: os.environ.get(
        "COINGECKO_API_BASE", "https://api.coingecko.com/api/v3"))
    # GeckoTerminal public API serves the same CoinGecko onchain dataset and
    # is used only as a no-key fallback for token info.
    gt_base: str = field(default_factory=lambda: os.environ.get(
        "GECKOTERMINAL_API_BASE", "https://api.geckoterminal.com/api/v2"))
    # --- Solana ---
    solana_rpc: str = field(default_factory=lambda: os.environ.get(
        "SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com"))
    # --- Scan shape ---
    network: str = "solana"
    pages: int = field(default_factory=lambda: _i("POOLSCOUT_PAGES", 2))
    enrich_top_n: int = field(default_factory=lambda: _i("POOLSCOUT_ENRICH_TOP_N", 12))
    request_pause_s: float = field(default_factory=lambda: _f("POOLSCOUT_REQUEST_PAUSE_S", 4.0))
    # --- Hard filter thresholds (see filters.py; every verdict cites its data) ---
    min_reserve_usd: float = field(default_factory=lambda: _f("POOLSCOUT_MIN_RESERVE_USD", 5000))
    min_volume_h24_usd: float = field(default_factory=lambda: _f("POOLSCOUT_MIN_VOLUME_H24_USD", 1000))
    min_unique_traders_h24: int = field(default_factory=lambda: _i("POOLSCOUT_MIN_UNIQUE_TRADERS_H24", 10))
    max_top1_holder_pct: float = field(default_factory=lambda: _f("POOLSCOUT_MAX_TOP1_HOLDER_PCT", 30.0))
    max_top10_holder_pct: float = field(default_factory=lambda: _f("POOLSCOUT_MAX_TOP10_HOLDER_PCT", 70.0))
    max_pool_age_hours: float = field(default_factory=lambda: _f("POOLSCOUT_MAX_POOL_AGE_HOURS", 48.0))

    def __post_init__(self):
        # Analyst/Pro keys live on pro-api.coingecko.com; the free/demo host
        # rejects them. An explicit COINGECKO_API_BASE always wins.
        if self.cg_api_key and "COINGECKO_API_BASE" not in os.environ:
            self.cg_base = "https://pro-api.coingecko.com/api/v3"

    @property
    def cg_headers(self) -> dict:
        h = {"accept": "application/json"}
        if self.cg_api_key:
            h["x-cg-pro-api-key"] = self.cg_api_key
        return h
