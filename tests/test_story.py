import copy
import json
import re
import xml.etree.ElementTree as ET

import pytest
from test_report import CONFIG, results, visible_text

from pairs_backtester.story import build_story

IMAGES = ("mil-carteras.svg", "una-pareja.svg", "constelacion.svg")


@pytest.fixture
def dev():
    return {**results("2012-01"), "config": CONFIG}


@pytest.fixture
def holdout():
    out = {**results("2020-01"), "verdict": "no concluyente", "config": CONFIG}
    second = copy.deepcopy(out["windows"][0])
    second["trade_start"] = "2020-12-31"
    second["pairs"].append({**second["pairs"][0], "y": "JPM", "x": "BAC"})
    out["windows"].append(second)
    return out


def render(dev, holdout, tmp_path):
    out = tmp_path / "reports" / "historia.html"
    build_story(dev, holdout, out)
    return out.read_text(encoding="utf-8")


def embedded(html):
    return json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))


def test_our_portfolio_is_placed_among_the_random_ones(dev, holdout, tmp_path):
    html = render(dev, holdout, tmp_path)
    data = embedded(html)
    assert data["portfolios"] == [-0.5, -0.12, 0.0, 0.1, 0.4]
    assert data["ours"] == 1
    text = visible_text(html)
    assert "1 al azar quedaron peor" in text
    assert "3 al azar quedaron igual o mejor" in text


def test_ties_count_against_our_portfolio(dev, holdout, tmp_path):
    holdout["placebo"]["sharpes"] = [-0.5, holdout["metrics"]["sharpe"], 0.4]
    assert "2 al azar quedaron igual o mejor" in visible_text(render(dev, holdout, tmp_path))


def test_windows_show_their_pairs_and_half_year(dev, holdout, tmp_path):
    html = render(dev, holdout, tmp_path)
    first, second = embedded(html)["windows"]
    assert first["label"] == "Primer semestre de 2020" and first["lit"] == ["KO", "PEP"]
    assert second["label"] == "Primer semestre de 2021" and second["count"] == 2
    assert first["paths"]["staples"] and not first["paths"]["banks"]
    text = visible_text(html)
    assert "de 270 parejas" in text
    assert "de 1 elegidas, solo 1 volvieron" in text


def test_story_states_the_verdict_and_its_limits(dev, holdout, tmp_path):
    html = render(dev, holdout, tmp_path)
    text = visible_text(html)
    for words in ("No concluyente", "Ejemplo inventado", "siguen existiendo hoy"):
        assert words in text
    assert "No es una recomendación de inversión" in text
    assert "http" not in html.replace("http-equiv", "")


def test_images_are_valid_and_reproducible(dev, holdout, tmp_path):
    first = render(dev, holdout, tmp_path)
    folder = tmp_path / "reports"
    before = [(folder / name).read_text(encoding="utf-8") for name in IMAGES]
    assert render(dev, holdout, tmp_path) == first
    for name, text in zip(IMAGES, before, strict=True):
        assert (folder / name).read_text(encoding="utf-8") == text
        assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text


def test_story_refuses_a_verdict_it_was_not_written_for(dev, holdout, tmp_path):
    holdout["verdict"] = "a favor"
    with pytest.raises(ValueError, match="no concluyente"):
        render(dev, holdout, tmp_path)
    assert not (tmp_path / "reports").exists()
