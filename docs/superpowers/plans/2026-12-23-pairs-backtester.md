# Pairs Backtester Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Medir si elegir pares por cointegración aporta algo después de costes y fuera de muestra.

**Architecture:** Paquete Python con funciones puras: datos → ventanas → selección → señales → motor → cartera → validación. La línea de comandos une las piezas y escribe JSON; el informe solo lee esos JSON.

**Tech Stack:** Python 3.12, uv, numpy, pandas, statsmodels, yfinance, pyarrow, plotly, jinja2, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-23-pairs-backtester-design.md`

## Global Constraints
- Los parámetros son los del diseño y viven solo en `config.py`.
- Señal al cierre de t, ejecución al cierre de t+1.
- Ningún test usa internet.
- En `pyproject.toml`: `[tool.ruff]` con `line-length = 100` y `extend-exclude = ["docs"]`; `[tool.ruff.lint]` con `select = ["E", "F", "I", "B", "UP"]`. Sin más reglas.
- `data/` no se sube a git; `results/` y `reports/` sí.
- Toda función aleatoria recibe `seed: int`; valor por defecto en la CLI: 20261223.
- `pairs holdout` solo se ejecuta desde `/abrir-reserva`, que inicia Sergio.
- `results/` se genera con comandos del proyecto; su edición manual está bloqueada.
- Código y commits en inglés; informe y README en español.

## Review Focus
1. Yahoo devuelve una descarga vacía o parcial → error claro que nombra los tickers; no se guarda nada (Tarea 1).
2. Una ventana no tiene ningún par válido → rentabilidad 0 y el proceso sigue (Tarea 5).
3. Una acción deja de tener precios mientras se opera → se mantiene el último precio y se anota (Tarea 1).
4. La cartera nunca opera → Sharpe `None`, no infinito ni error (Tarea 5).
5. Se intenta repetir la reserva con otra configuración → rechazo (Tarea 6).

## Mapa de archivos
| Archivo en `src/pairs_backtester/` | Responsabilidad |
|---|---|
| `config.py` | Parámetros, fechas, sectores y huella |
| `data.py` | Descargar, validar y guardar precios |
| `windows.py` | Ventanas de formación y operativa |
| `cointegration.py` | Test, regresión, vida media y Benjamini-Hochberg |
| `selection.py` | Elegir pares en una ventana |
| `signals.py` | De z a posición objetivo |
| `engine.py` | Contabilidad de un par |
| `portfolio.py` | Unir ventanas en una cartera |
| `metrics.py` | Rentabilidad, Sharpe y caída |
| `validation.py` | Bootstrap, placebo, veredicto y cerrojo |
| `report.py`, `templates/report.html.j2` | Informe |
| `cli.py` | Comandos |

Los tests van en `tests/test_<módulo>.py`; las series sintéticas, en `tests/synthetic.py`.

## Calendario y puntos de control
| Día | Tareas | Punto de control |
|---|---|---|
| 23 dic | 1-2 | A: datos correctos |
| 24 dic | 3-4 | — |
| 25 dic | Libre o margen | — |
| 26 dic | 5-6 | B: revisar desarrollo y congelar |
| 27 dic | 7 | C: leer el resultado de la reserva |
| 28 dic | 8 | D: publicar |

Si hay retraso, se recorta en este orden: comprobación automática en GitHub, gráfico de caídas, tabla de pares del informe. No se recortan las pruebas de futuro, el placebo ni el cerrojo.

---

### Task 1: Proyecto, configuración y datos

**Files:** Create `pyproject.toml`, `.python-version`, `src/pairs_backtester/{__init__,config,data,cli}.py`, `tests/{test_config,test_data}.py`, `docs/decisiones.md`

**Interfaces — Produces:**
- `StrategyConfig` (dataclass congelada): `formation_days=504, trading_days=126, min_trading_days=21, entry_z=2.0, exit_z=0.5, stop_z=4.0, max_pairs=10, max_pairs_per_ticker=2, p_max=0.05, beta_min=1/3, beta_max=3.0, half_life_min=5.0, half_life_max=63.0, fdr_q=0.10, cost_bps=5.0, borrow_annual=0.005`
- `config_hash(cfg: StrategyConfig) -> str`: SHA-256 del JSON con claves ordenadas, incluidos sectores y fechas
- `SECTORS: dict[str, list[str]]`, `BENCHMARK = "SPY"`, `DOWNLOAD_START`, `DATA_END`, `DEV_PERIOD`, `HOLDOUT_PERIOD`
- `validate_prices(raw: pd.DataFrame, expected: list[str]) -> pd.DataFrame`; lanza `DataError(ValueError)`
- `quality_report(raw: pd.DataFrame) -> dict`: claves `first_date`, `missing_days`, `stale_from`, `large_moves`
- `fetch_prices(path: Path) -> pd.DataFrame`; `load_prices(path: Path) -> pd.DataFrame`; `file_hash(path: Path) -> str`

- [x] **Step 1:** Si no hay repositorio, `git init`. Crear el proyecto con `uv`, layout `src`, script `pairs = "pairs_backtester.cli:main"` y dependencias del Tech Stack. Primer commit con los archivos ya entregados, incluidos `.claude/` y `.gitignore`.
- [x] **Step 2: Tests que fallan**

```python
def test_universe():
    names = [t for s in SECTORS.values() for t in s]
    assert len(names) == len(set(names)) == 60
    assert all(len(s) == 10 for s in SECTORS.values())

