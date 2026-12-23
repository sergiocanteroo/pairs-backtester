"""Turn the saved development and holdout results into one self-contained HTML page."""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup
from plotly.offline import get_plotlyjs

NO_TRADES = "sin operaciones"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
DEV_COLOR, HOLDOUT_COLOR, PLACEBO_COLOR = "#8a8a8a", "#257de0", "#c3c8ce"
POSITIVE_TINT, NEGATIVE_TINT = (132, 185, 243), (243, 154, 154)
# The README chart matches the other README images, not the report.
README_PAPER, README_OURS, README_GRID = "#eef2f6", "#e03c14", "#cfd8e3"
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"

HEADLINES = {
    "a favor": "Sí: elegir pares por cointegración aportó algo, después de costes",
    "en contra": "No: elegir pares por cointegración perdió dinero, después de costes",
    "no concluyente": "No se puede afirmar que elegir pares por cointegración aporte algo",
}


def number(value: float | None, decimals: int = 2) -> str:
    """Spanish format: decimal comma, thousands point and a real minus sign."""
    if value is None:
        return NO_TRADES
    text = f"{abs(value):,.{decimals}f}".translate(str.maketrans(",.", ".,"))
    is_zero = not text.strip("0,.")
    return text if value >= 0 or is_zero else f"−{text}"


def percent(value: float | None, decimals: int = 1) -> str:
    return NO_TRADES if value is None else f"{number(100 * value, decimals)}\u00a0%"


def day(iso: str) -> str:
    return pd.Timestamp(iso).strftime("%d/%m/%Y")


def _equity(result: dict) -> pd.Series:
    """Value of 100 invested at the start of the period."""
    daily = result["daily"]
    return (1 + pd.Series(daily["returns"], pd.to_datetime(daily["dates"]))).cumprod() * 100


def _drawdown(result: dict) -> pd.Series:
    equity = _equity(result)
    return 100 * (equity / equity.cummax().clip(lower=100) - 1)


def _chart(name: str, figure: go.Figure, height: int) -> Markup:
    figure.update_layout(
        height=height,
        margin={"l": 8, "r": 8, "t": 28, "b": 8},
        font={"family": FONT, "size": 13, "color": MUTED},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        separators=",.",
        dragmode=False,
        hoverlabel={"bgcolor": "#ffffff", "font": {"color": INK, "family": FONT}},
        legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
    )
    axis = {"fixedrange": True, "automargin": True, "zeroline": False, "gridcolor": GRID}
    figure.update_xaxes(**axis)
    figure.update_yaxes(**axis)
    return Markup(
        figure.to_html(
            full_html=False,
            include_plotlyjs=False,
            div_id=name,
            config={"displayModeBar": False, "responsive": True},
        )
    )


def _interval_chart(dev: dict, holdout: dict) -> go.Figure:
    figure = go.Figure()
    ends = [0.0]
    for label, result, color in (
        ("Desarrollo", dev, DEV_COLOR),
        ("Reserva", holdout, HOLDOUT_COLOR),
    ):
        real, interval = result["metrics"]["sharpe"], result["bootstrap"]["sharpe_interval"]
        if real is None or interval is None:
            continue
        low, high = interval
        text = f"{number(real)}  (de {number(low)} a {number(high)})"
        figure.add_scatter(
            x=[low, high], y=[label] * 2, mode="lines", line={"color": color, "width": 6},
            opacity=0.35, hoverinfo="skip",
        )  # fmt: skip
        figure.add_scatter(
            x=[real], y=[label], mode="markers",
            hovertemplate=f"{label}: Sharpe {text}<extra></extra>",
            marker={"color": color, "size": 14, "line": {"color": "#ffffff", "width": 2}},
        )  # fmt: skip
        figure.add_annotation(
            x=real, y=label, text=text, yshift=20, showarrow=False,
            font={"color": INK}, bgcolor="#ffffff", borderpad=1,
        )  # fmt: skip
        ends += [low, high]
    figure.add_vline(x=0, line={"color": MUTED, "width": 1.5, "dash": "6px,4px"})
    figure.update_layout(showlegend=False)
    figure.update_xaxes(
        title="Sharpe neto e intervalo del 95 %",
        tickformat=".1f",
        range=[min(ends) - 0.1, max(ends) + 0.1],
    )
    figure.update_yaxes(showgrid=False, range=[-0.5, 1.7], tickfont={"color": INK})
    return figure


