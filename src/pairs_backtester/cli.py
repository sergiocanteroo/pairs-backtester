"""Command line entry point. Run it from the project root."""

import argparse
import json
import platform
import sys
from dataclasses import asdict, replace
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from pairs_backtester.config import (
    BENCHMARK,
    BOOTSTRAP_SAMPLES,
    COST_SCENARIOS,
    DEV_PERIOD,
    HOLDOUT_PERIOD,
    MEAN_BLOCK,
    PLACEBO_PORTFOLIOS,
    SECTORS,
    SEED,
    SENSITIVITY_ENTRY,
    SENSITIVITY_FORMATION,
    StrategyConfig,
    config_hash,
)
from pairs_backtester.data import DataError, fetch_prices, file_hash, load_prices, quality_report
from pairs_backtester.metrics import summarize
from pairs_backtester.portfolio import run_backtest, select_all
from pairs_backtester.report import build_report
from pairs_backtester.story import STORY_VERDICT, build_story
from pairs_backtester.validation import (
    HoldoutLocked,
    bootstrap_sharpe,
    claim_holdout,
    placebo_p_value,
    placebo_sharpes,
    verdict,
)
from pairs_backtester.windows import make_windows

PRICES = Path("data/prices.parquet")
RESULTS = Path("results")
REPORT = Path("reports/index.html")
STORY = Path("reports/historia.html")


class ResultsError(ValueError):
    """The saved results are missing or do not belong together."""


def _write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, sort_keys=True, allow_nan=False) + "\n")


def _fetch() -> None:
    raw = fetch_prices(PRICES)
    _write_json(
        RESULTS / "data_quality.json",
        {
            "data_hash": file_hash(PRICES),
            "days": len(raw),
            "first_day": str(raw.index[0].date()),
            "last_day": str(raw.index[-1].date()),
            "tickers": len(raw.columns),
            "quality": quality_report(raw),
            "versions": {"yfinance": version("yfinance")},
        },
    )
    print(f"Saved {len(raw)} days for {len(raw.columns)} tickers to {PRICES}")


def _load(period: tuple[str, str]) -> pd.DataFrame:
    """Prices up to the end of the period, so that nothing later can be used by mistake."""
    if not PRICES.exists():
        raise DataError(f"{PRICES} does not exist; run `pairs fetch` first")
    return load_prices(PRICES).loc[: period[1]]


def _evaluate(prices: pd.DataFrame, period: tuple[str, str], cfg: StrategyConfig, seed: int):
    """Main result, costs, placebo and bootstrap of one period, plus its windows and selections."""
    windows = make_windows(prices.index, period, cfg)
    selections = select_all(prices, SECTORS, windows, cfg)
    main = run_backtest(prices, windows, selections, cfg)
    metrics = summarize(main, prices[BENCHMARK])
    costs = []
    for bps in COST_SCENARIOS:
        scenario = run_backtest(prices, windows, selections, replace(cfg, cost_bps=bps))
        costs.append({"cost_bps": bps, **summarize(scenario, prices[BENCHMARK])})

    interval = bootstrap_sharpe(main.returns.to_numpy(), BOOTSTRAP_SAMPLES, MEAN_BLOCK, seed)
    placebo = placebo_sharpes(prices, SECTORS, windows, selections, cfg, PLACEBO_PORTFOLIOS, seed)
    real = metrics["sharpe"]
    days = prices.index.strftime("%Y-%m-%d")
    content = {
        "period": list(period),
        "config": asdict(cfg),
        "config_hash": config_hash(cfg),
        "data_hash": file_hash(PRICES),
        "versions": {
            "python": platform.python_version(),
            **{p: version(p) for p in ("pairs-backtester", "numpy", "pandas", "statsmodels")},
        },
        "seed": seed,
        "metrics": metrics,
        "costs": costs,
        "bootstrap": {
            "samples": BOOTSTRAP_SAMPLES,
            "mean_block": MEAN_BLOCK,
            "sharpe_interval": interval,
        },
        "placebo": {
            "p_value": None if real is None else placebo_p_value(real, placebo),
            "sharpes": placebo.tolist(),
        },
        "daily": {
            "dates": main.returns.index.strftime("%Y-%m-%d").tolist(),
            "returns": main.returns.tolist(),
        },
        "windows": [
            {
                "form_start": days[w.form_start],
                "form_end": days[w.trade_start - 1],
                "trade_start": days[w.trade_start],
                "trade_end": days[w.trade_end - 1],
                **asdict(s),
            }
            for w, s in zip(windows, selections, strict=True)
        ],
        "trades": main.trades.assign(
            entry_date=main.trades["entry_date"].astype(str).str[:10],
            exit_date=main.trades["exit_date"].astype(str).str[:10],
        ).to_dict("records"),
    }
    return content, selections