def test_hash_changes_with_config():
    assert config_hash(StrategyConfig()) != config_hash(StrategyConfig(entry_z=2.5))

def test_missing_ticker_is_named():
    raw = pd.DataFrame({"KO": [1.0, 2.0]}, index=pd.bdate_range("2020-01-01", periods=2))
    with pytest.raises(DataError, match="PEP"):
        validate_prices(raw, ["KO", "PEP"])

def test_empty_and_nonpositive_rejected():
    with pytest.raises(DataError):
        validate_prices(pd.DataFrame(), ["KO"])
    raw = pd.DataFrame({"KO": [1.0, 0.0]}, index=pd.bdate_range("2020-01-01", periods=2))
    with pytest.raises(DataError, match="KO"):
        validate_prices(raw, ["KO"])

def test_gaps_forward_filled_never_backfilled():
    raw = pd.DataFrame({"KO": [np.nan, 10.0, np.nan, 11.0]}, index=pd.bdate_range("2020-01-01", periods=4))
    out = validate_prices(raw, ["KO"])["KO"]
    assert np.isnan(out.iloc[0]) and out.iloc[2] == 10.0

def test_stale_ticker_is_reported():
    raw = pd.DataFrame({"KO": [10.0, 11.0, np.nan, np.nan], "PEP": [1.0, 2.0, 3.0, 4.0]},
                       index=pd.bdate_range("2020-01-01", periods=4))
    assert quality_report(raw)["stale_from"] == {"KO": "2020-01-03"}
```

- [x] **Step 3:** `uv run pytest` → FAIL por importación.
- [x] **Step 4:** Implementar. `validate_prices` ordena fechas, exige que sean únicas y rellena solo hacia delante. Una columna totalmente vacía cuenta como ausente. `fetch_prices` usa `yf.download(..., auto_adjust=True)`, valida antes de escribir y reintenta hasta 3 veces solo lo que falte. `end` de yfinance es exclusivo: pasar 2026-12-01. `large_moves` lista variaciones diarias de más del 50 %.
- [x] **Step 5:** `uv run pytest` → PASS; `uv run ruff check .` → sin avisos.
- [x] **Step 6:** Añadir en `cli.py` el comando `pairs fetch` y ejecutarlo una vez. Guarda `data/prices.parquet` y `results/data_quality.json`, con informe de calidad, huella y versión de yfinance. Si un ticker ya no existe, no sustituirlo por cuenta propia: llevarlo al punto de control.
- [x] **Step 7:** Commit `feat: add config and validated price data`.

**Punto de control A.** Enseñar a Sergio las fechas, huecos y movimientos extraños. Pregunta que debe poder responder: *¿por qué una lista elegida hoy favorece a la estrategia?*

### Task 2: Estadística de un par

**Files:** Create `src/pairs_backtester/cointegration.py`, `tests/{synthetic,test_cointegration}.py`

**Interfaces — Produces:**
- `PairFit` (dataclass congelada): `y: str, x: str, alpha: float, beta: float, mean: float, std: float, half_life: float, p_value: float`
- `fit_spread(log_y: np.ndarray, log_x: np.ndarray) -> tuple[float, float, np.ndarray]`
- `half_life(spread: np.ndarray) -> float`
- `evaluate_pair(log_a: pd.Series, log_b: pd.Series) -> PairFit`
- `benjamini_hochberg(p: np.ndarray, q: float) -> np.ndarray` (booleanos en el orden original)
- En `tests/synthetic.py`: `make_pair(n, beta, phi, seed) -> tuple[np.ndarray, np.ndarray]`

- [x] **Step 1:** Crear `make_pair`. El orden de los sorteos fija los resultados esperados:

```python
def make_pair(n, beta, phi, seed):
    rng = np.random.default_rng(seed)
    log_x = 4 + np.cumsum(rng.normal(0, 0.012, n))
    shocks = rng.normal(0, 0.01, n)
    spread = np.zeros(n)
    for t in range(1, n):
        spread[t] = phi * spread[t - 1] + shocks[t]
    return np.exp(0.5 + beta * log_x + spread), np.exp(log_x)
