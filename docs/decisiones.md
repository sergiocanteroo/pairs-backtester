# Decisiones

Dudas menores resueltas con lo más simple, y asuntos que decide Sergio.

## Aprobado por Sergio
- **BK pasa a BNY (2026-12-23).** Bank of New York Mellon cotiza como `BNY` desde el 2026-05-21 y Yahoo ya no sirve `BK`. Es la misma empresa, con historia desde el 2008-06-02. Se cambia en el diseño y en `config.py`.

## Tarea 1
- **Se guardan los precios sin rellenar.** `fetch_prices` valida y guarda los datos tal como llegan; `load_prices` valida y rellena hacia delante al leer. Así los huecos siguen siendo visibles.
- **Reintentos:** una descarga inicial y hasta 3 reintentos, solo de lo que falte, con esperas de 2, 4 y 8 segundos.
- **`missing_days`** cuenta huecos entre el primer y el último precio de cada acción. Lo que falta al final va en `stale_from`, y lo que falta al principio se ve en `first_date`.
- **Fechas repetidas o precios nulos, negativos o infinitos** detienen la descarga; no se corrigen solos.
- **La huella de la configuración** incluye también `SPY` y las fechas de descarga.
- **Tests añadidos al plan:** reintentos, descarga vacía o parcial, orden de fechas y comando `pairs fetch`. Usan un Yahoo simulado, sin internet.
- **Rama:** `main` contiene los archivos entregados; el código va en `build-backtester`.
- **No repetir `pairs fetch` sin motivo.** Dos descargas del mismo día difieren hasta 1,3e-6 en términos relativos, así que cambia la huella de los datos. `data/prices.parquet` no está en git: conviene guardar una copia, porque el cerrojo de la reserva depende de ese archivo exacto.

## Tarea 2
- **Tests añadidos al plan:** sentido elegido, p-valor duplicado y limitado a 1, empates, media y desviación del spread, vida media infinita si el spread oscila, y Benjamini-Hochberg escalonado o sin pares.
