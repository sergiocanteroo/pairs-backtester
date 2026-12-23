---
paths:
  - "src/pairs_backtester/selection.py"
  - "src/pairs_backtester/signals.py"
  - "src/pairs_backtester/engine.py"
  - "src/pairs_backtester/portfolio.py"
  - "src/pairs_backtester/validation.py"
---
# Sin información del futuro

- Una decisión del día t usa datos hasta el cierre de t y se ejecuta al cierre de t+1.
- Alpha, beta, media y desviación salen solo de la formación y no se recalculan al operar.
- Los huecos se rellenan hacia delante, nunca hacia atrás.
- Si cambias uno de estos archivos, ejecuta también `uv run pytest tests/test_portfolio.py -q`: contiene la prueba de futuro.