```

- [x] **Step 2: Tests que fallan**

```python
def test_fit_recovers_beta():
    log_x = np.linspace(1, 2, 50)
    alpha, beta, spread = fit_spread(0.3 + 1.7 * log_x, log_x)
    assert (alpha, beta) == pytest.approx((0.3, 1.7))
    assert np.abs(spread).max() < 1e-10

def test_half_life():
    spread = np.zeros(20_000)
    rng = np.random.default_rng(0)
    for t in range(1, len(spread)):
        spread[t] = 0.9 * spread[t - 1] + rng.normal()
    assert half_life(spread) == pytest.approx(6.58, rel=0.10)
    assert half_life(np.arange(100.0) ** 2) == np.inf
    assert half_life(np.zeros(100)) == np.inf

def test_power_and_false_positives():
    def rejections(beta, phi, offset):
        hits = 0
        for seed in range(100):
            y, x = make_pair(504, beta, phi, offset + seed)
            fit = evaluate_pair(pd.Series(np.log(y), name="Y"), pd.Series(np.log(x), name="X"))
            hits += fit.p_value < 0.05
        return hits
    assert rejections(1.0, 0.90, 0) >= 90
    assert rejections(0.0, 1.0, 1000) <= 12

def test_benjamini_hochberg():
    assert benjamini_hochberg(np.array([.01, .04, .03, .5]), .10).tolist() == [True, True, True, False]
    assert not benjamini_hochberg(np.array([.2, .3]), .10).any()
```

- [x] **Step 3:** `uv run pytest tests/test_cointegration.py` → FAIL.
- [x] **Step 4:** Implementar. Usar `statsmodels.tsa.stattools.coint(..., maxlag=10, autolag="aic")` en ambos sentidos. Desviación con `ddof=0`. Vida media: pendiente k de Δs sobre s anterior con constante; `-ln(2)/ln(1+k)` si −1 < k < 0, infinito en otro caso, incluida varianza 0.
- [x] **Step 5:** Repetir → PASS.
- [x] **Step 6:** Commit `feat: add cointegration statistics`.

### Task 3: Ventanas y selección

**Files:** Create `src/pairs_backtester/{windows,selection}.py`, `tests/{test_windows,test_selection}.py`

**Interfaces — Consumes:** `StrategyConfig`, `PairFit`, `evaluate_pair`, `benjamini_hochberg`
**Produces:**
- `Window` (dataclass congelada): `form_start: int, trade_start: int, trade_end: int`; posiciones en el índice, extremo final excluido
- `make_windows(index: pd.DatetimeIndex, period: tuple[str, str], cfg) -> list[Window]`
- `Selection` (dataclass): `pairs: list[PairFit], tested: int, below_p: int, fdr_survivors: int`
- `choose_pairs(fits: list[PairFit], cfg) -> list[PairFit]`
- `select_pairs(formation: pd.DataFrame, sectors: dict[str, list[str]], cfg) -> Selection`

- [x] **Step 1: Tests que fallan**

```python
def test_windows_do_not_overlap():
    index = pd.bdate_range("2010-01-01", periods=1000)
    period = (str(index[504].date()), str(index[-1].date()))
    windows = make_windows(index, period, StrategyConfig())
    assert [(w.form_start, w.trade_start, w.trade_end) for w in windows] == [
        (0, 504, 630), (126, 630, 756), (252, 756, 882), (378, 882, 1000)]

