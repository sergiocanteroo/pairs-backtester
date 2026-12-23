# pairs-backtester

Mide si elegir pares de acciones por cointegración aporta algo tras costes y fuera de muestra. Un «no» bien demostrado es un éxito.

El diseño manda sobre el plan, y el plan sobre tu criterio:
- `docs/superpowers/specs/2026-12-23-pairs-backtester-design.md`
- `docs/superpowers/plans/2026-12-23-pairs-backtester.md`: marca cada casilla al terminarla; es la memoria entre sesiones.

## Comandos
- Instalar: `uv sync`
- Todos los tests: `uv run pytest -q`
- Un archivo: `uv run pytest tests/test_engine.py -q`
- Lint: `uv run ruff check .`
- Proyecto: `uv run pairs fetch`, `uv run pairs dev`, `uv run pairs report`

## Forma de trabajar
- Sergio dirige y no escribe código. Trabaja sin preguntar entre puntos de control y para en cada uno (A, B, C, D).
- Entre puntos de control, pregunta solo si hay que cambiar una regla del diseño o gastar dinero. Las dudas menores se resuelven con lo más simple y se anotan en `docs/decisiones.md`.
- Al terminar una tarea, enseña el comando ejecutado y su salida, no solo «los tests pasan».
- Explica en español. Código y commits en inglés. README e informe en español, con resumen en inglés en el README.

## Decisiones que el código no explica
- Los parámetros no se cambian por ver un mal resultado. Un fallo del código se corrige con un test que lo reproduzca.
- La reserva (2020-2026) la abre solo Sergio, con `/abrir-reserva`.
- Toda cifra del README y del informe sale de `results/`.
- Los precios de Yahoo no se suben a GitHub.

## Trampas
- `end` es exclusivo en yfinance.
- `auto_adjust=True` ya incluye dividendos: no los sumes otra vez.
- `results/` está bloqueado para edición manual. Se genera con los comandos del proyecto.
