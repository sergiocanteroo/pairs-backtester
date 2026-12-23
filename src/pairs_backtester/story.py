"""Visual story of the holdout result: one web page and three images for the README."""

import json
from pathlib import Path

import numpy as np
from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup

from pairs_backtester.config import SECTORS
from pairs_backtester.report import _equity, number, percent

# The text of the story only makes sense for this verdict.
STORY_VERDICT = "no concluyente"
SECTOR_NAMES = {
    "energy": "Energía",
    "banks": "Bancos",
    "staples": "Consumo básico",
    "utilities": "Eléctricas",
    "health": "Salud",
    "industrials": "Industria",
}
WIDTH, HEIGHT = 1000, 400
GROUPS = 40


def _path(x: np.ndarray, y: np.ndarray) -> str:
    return "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in zip(x, y, strict=True))


def _portfolios(holdout: dict) -> dict:
    """One line per random portfolio, from worst to best, with ours in its real position."""
    real = holdout["metrics"]["sharpe"]
    ordered = np.sort(holdout["placebo"]["sharpes"])
    # Ties count against the strategy, as in the placebo test.
    worse = int((ordered < real).sum())
    values = np.insert(ordered, worse, real)
    top, bottom = max(values.max(), 0), min(values.min(), 0)
    scale = HEIGHT / (top - bottom)
    base = top * scale
    step = WIDTH / len(values)
    lines = [
        f"M{(i + 0.5) * step:.2f} {base:.1f}V{base - value * scale:.1f}"
        for i, value in enumerate(values)
        if i != worse
    ]
    return {
        "groups": ["".join(g) for g in np.array_split(np.array(lines, dtype=object), GROUPS)],
        "base": round(base, 1),
        "x": round((worse + 0.5) * step, 2),
        "y": round(base - real * scale, 1),
        "worse": worse,
        "as_good": len(ordered) - worse,
        "total": len(ordered),
        "values": [round(float(v), 2) for v in values],
    }


def _example() -> dict:
    """Two invented prices that drift apart and meet again. The story labels them as invented."""
    x = np.linspace(0, WIDTH, 260)
    rng = np.random.default_rng(4)
    kernel = np.ones(5) / 5
    wiggle = [np.convolve(rng.normal(0, 9, len(x) + 4), kernel, "valid") for _ in range(2)]
    trend = 300 - 0.12 * x - 26 * np.sin(x / 120)
    gap = 14 * np.sin(x / 48) + 190 * np.exp(-(((x - 560) / 95) ** 2))
    a, b = trend - gap / 2 + wiggle[0], trend + gap / 2 + wiggle[1]
    start, end = np.searchsorted(x, [490, 725])
    inside = slice(start, end + 1)
    area = _path(
        np.concatenate([x[inside], x[inside][::-1]]), np.concatenate([a[inside], b[inside][::-1]])
    )
    return {
        "a": _path(x, a),
        "b": _path(x, b),
        "area": area + "Z",
        "open": {"x": x[start], "a": a[start], "b": b[start]},
        "close": {"x": x[end], "a": a[end], "b": b[end]},
        "end": {"a": a[-1], "b": b[-1]},
    }