def test_short_tail_dropped_and_history_required():
    index = pd.bdate_range("2010-01-01", periods=640)
    period = (str(index[504].date()), str(index[-1].date()))
    assert len(make_windows(index, period, StrategyConfig())) == 1
    with pytest.raises(ValueError, match="formation"):
        make_windows(index, (str(index[100].date()), str(index[-1].date())), StrategyConfig())

def fit(y, x, p=0.01, beta=1.0, hl=10.0):
    return PairFit(y, x, 0.0, beta, 0.0, 1.0, hl, p)

def test_filters_order_and_ticker_cap():
    fits = [fit("A", "B", .03), fit("A", "C", .01), fit("A", "D", .02),
            fit("E", "F", .05), fit("G", "H", beta=4), fit("I", "J", hl=100)]
    assert [(f.y, f.x) for f in choose_pairs(fits, StrategyConfig())] == [("A", "C"), ("A", "D")]

def test_only_same_sector_and_complete_history():
    rng = np.random.default_rng(1)
    prices = pd.DataFrame(np.exp(rng.normal(0, .01, (504, 4)).cumsum(0)), columns=list("ABCD"))
    prices.loc[0, "D"] = np.nan
    result = select_pairs(prices, {"one": ["A", "B"], "two": ["C", "D"]}, StrategyConfig())
    assert result.tested == 1
```

- [x] **Step 2:** `uv run pytest tests/test_windows.py tests/test_selection.py` → FAIL.
- [x] **Step 3:** Implementar. La última ventana se recorta al final del periodo y se descarta si tiene menos de `min_trading_days`. `below_p` cuenta p < `p_max` antes de los demás filtros; `fdr_survivors`, sobre todos los probados.
- [x] **Step 4:** Repetir → PASS.
- [x] **Step 5:** Commit `feat: add walk-forward windows and pair selection`.

### Task 4: Señales y contabilidad

**Files:** Create `src/pairs_backtester/{signals,engine}.py`, `tests/{test_signals,test_engine}.py`

**Interfaces — Consumes:** `StrategyConfig`, `PairFit`
**Produces:**
- `target_positions(z: np.ndarray, cfg) -> np.ndarray`: +1 largo spread, −1 corto, 0 fuera
- `Trade` (dataclass congelada): `entry: int, exit: int, side: int, pnl: float`; días relativos a la ventana
- `PairResult` (dataclass): `pnl: np.ndarray, trades: list[Trade]`; beneficio por unidad de capital del hueco
- `simulate_pair(py: np.ndarray, px: np.ndarray, beta: float, target: np.ndarray, cfg) -> PairResult`
- `trade_pair(py: np.ndarray, px: np.ndarray, fit: PairFit, cfg) -> PairResult`

- [ ] **Step 1: Tests que fallan**

```python
@pytest.mark.parametrize("z,expected", [
    ([0, 2.1, 1, .4, -2.5, -4.2, -2.5], [0, -1, -1, 0, 1, 0, 0]),
    ([0, 4.5, 2.5], [0, 0, 0]),
    ([0, -2.1, 2.5, 2.5], [0, 1, 0, -1]),
])
def test_rules(z, expected):
    assert target_positions(np.array(z), StrategyConfig()).tolist() == expected

X = np.full(5, 100.0)
TARGET = np.array([1, 1, 1, 0, 0])

def run(py, bps=0.0, borrow=0.0):
    return simulate_pair(np.array(py, float), X, 1.0, TARGET, StrategyConfig(cost_bps=bps, borrow_annual=borrow))

