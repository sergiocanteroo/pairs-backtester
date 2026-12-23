"""Command line entry point. Run it from the project root."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

from pairs_backtester.data import DataError, fetch_prices, file_hash, quality_report

PRICES = Path("data/prices.parquet")
RESULTS = Path("results")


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pairs")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download and check prices")
    parser.parse_args(argv)
    try:
        _fetch()
    except DataError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
