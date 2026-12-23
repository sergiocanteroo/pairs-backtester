import copy
import re

import pytest

from pairs_backtester.report import build_report, number, percent


def metrics(sharpe=-0.1234, trades=3):
    return {
        "annual_return": -0.0123,
        "annual_vol": 0.021,
        "sharpe": sharpe,
        "max_drawdown": -0.05,
        "trades": trades,
        "win_rate": 0.5 if trades else None,
        "mean_holding_days": 20.0 if trades else None,
        "market_beta": 0.01,
    }


def results(first_day, sharpe=-0.1234):
    pair = {"y": "KO", "x": "PEP", "alpha": 0.1, "beta": 1.0, "mean": 0.0, "std": 0.1}
    return {
        "period": [f"{first_day}-02", f"{first_day}-06"],
        "metrics": metrics(sharpe),
        "costs": [{"cost_bps": c, **metrics(sharpe)} for c in (0.0, 5.0, 10.0, 20.0)],
        "bootstrap": {"samples": 2000, "mean_block": 21, "sharpe_interval": [-0.74, 0.52]},
        "placebo": {"p_value": 0.54, "sharpes": [-0.5, 0.0, 0.1, 0.4]},
        "daily": {
            "dates": [f"{first_day}-02", f"{first_day}-03", f"{first_day}-06"],
            "returns": [0.0, 0.01, -0.02],
        },
        "windows": [
            {
                "form_start": "2010-01-04",
                "form_end": "2011-12-30",
                "trade_start": f"{first_day}-02",
                "trade_end": f"{first_day}-06",
                "tested": 270,
                "below_p": 15,
                "fdr_survivors": 1,
                "pairs": [{**pair, "p_value": 0.01, "half_life": 12.0}],
            }
        ],
        "trades": [],
    }


@pytest.fixture
def dev():
    grid = [(z, f) for z in (1.5, 2.0, 2.5) for f in (252, 504, 756)]
    rows = [{"entry_z": z, "formation_days": f, **metrics(z / 10)} for z, f in grid]
    return {**results("2012-01"), "sensitivity": rows, "config": CONFIG}


CONFIG = {"entry_z": 2.0, "formation_days": 504, "cost_bps": 5.0, "p_max": 0.05, "max_pairs": 10}


@pytest.fixture
def holdout():
    return {**results("2020-01"), "verdict": "no concluyente", "config": CONFIG}


def visible_text(html):
    """Page text without scripts, styles or tags."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def render(dev, holdout, tmp_path):
    out = tmp_path / "reports" / "index.html"
    build_report(dev, holdout, out)
    return out.read_text(encoding="utf-8")


def test_report_states_the_verdict_and_its_limits(dev, holdout, tmp_path):
    html = render(dev, holdout, tmp_path)
    text = visible_text(html)
    assert "no concluyente" in text.lower()
    assert "supervivientes" in text
    assert "No es una recomendación de inversión" in text
    assert "−0,12" in text
    assert "−0,74" in text and "0,52" in text and "0,54" in text
    assert "KO/PEP" in text


def test_report_opens_without_a_server_or_internet(dev, holdout, tmp_path):
    html = render(dev, holdout, tmp_path)
    assert "<script src=" not in html
    assert not re.search(r"<link[^>]+href=.http", html)
    assert "Plotly.newPlot" in html


@pytest.mark.parametrize("answer", ["a favor", "en contra", "no concluyente"])
def test_each_verdict_has_its_own_headline(dev, holdout, tmp_path, answer):
    holdout["verdict"] = answer
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", render(dev, holdout, tmp_path), re.S).group(1)
    expected = {"a favor": "sí", "en contra": "no", "no concluyente": "no se puede"}
    assert expected[answer] in heading.lower()


def test_portfolio_that_never_trades(dev, holdout, tmp_path):
    for block in (holdout["metrics"], *holdout["costs"]):
        block.update(metrics(None, trades=0))
    holdout["bootstrap"]["sharpe_interval"] = None
    holdout["placebo"]["p_value"] = None
    holdout["windows"][0]["pairs"] = []
    text = visible_text(render(dev, holdout, tmp_path))
    assert "sin operaciones" in text
    assert "None" not in text and "nan" not in text.lower().split()


def test_sensitivity_shows_every_combination(dev, holdout, tmp_path):
    for i, row in enumerate(dev["sensitivity"]):
        row["sharpe"] = 1.11 + i
    text = visible_text(render(dev, holdout, tmp_path))
    assert all(f"{1 + i},11" in text for i in range(9))


def test_report_is_reproducible_and_leaves_its_input_alone(dev, holdout, tmp_path):
    before = copy.deepcopy((dev, holdout))
    assert render(dev, holdout, tmp_path) == render(dev, holdout, tmp_path)
    assert (dev, holdout) == before


def test_readme_chart_is_written_next_to_the_report(dev, holdout, tmp_path):
    render(dev, holdout, tmp_path)
    svg = (tmp_path / "reports" / "equity.svg").read_text(encoding="utf-8")
    assert svg.startswith("<svg") and "Reserva" in svg and "nan" not in svg


def test_spanish_numbers():
    assert number(-0.1186) == "−0,12"
    assert number(-0.001) == "0,00"
    assert number(3780, 0) == "3.780"
    assert number(None) == "sin operaciones"
    assert percent(-0.00297) == "−0,3\u00a0%"
    assert percent(None) == "sin operaciones"