def test_hand_calculated_trade():
    result = run([100, 100, 100, 110, 110], bps=10)
    assert result.pnl.sum() == pytest.approx(0.04795)
    assert [(t.entry, t.exit, t.side) for t in result.trades] == [(1, 4, 1)]
    assert result.trades[0].pnl == pytest.approx(0.04795)

def test_signal_day_jump_is_not_captured():
    assert run([100, 110, 110, 110, 110]).pnl.sum() == 0

def test_borrow_charged_for_three_days():
    assert run([100] * 5, borrow=0.0252).pnl.sum() == pytest.approx(-0.00015)

def test_open_position_closed_on_last_day():
    result = simulate_pair(X, X, 1.0, np.ones(5, int), StrategyConfig())
    assert result.trades[0].exit == 4
```

- [ ] **Step 2:** `uv run pytest tests/test_signals.py tests/test_engine.py` → FAIL.
- [ ] **Step 3:** Implementar. Posición tras el cierre: `held[0]=0`, `held[t]=target[t-1]`, `held[-1]=0`. Cada día: primero beneficio y préstamo de la posición anterior; después, operaciones y costes. Al salir, el coste usa el valor de mercado de las dos patas. Si la desviación de formación es 0, `trade_pair` no opera.
- [ ] **Step 4:** Repetir → PASS.
- [ ] **Step 5: Control sintético.** Con `make_pair(630, beta, phi, seed)`, semillas 0-199, primeros 504 días para ajustar con `fit_spread` y el resto para `trade_pair`, omitiendo betas ≤ 0 y con préstamo de 0,005:
  - `beta=1, phi=0.95`, coste 5: beneficio medio > 0,015.
  - `beta=0, phi=1`, coste 0: valor absoluto del estadístico t de la media < 2.
- [ ] **Step 6:** `uv run pytest` → PASS. Commit `feat: add signals and audited pair engine`.

### Task 5: Cartera y métricas

**Files:** Create `src/pairs_backtester/{portfolio,metrics}.py`, `tests/{test_portfolio,test_metrics}.py`

**Interfaces — Consumes:** todo lo anterior
**Produces:**
- `BacktestResult` (dataclass): `returns: pd.Series, trades: pd.DataFrame, selections: list[Selection]`; columnas de `trades`: `window, y, x, side, entry_date, exit_date, pnl`
- `combine_slots(pnls: list[np.ndarray], n_days: int, max_pairs: int) -> np.ndarray`: rentabilidades diarias de una ventana
- `select_all(prices, sectors, windows, cfg) -> list[Selection]`
- `run_backtest(prices, windows, selections, cfg) -> BacktestResult`
- `sharpe(returns: np.ndarray) -> float | None`
- `summarize(result: BacktestResult, benchmark: pd.Series) -> dict`: `annual_return, annual_vol, sharpe, max_drawdown, trades, win_rate, mean_holding_days, market_beta`

- [ ] **Step 1: Tests que fallan**

```python
def test_empty_slots_stay_in_cash():
    out = combine_slots([np.array([0, .10, 0])], 3, 10)
    assert out == pytest.approx([0, .01, 0])
    assert combine_slots([], 3, 10).tolist() == [0, 0, 0]

def test_daily_returns_compound_to_window_profit():
    out = combine_slots([np.array([0, .10, .10])], 3, 1)
    assert np.prod(1 + out) == pytest.approx(1.20)

def test_metrics():
    assert sharpe(np.zeros(100)) is None
    r = np.array([.01, -.01, .02, 0.0])
    assert sharpe(r) == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(252))

def test_max_drawdown_includes_starting_capital():
    assert max_drawdown(np.array([-.10, .05])) == pytest.approx(-.10)