def _time_chart(dev: dict, holdout: dict, series, unit: str, fill: bool) -> go.Figure:
    figure = go.Figure()
    for label, result, color, rgba in (
        ("Desarrollo", dev, DEV_COLOR, "rgba(138,138,138,0.12)"),
        ("Reserva", holdout, HOLDOUT_COLOR, "rgba(37,125,224,0.12)"),
    ):
        values = series(result).round(3)
        figure.add_scatter(
            x=values.index.strftime("%Y-%m-%d").tolist(), y=values.tolist(), name=label,
            mode="lines", line={"color": color, "width": 2},
            fill="tozeroy" if fill else None, fillcolor=rgba if fill else None,
            hovertemplate=f"{label}, %{{x|%d/%m/%Y}}: %{{y:.1f}}{unit}<extra></extra>",
        )  # fmt: skip
        figure.add_annotation(
            x=result["daily"]["dates"][0], y=1, yref="paper", yanchor="bottom", xanchor="left",
            yshift=6, text=f"<b>{label}</b>", showarrow=False, font={"color": INK},
        )  # fmt: skip
    figure.add_vline(x=holdout["daily"]["dates"][0], line={"color": MUTED, "width": 1})
    figure.update_layout(showlegend=False)
    figure.update_xaxes(tickformat="%Y", showgrid=False)
    figure.update_yaxes(ticksuffix=unit)
    return figure


def _cost_chart(dev: dict, holdout: dict) -> go.Figure:
    figure = go.Figure()
    for label, result, color in (
        ("Reserva", holdout, HOLDOUT_COLOR),
        ("Desarrollo", dev, DEV_COLOR),
    ):
        figure.add_scatter(
            x=[c["cost_bps"] for c in result["costs"]], y=[c["sharpe"] for c in result["costs"]],
            name=label, mode="lines+markers", line={"color": color, "width": 2},
            marker={"size": 9, "line": {"color": "#ffffff", "width": 2}},
            hovertemplate=f"{label}, %{{x:.0f}} pb: Sharpe %{{y:.2f}}<extra></extra>",
        )  # fmt: skip
    figure.add_hline(y=0, line={"color": MUTED, "width": 1.5, "dash": "6px,4px"})
    figure.update_xaxes(
        title="Coste por operación, en puntos básicos", tickvals=[0, 5, 10, 20], showgrid=False
    )
    figure.update_yaxes(title="Sharpe neto", tickformat=".1f")
    return figure


def _placebo_chart(holdout: dict) -> go.Figure:
    sharpes = np.array(holdout["placebo"]["sharpes"])
    low, high = np.floor(sharpes.min() * 10), np.ceil(sharpes.max() * 10)
    edges = np.arange(low, max(high, low + 1) + 1) / 10
    counts, _ = np.histogram(sharpes, edges)
    ranges = [f"{number(a, 1)} a {number(b, 1)}" for a, b in zip(edges, edges[1:], strict=False)]
    figure = go.Figure(
        go.Bar(
            x=((edges[:-1] + edges[1:]) / 2).tolist(), y=counts.tolist(), customdata=ranges,
            marker={"color": PLACEBO_COLOR},
            hovertemplate="Sharpe de %{customdata}: %{y} carteras<extra></extra>",
        )
    )  # fmt: skip
    real = holdout["metrics"]["sharpe"]
    if real is not None:
        figure.add_vline(x=real, line={"color": HOLDOUT_COLOR, "width": 2})
        figure.add_annotation(
            x=real, y=1, yref="paper", yanchor="bottom", showarrow=False, font={"color": INK},
            text=f"<b>Nuestra cartera: {number(real)}</b>",
        )  # fmt: skip
    figure.update_layout(bargap=0.08, showlegend=False)
    figure.update_xaxes(title="Sharpe neto de cada cartera al azar", tickformat=".1f")
    figure.update_yaxes(title="Carteras")
    return figure


def _tint(sharpe: float | None) -> str:
    """White at 0, blue above and red below, saturating at 1."""
    if sharpe is None:
        return "#ffffff"
    pole = POSITIVE_TINT if sharpe > 0 else NEGATIVE_TINT
    strength = min(abs(sharpe), 1)
    return "rgb({},{},{})".format(*(round(255 + (c - 255) * strength) for c in pole))