def _sensitivity(
    prices: pd.DataFrame, period: tuple[str, str], cfg: StrategyConfig, selections: list
) -> list[dict]:
    """Every entry and formation combination; pairs are chosen again only if formation changes."""
    rows = []
    for formation in SENSITIVITY_FORMATION:
        variant = replace(cfg, formation_days=formation)
        windows = make_windows(prices.index, period, variant)
        chosen = (
            selections
            if formation == cfg.formation_days
            else select_all(prices, SECTORS, windows, variant)
        )
        for entry in SENSITIVITY_ENTRY:
            result = run_backtest(prices, windows, chosen, replace(variant, entry_z=entry))
            summary = summarize(result, prices[BENCHMARK])
            rows.append({"entry_z": entry, "formation_days": formation, **summary})
    return rows


def _dev(seed: int) -> None:
    cfg = StrategyConfig()
    prices = _load(DEV_PERIOD)
    content, selections = _evaluate(prices, DEV_PERIOD, cfg, seed)
    content["sensitivity"] = _sensitivity(prices, DEV_PERIOD, cfg, selections)
    _write_json(RESULTS / "dev.json", content)
    print(f"Saved {RESULTS / 'dev.json'}")


def _holdout() -> None:
    cfg = StrategyConfig()
    prices = _load(HOLDOUT_PERIOD)
    claim_holdout(RESULTS / "holdout_lock.json", config_hash(cfg), file_hash(PRICES))
    content, _ = _evaluate(prices, HOLDOUT_PERIOD, cfg, SEED)
    content["verdict"] = verdict(
        content["bootstrap"]["sharpe_interval"], content["placebo"]["p_value"]
    )
    _write_json(RESULTS / "holdout.json", content)
    print(f"Saved {RESULTS / 'holdout.json'}")


def _report() -> None:
    paths = [RESULTS / "dev.json", RESULTS / "holdout.json"]
    if missing := [str(p) for p in paths if not p.exists()]:
        raise ResultsError(f"Missing results: {', '.join(missing)}")
    dev, holdout = (json.loads(p.read_text()) for p in paths)
    if any(dev[key] != holdout[key] for key in ("config_hash", "data_hash")):
        raise ResultsError("Both results need the same configuration and data; run `pairs dev`")
    build_report(dev, holdout, REPORT)
    print(f"Saved {REPORT}")
    if holdout["verdict"] == STORY_VERDICT:
        build_story(dev, holdout, STORY)
        print(f"Saved {STORY}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pairs")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download and check prices")
    dev = commands.add_parser("dev", help="run the development period")
    dev.add_argument("--seed", type=int, default=SEED)
    holdout = commands.add_parser("holdout", help="open the holdout period, once")
    holdout.add_argument("--confirm", action="store_true")
    commands.add_parser("report", help="build the HTML report from the saved results")
    args = parser.parse_args(argv)
    if args.command == "holdout" and not args.confirm:
        print("error: opening the holdout needs --confirm", file=sys.stderr)
        return 2
    try:
        if args.command == "fetch":
            _fetch()
        elif args.command == "dev":
            _dev(args.seed)
        elif args.command == "report":
            _report()
        else:
            _holdout()
    except (DataError, HoldoutLocked, ResultsError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
