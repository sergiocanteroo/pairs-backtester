"""Strategy parameters, periods and universe. The design document fixes every value here."""

import hashlib
import json
from dataclasses import asdict, dataclass

SECTORS: dict[str, list[str]] = {
    "energy": "XOM CVX COP EOG SLB HAL OXY VLO DVN APA".split(),
    "banks": "JPM BAC WFC C GS MS USB PNC TFC BNY".split(),
    "staples": "KO PEP PG CL KMB GIS MO PM WMT COST".split(),
    "utilities": "NEE DUK SO AEP D EXC XEL ED PEG WEC".split(),
    "health": "JNJ PFE MRK LLY BMY AMGN GILD ABT MDT UNH".split(),
    "industrials": "CAT DE EMR ITW PH ETN UPS FDX UNP CSX".split(),
}
BENCHMARK = "SPY"

# All dates are inclusive.
DOWNLOAD_START = "2008-06-01"
DATA_END = "2026-11-30"
DEV_PERIOD = ("2012-01-03", "2019-12-31")
HOLDOUT_PERIOD = ("2020-01-02", "2026-11-30")

SEED = 20261223
COST_SCENARIOS = (0.0, 5.0, 10.0, 20.0)
PLACEBO_PORTFOLIOS = 1000
BOOTSTRAP_SAMPLES = 2000
MEAN_BLOCK = 21
# Development only.
SENSITIVITY_ENTRY = (1.5, 2.0, 2.5)
SENSITIVITY_FORMATION = (252, 504, 756)


@dataclass(frozen=True)
class StrategyConfig:
    formation_days: int = 504
    trading_days: int = 126
    min_trading_days: int = 21
    entry_z: float = 2.0
    exit_z: float = 0.5
    stop_z: float = 4.0
    max_pairs: int = 10
    max_pairs_per_ticker: int = 2
    p_max: float = 0.05
    beta_min: float = 1 / 3
    beta_max: float = 3.0
    half_life_min: float = 5.0
    half_life_max: float = 63.0
    fdr_q: float = 0.10
    cost_bps: float = 5.0
    borrow_annual: float = 0.005


def config_hash(cfg: StrategyConfig) -> str:
    """SHA-256 of everything that defines the experiment, including how it is validated."""
    content = {
        "strategy": asdict(cfg),
        # As a list, because sorting the keys would hide a change of order.
        "sectors": list(SECTORS.items()),
        "benchmark": BENCHMARK,
        "download_start": DOWNLOAD_START,
        "data_end": DATA_END,
        "dev_period": DEV_PERIOD,
        "holdout_period": HOLDOUT_PERIOD,
        "seed": SEED,
        "cost_scenarios": COST_SCENARIOS,
        "placebo_portfolios": PLACEBO_PORTFOLIOS,
        "bootstrap_samples": BOOTSTRAP_SAMPLES,
        "mean_block": MEAN_BLOCK,
    }
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