def _sensitivity_table(dev: dict) -> dict:
    rows = dev["sensitivity"]
    by_key = {(r["entry_z"], r["formation_days"]): r["sharpe"] for r in rows}
    config = dev["config"]
    formations = sorted({f for _, f in by_key})
    return {
        "formations": formations,
        "rows": [
            {
                "entry": entry,
                "cells": [
                    {
                        "sharpe": by_key[entry, f],
                        "tint": _tint(by_key[entry, f]),
                        "chosen": (entry, f) == (config["entry_z"], config["formation_days"]),
                    }
                    for f in formations
                ],
            }
            for entry in sorted({e for e, _ in by_key})
        ],
    }


def _pair_counts(result: dict) -> dict:
    windows = result["windows"]
    tested = sum(w["tested"] for w in windows)
    return {
        "tested": tested,
        "below_p": sum(w["below_p"] for w in windows),
        "by_chance": tested * result["config"]["p_max"],
        "fdr": sum(w["fdr_survivors"] for w in windows),
        "chosen": sum(len(w["pairs"]) for w in windows),
    }


def _equity_svg(dev: dict, holdout: dict) -> str:
    """Static version of the equity chart for the README."""
    width, height, left, right, top, bottom = 860, 340, 48, 16, 40, 34
    curves = [_equity(dev), _equity(holdout)]
    first, last = curves[0].index[0], curves[1].index[-1]
    low = 2 * np.floor(min(c.min() for c in curves) / 2)
    high = 2 * np.ceil(max(c.max() for c in curves) / 2)

    def x(date) -> float:
        return left + (width - left - right) * ((date - first) / (last - first))

    def y(value) -> float:
        return top + (height - top - bottom) * (high - value) / (high - low)

    def text(x_pos, y_pos, content, extra="") -> str:
        return f'<text x="{x_pos:.1f}" y="{y_pos:.1f}" {extra}>{content}</text>'

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        f'font-family="{FONT}" font-size="13" fill="{MUTED}">',
        "<title>Valor de 100 invertidos al inicio de cada periodo, neto de costes</title>",
        f'<rect width="{width}" height="{height}" fill="{README_PAPER}"/>',
    ]
    for value in np.arange(low, high + 1, 2):
        parts.append(
            f'<path d="M{left} {y(value):.1f}H{width - right}" stroke="{README_GRID}" fill="none"/>'
        )
        parts.append(text(left - 8, y(value) + 4, f"{value:.0f}", 'text-anchor="end"'))
    for year in range(first.year, last.year + 1, 2):
        date = max(pd.Timestamp(year, 1, 1), first)
        parts.append(text(x(date), height - 12, year))
    boundary = x(curves[1].index[0])
    parts.append(f'<path d="M{boundary:.1f} {top}V{height - bottom}" stroke="{MUTED}"/>')
    for label, curve, color in zip(
        ("Desarrollo", "Reserva"), curves, (DEV_COLOR, README_OURS), strict=True
    ):
        points = pd.concat([curve.iloc[::5], curve.iloc[-1:]])
        path = " ".join(f"{x(d):.1f},{y(v):.1f}" for d, v in points.items())
        parts.append(
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round"/>'
        )
        parts.append(
            text(x(curve.index[0]) + 6, top - 14, label, f'fill="{INK}" font-weight="600"')
        )
    return "\n".join([*parts, "</svg>\n"])


def build_report(dev: dict, holdout: dict, out: Path) -> None:
    """Write the page to `out` and the README chart next to it."""
    environment = Environment(
        loader=PackageLoader("pairs_backtester"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters.update(number=number, percent=percent, day=day)
    placebo, real = np.array(holdout["placebo"]["sharpes"]), holdout["metrics"]["sharpe"]
    interval = holdout["bootstrap"]["sharpe_interval"]
    html = environment.get_template("report.html.j2").render(
        headline=HEADLINES[holdout["verdict"]],
        dev=dev,
        holdout=holdout,
        placebo_total=len(placebo),
        placebo_as_good=None if real is None else int((placebo >= real).sum()),
        half_width=None if interval is None else (interval[1] - interval[0]) / 2,
        sensitivity=_sensitivity_table(dev),
        counts=_pair_counts(holdout),
        plotly=Markup(get_plotlyjs()),
        charts={
            "interval": _chart("interval", _interval_chart(dev, holdout), 210),
            "equity": _chart("equity", _time_chart(dev, holdout, _equity, "", False), 340),
            "drawdown": _chart("drawdown", _time_chart(dev, holdout, _drawdown, " %", True), 260),
            "costs": _chart("costs", _cost_chart(dev, holdout), 320),
            "placebo": _chart("placebo", _placebo_chart(holdout), 320),
        },
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    out.with_name("equity.svg").write_text(_equity_svg(dev, holdout), encoding="utf-8")