```

- [ ] **Step 2: Prueba de futuro.** Fixture: 4 pares de `make_pair(882, 1, .9, seed)` en un sector, índice laborable, 3 ventanas. Calcular el resultado base; multiplicar todos los precios posteriores al día 700 por ruido lognormal (sigma 0,2, semilla 7); repetir la selección y el backtest. `returns.iloc[:700-504+1]` debe ser idéntico y las selecciones de las dos primeras ventanas también. Comprobar además que el resultado posterior sí cambia, para que el test no pase por inactividad.
- [ ] **Step 3:** `uv run pytest tests/test_portfolio.py tests/test_metrics.py` → FAIL.
- [ ] **Step 4:** Implementar, añadiendo `max_drawdown(returns: np.ndarray) -> float`. El capital de cada ventana parte del final de la anterior. Rentabilidad anual compuesta con base 252. Métricas de operaciones `None` si no hay ninguna.
- [ ] **Step 5:** `uv run pytest` → PASS. Commit `feat: add walk-forward portfolio and metrics`.

### Task 6: Validación, comandos y desarrollo

**Files:** Create `src/pairs_backtester/validation.py`, `tests/{test_validation,test_cli}.py`; Modify `src/pairs_backtester/cli.py`

**Interfaces — Produces:**
- `bootstrap_sharpe(returns: np.ndarray, n: int, mean_block: int, seed: int) -> tuple[float, float] | None`
- `placebo_sharpes(prices, sectors, windows, selections, cfg, n: int, seed: int) -> np.ndarray`
- `placebo_p_value(real: float, placebo: np.ndarray) -> float`
- `verdict(ci: tuple[float, float] | None, placebo_p: float | None) -> str`: `"a favor" | "en contra" | "no concluyente"`
- `claim_holdout(path: Path, cfg_hash: str, data_hash: str) -> None`; lanza `HoldoutLocked(RuntimeError)`
- CLI: `pairs fetch|dev|holdout|report`; `dev` y `holdout` escriben `results/dev.json` y `results/holdout.json`

- [ ] **Step 1: Tests que fallan**

```python
def test_placebo_p_never_zero():
    assert placebo_p_value(5.0, np.zeros(999)) == pytest.approx(.001)

@pytest.mark.parametrize("ci,p,expected", [
    ((.1, 1), .01, "a favor"), ((.1, 1), .20, "no concluyente"),
    ((-1, -.1), .9, "en contra"), ((-1, 1), .01, "no concluyente"), (None, None, "no concluyente")])
def test_verdict(ci, p, expected):
    assert verdict(ci, p) == expected

def test_holdout_lock(tmp_path):
    path = tmp_path / "lock.json"
    claim_holdout(path, "a", "d")
    claim_holdout(path, "a", "d")
    with pytest.raises(HoldoutLocked):
        claim_holdout(path, "b", "d")
    with pytest.raises(HoldoutLocked):
        claim_holdout(path, "a", "other")

def test_bootstrap_reproducible_and_ordered():
    r = np.random.default_rng(0).normal(.0005, .01, 1000)
    low, high = bootstrap_sharpe(r, 2000, 21, 1)
    assert low < sharpe(r) < high
    assert (low, high) == bootstrap_sharpe(r, 2000, 21, 1)
    assert bootstrap_sharpe(np.zeros(100), 100, 21, 1) is None
