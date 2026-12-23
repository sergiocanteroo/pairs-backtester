"""Download, check and store daily adjusted prices."""

import hashlib
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from pairs_backtester.config import BENCHMARK, DATA_END, DOWNLOAD_START, SECTORS

UNIVERSE = [ticker for sector in SECTORS.values() for ticker in sector] + [BENCHMARK]
MAX_RETRIES = 3
LARGE_MOVE = 0.5


class DataError(ValueError):
    """The price data cannot be trusted."""


def _missing(raw: pd.DataFrame, expected: list[str]) -> list[str]:
    return [t for t in expected if t not in raw.columns or raw[t].isna().all()]


def validate_prices(raw: pd.DataFrame, expected: list[str]) -> pd.DataFrame:
    """Return `expected` columns in date order, with gaps filled forward only."""
    if missing := _missing(raw, expected):
        raise DataError(f"No prices for: {', '.join(missing)}")
    if raw.index.has_duplicates:
        repeated = raw.index[raw.index.duplicated()].unique()
        raise DataError(f"Repeated dates: {', '.join(str(d.date()) for d in repeated)}")
    prices = raw[expected].sort_index()
    invalid = (prices <= 0) | np.isinf(prices)
    if invalid.any(axis=None):
        raise DataError(f"Invalid prices for: {', '.join(prices.columns[invalid.any()])}")
    return prices.ffill()


def quality_report(raw: pd.DataFrame) -> dict:
    """Describe raw prices before any filling.

    `missing_days` counts gaps between a ticker's first and last price; `stale_from` is the
    first day without a price for tickers that stop trading before the data ends.
    """
    raw = raw.sort_index()
    first_date, missing_days, stale_from = {}, {}, {}
    for ticker in raw.columns:
        prices = raw[ticker]
        first, last = prices.first_valid_index(), prices.last_valid_index()
        if first is None:
            continue
        first_date[ticker] = str(first.date())
        if gaps := int(prices.loc[first:last].isna().sum()):
            missing_days[ticker] = gaps
        if last != raw.index[-1]:
            stale_from[ticker] = str(raw.index[raw.index.get_loc(last) + 1].date())
    changes = raw.ffill().pct_change(fill_method=None)
    large_moves = [
        {"ticker": ticker, "date": str(date.date()), "change": float(change)}
        for ticker in raw.columns
        for date, change in changes[ticker][changes[ticker].abs() > LARGE_MOVE].items()
    ]
    return {
        "first_date": first_date,
        "missing_days": missing_days,
        "stale_from": stale_from,
        "large_moves": large_moves,
    }


def _download(tickers: list[str]) -> pd.DataFrame:
    # yfinance treats `end` as exclusive.
    end = str((pd.Timestamp(DATA_END) + pd.Timedelta(days=1)).date())
    raw = yf.download(tickers, start=DOWNLOAD_START, end=end, auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        return pd.DataFrame()
    return raw["Close"]


def fetch_prices(path: Path) -> pd.DataFrame:
    """Download the universe and store it unfilled, so gaps stay visible. All or nothing."""
    raw = pd.DataFrame()
    for attempt in range(MAX_RETRIES + 1):
        missing = _missing(raw, UNIVERSE)
        if not missing:
            break
        if attempt:
            time.sleep(2**attempt)
        new = _download(missing).dropna(axis="columns", how="all")
        raw = pd.concat([raw, new], axis=1).sort_index() if not raw.empty else new
    validate_prices(raw, UNIVERSE)
    raw = raw[UNIVERSE].sort_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(path)
    return raw


def load_prices(path: Path) -> pd.DataFrame:
    """Read stored prices, validated and filled forward."""
    return validate_prices(pd.read_parquet(path), UNIVERSE)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
