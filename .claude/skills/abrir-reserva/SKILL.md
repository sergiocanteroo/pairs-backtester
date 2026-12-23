---
name: abrir-reserva
description: Abre una sola vez el periodo de reserva 2020-2026 y registra el resultado.
disable-model-invocation: true
---
Sergio autoriza abrir la reserva al escribir este comando.

1. Comprueba que git está limpio, que existe la etiqueta `pre-holdout` y que apunta al commit actual. Si no, para y explica qué falta.
2. Ejecuta `uv run pytest -q` y `uv run ruff check .`. Si algo falla, para.
3. Comprueba que no existe `results/holdout.json`. Si existe, para: la reserva ya se abrió.
4. Ejecuta `uv run pairs holdout --confirm` una vez.
5. Haz commit de `results/holdout.json` y `results/holdout_lock.json` con el mensaje `results: record holdout run`, sea cual sea el resultado.
6. Presenta el veredicto, el Sharpe con su intervalo y el p-valor del placebo. No propongas cambios de parámetros.