```

- [ ] **Step 2:** Test del placebo con el fixture de la Tarea 5: longitud `n`, misma semilla → mismo resultado, semilla distinta → resultado distinto. Test de CLI: `pairs holdout` sin `--confirm` sale con código distinto de 0 y no crea el cerrojo.
- [ ] **Step 3:** `uv run pytest tests/test_validation.py tests/test_cli.py` → FAIL.
- [ ] **Step 4:** Implementar.
  - Bootstrap circular con longitudes geométricas de media 21; percentiles 2,5 y 97,5.
  - Placebo: simular una sola vez cada par posible de cada ventana (270 como máximo) con `fit_spread` y sentido alfabético, conservando solo betas entre 1/3 y 3, y después sortear. Mismo número de pares que la selección real y máximo de 2 por acción. No aplicar filtros de p-valor ni vida media. Si un sorteo no completa el número, repetirlo hasta 100 veces y luego fallar con un mensaje claro.
  - `dev`: resultado principal, 4 escenarios de coste, 1.000 placebos, bootstrap y 9 combinaciones de sensibilidad. La selección se reutiliza cuando no cambia la formación.
  - `holdout --confirm`: lo mismo sin sensibilidad y con veredicto. Reclama el cerrojo antes de calcular.
  - JSON con configuración, huellas, versiones, semilla, serie diaria, métricas y pares.
- [ ] **Step 5:** `uv run pytest` → PASS. Ejecutar `uv run pairs dev` dos veces: los JSON deben ser idénticos.
- [ ] **Step 6:** Recalcular a mano, con pandas y fuera del paquete, el beneficio de 3 operaciones reales de `dev.json`. Deben coincidir con error < 1e-9. Anotar la comprobación en `docs/decisiones.md`.
- [ ] **Step 7:** Pedir al agente `quant-reviewer` que compare el código con el diseño. Corregir solo lo que afecte al resultado, con un test por fallo, y repetir `pairs dev`.
- [ ] **Step 8:** Commit `feat: add validation and development run`.

**Punto de control B.** Enseñar a Sergio desarrollo, costes, placebo y sensibilidad. Preguntas que debe poder responder: *¿por qué la señal se ejecuta un día después?* y *¿qué demuestra el placebo que no demuestra un Sharpe positivo?* Corregir fallos, no parámetros.

### Task 7: Abrir la reserva

**Files:** Create `results/holdout.json`, `results/holdout_lock.json`

- [ ] **Step 1:** Si el código cambió después de la revisión de la Tarea 6, pedir otra a `quant-reviewer` sobre esos cambios. Corregir lo que afecte al resultado con un test por fallo.
- [ ] **Step 2:** `uv run pytest && uv run ruff check .` → todo correcto. Commit y etiqueta `pre-holdout`.
- [ ] **Step 3:** Parar y pedir a Sergio que escriba `/abrir-reserva`. Ese comando ejecuta la reserva y guarda el commit.
- [ ] **Step 4:** Comprobar que el commit `results: record holdout run` contiene los dos archivos.
- [ ] **Step 5:** Si después aparece un fallo real del código: test que lo reproduzca, corrección, y publicar el resultado anterior y el nuevo con la explicación. Sergio archiva a mano el cerrojo y el resultado antiguos en `results/archive/`; no se borran.

**Punto de control C.** Leer juntos el veredicto. Pregunta: *¿qué diferencia hay entre «no concluyente» y «no funciona»?*

### Task 8: Informe y publicación

**Files:** Create `src/pairs_backtester/report.py`, `src/pairs_backtester/templates/report.html.j2`, `tests/test_report.py`, `README.md`, `LICENSE`, `.github/workflows/ci.yml`, `reports/index.html`

**Interfaces — Produces:** `build_report(dev: dict, holdout: dict, out: Path) -> None`

- [ ] **Step 1: Test que falla.** Con dos diccionarios mínimos: el HTML contiene el veredicto, «supervivientes», «No es una recomendación de inversión» y el Sharpe de reserva con coma y dos decimales; no contiene ninguna etiqueta `<script src=`. Un Sharpe `None` aparece como «sin operaciones».
- [ ] **Step 2:** `uv run pytest tests/test_report.py` → FAIL.
- [ ] **Step 3:** Cargar la skill `dataviz` si está disponible e implementar el informe con Plotly incrustado. Orden: veredicto en una frase, cifras de reserva, curva con frontera entre desarrollo y reserva, caídas, costes, placebo, sensibilidad, pares y limitaciones.
- [ ] **Step 4:** `uv run pytest` → PASS. Ejecutar `uv run pairs report` y mirar la página a 1280 y 390 píxeles de ancho.
- [ ] **Step 5:** README: pregunta, respuesta, gráfico, método en cinco pasos, cómo reproducirlo, limitaciones (supervivencia, préstamo supuesto, ejecución al cierre, efectivo al 0 %), uso de Claude Code y resumen en inglés. Licencia MIT.
- [ ] **Step 6:** CI con `uv sync --locked`, `ruff check` y `pytest`.
- [ ] **Step 7:** Usar superpowers:verification-before-completion: clonar en una carpeta limpia y ejecutar los tests. Comprobar que cada cifra del README está en `results/` y que `data/` no está en git.
- [ ] **Step 8:** Commit `docs: add report and README`.

**Punto de control D.** Sergio lee el README y decide si se publica. No crear el repositorio público ni subir nada sin su sí.