def _constellation(holdout: dict) -> dict:
    """Every sector as a ring with its possible pairs, and the pairs chosen in each window."""
    sectors, position = [], {}
    for key, tickers in SECTORS.items():
        stars = []
        for i, ticker in enumerate(tickers):
            angle = 2 * np.pi * i / len(tickers) - np.pi / 2
            cos, sin = np.cos(angle), np.sin(angle)
            star = {"name": ticker, "x": 120 + 80 * cos, "y": 120 + 80 * sin}
            stars.append({**star, "tx": 120 + 100 * cos, "ty": 124 + 98 * sin})
            position[ticker] = (key, star["x"], star["y"])
        web = "".join(
            f"M{a['x']:.1f} {a['y']:.1f}L{b['x']:.1f} {b['y']:.1f}"
            for i, a in enumerate(stars)
            for b in stars[i + 1 :]
        )
        sectors.append({"key": key, "name": SECTOR_NAMES[key], "stars": stars, "web": web})

    windows, names = [], []
    for window in holdout["windows"]:
        paths, lit = dict.fromkeys(SECTORS, ""), []
        for pair in window["pairs"]:
            (sector, x1, y1), (_, x2, y2) = position[pair["y"]], position[pair["x"]]
            paths[sector] += f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}"
            lit += [pair["y"], pair["x"]]
        half = 1 if int(window["trade_start"][5:7]) < 7 else 2
        # A window can start on the last session of the previous half-year.
        year = int(window["trade_start"][:4])
        if window["trade_start"][5:] >= "12-15":
            half, year = 1, year + 1
        windows.append(
            {
                "label": f"{'Primer' if half == 1 else 'Segundo'} semestre de {year}",
                "count": len(window["pairs"]),
                "paths": paths,
                "lit": sorted(set(lit)),
            }
        )
        names.append({frozenset((p["x"], p["y"])) for p in window["pairs"]})
    return {
        "sectors": sectors,
        "windows": windows,
        "stocks": len(position),
        "possible": sum(len(t) * (len(t) - 1) // 2 for t in SECTORS.values()),
        "repeated": sum(len(a & b) for a, b in zip(names, names[1:], strict=False)),
        "repeatable": sum(len(a) for a in names[:-1]),
    }


def _curve(holdout: dict) -> dict:
    """Value of 100 during the holdout, with the grid as percentages of the chart."""
    equity = _equity(holdout)
    low, high = 2 * np.floor(equity.min() / 2), 2 * np.ceil(equity.max() / 2)
    x = np.linspace(0, WIDTH, len(equity))
    y = HEIGHT * (high - equity.to_numpy()) / (high - low)
    years = equity.index.year
    return {
        "path": _path(x, y),
        "grid": [
            {"value": int(v), "top": 100 * (high - v) / (high - low)}
            for v in np.arange(low, high + 1, 2)
        ],
        "years": [
            {"year": int(year), "left": 100 * int(np.argmax(years == year)) / (len(years) - 1)}
            for year in years.unique()
        ],
        "last": float(equity.iloc[-1]),
        "last_top": 100 * (high - equity.iloc[-1]) / (high - low),
        "low": float(low),
        "high": float(high),
        "dates": holdout["daily"]["dates"],
        "values": [round(float(v), 2) for v in equity],
    }


def build_story(dev: dict, holdout: dict, out: Path) -> None:
    """Write the story to `out` and the README images next to it."""
    if holdout["verdict"] != STORY_VERDICT:
        raise ValueError(f"The story is written for the verdict '{STORY_VERDICT}'")
    environment = Environment(
        loader=PackageLoader("pairs_backtester"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters.update(number=number, percent=percent)
    portfolios, sky, curve = _portfolios(holdout), _constellation(holdout), _curve(holdout)
    metrics = holdout["metrics"]
    data = {
        "portfolios": portfolios["values"],
        "ours": portfolios["worse"],
        "windows": sky["windows"],
        "curve": {key: curve[key] for key in ("dates", "values", "low", "high")},
    }
    context = {
        "dev": dev,
        "holdout": holdout,
        "portfolios": portfolios,
        "example": _example(),
        "sky": sky,
        "curve": curve,
        "wins": round(metrics["win_rate"] * metrics["trades"]),
        "first_year": holdout["period"][0][:4],
        "last_year": holdout["period"][1][:4],
        "data": Markup(json.dumps(data, separators=(",", ":"), ensure_ascii=False)),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    for template, name in (
        ("story.html.j2", out.name),
        ("thousand.svg.j2", "mil-carteras.svg"),
        ("pair.svg.j2", "una-pareja.svg"),
        ("sky.svg.j2", "constelacion.svg"),
    ):
        text = environment.get_template(template).render(context)
        out.with_name(name).write_text(text + "\n", encoding="utf-8")
