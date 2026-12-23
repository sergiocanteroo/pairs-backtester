# Diseño: backtester de pares cointegrados

Fecha: 2026-12-23 · Estado: pendiente de la aprobación de Sergio

## Para qué
Responder a una pregunta: **¿elegir pares por cointegración aporta algo, después de costes y en años no usados para diseñar la estrategia?** Es un proyecto de portfolio que demuestra estadística, series temporales y cómo probar ideas sin engañarse. Un «no» bien demostrado es un éxito.

## Objetivos
- Pipeline reproducible con cuatro comandos: descargar, desarrollar, abrir la reserva e informar.
- Costes de operar y de préstamo de acciones en todos los resultados principales.
- Informe HTML que se abre sin servidor, y README que se entiende en dos minutos.
- Cerrado el 28 de diciembre de 2026. Todo gratis y sin depender de Claude después.

## Fuera de alcance
Operar en real, datos intradía, optimizar parámetros, aprendizaje automático, filtro de Kalman, Streamlit, bases de datos.

## Sería un fracaso si
- Usa información del futuro, aunque el resultado parezca bueno.
- Se ajustan parámetros mirando la reserva.
- El README presenta la estrategia como recomendación de inversión.

## Enfoques considerados
| Enfoque | A favor | En contra |
|---|---|---|
| Librería de backtesting (vectorbt, backtrader) | Rápido | Oculta la contabilidad, que es lo que hay que demostrar |
| **Motor propio pequeño (elegido)** | Cada euro se puede seguir y probar | Hay que escribir más tests |
| Notebook único | Lo más rápido | Difícil de probar y poco profesional |

Elección propuesta por Claude; la confirma Sergio al aprobar este documento.

## Datos
- Yahoo Finance con `yfinance`, precios diarios ajustados por dividendos y splits. Descarga del 2008-06-01 al 2026-11-30, ambos incluidos, para tener historia suficiente en la formación de 756 días.
- 60 acciones grandes de EE. UU., 10 por sector. Solo se emparejan dentro del sector: 270 pares posibles.
- `SPY` como referencia de mercado, sin participar en los pares.
- **Limitación grave:** la lista se elige hoy, así que solo incluye supervivientes. Esto puede inflar los resultados y no se puede corregir con datos gratuitos. Se declara en el informe y el README.

| Sector | Tickers |
|---|---|
| energy | XOM CVX COP EOG SLB HAL OXY VLO DVN APA |
| banks | JPM BAC WFC C GS MS USB PNC TFC BNY |
| staples | KO PEP PG CL KMB GIS MO PM WMT COST |
| utilities | NEE DUK SO AEP D EXC XEL ED PEG WEC |
| health | JNJ PFE MRK LLY BMY AMGN GILD ABT MDT UNH |
| industrials | CAT DE EMR ITW PH ETN UPS FDX UNP CSX |

`BNY` es Bank of New York Mellon, que cotizaba como `BK` hasta el 2026-05-21. Cambio de nombre aprobado por Sergio el 2026-12-23.

## Dos periodos separados
| Periodo | Operativa | Uso |
|---|---|---|
| Desarrollo | 2012-01-03 a 2019-12-31 | Construir, depurar y ver la sensibilidad |
| Reserva | 2020-01-02 a 2026-11-30 | Se abre una vez, al final |

Dentro de cada uno, ventanas sucesivas: 504 días de formación para elegir pares y 126 días siguientes para operar. Después se avanza 126 días. La última ventana puede ser más corta, con un mínimo de 21 días. La formación de la primera ventana de reserva usa 2018-2019: es correcto, porque es pasado.

## Selección en cada ventana
Solo con los 504 días de formación y precios en logaritmo:
1. Test de Engle-Granger en los dos sentidos. El p-valor del par es `min(1, 2 × el menor)`. Se queda el sentido con menor p-valor; el empate lo gana el orden original.
2. Regresión `log(y) = alpha + beta·log(x) + spread`.
3. Filtros: p < 0,05; beta entre 1/3 y 3; vida media del spread entre 5 y 63 días.
4. Se ordena por p-valor (empates: por nombre) y se toman hasta 10 pares, con cada acción en 2 como máximo.
5. Se anota cuántos pares superarían la corrección de Benjamini-Hochberg al 10 % sobre todos los pares probados. Es diagnóstico, no filtro: muestra cuánto puede deberse al azar.

## Reglas de operativa
`z = (spread − media de formación) / desviación de formación`. Alpha, beta, media y desviación quedan congeladas.

| Situación | Acción |
|---|---|
| z ≥ 2 | Corto en y, largo en x |
| z ≤ −2 | Largo en y, corto en x |
| z vuelve a 0,5 (corto) o −0,5 (largo), o lo cruza | Cerrar |
| \|z\| ≥ 4 | Cerrar y no volver a operar ese par en la ventana |
| Último día de la ventana | Cerrar |

- La señal se calcula al cierre de t y se ejecuta al **cierre de t+1**.
- Una posición no se invierte directamente: primero se cierra.
- Exposición bruta de 1 por par al entrar: `1/(1+beta)` en y, `beta/(1+beta)` en x. Las unidades no cambian hasta cerrar.
- 10 huecos con el mismo capital, fijado al inicio de la ventana. Los huecos vacíos quedan en efectivo al 0 %.

## Costes
- 5 puntos básicos sobre cada importe comprado o vendido, al entrar y al salir. Incluye comisión, horquilla y deslizamiento.
- Préstamo de acciones: 0,5 % anual sobre el importe corto de entrada, base 252 días.
- Escenarios de operar a 0, 5, 10 y 20 puntos básicos, con el préstamo constante.

Son supuestos, no tarifas de un bróker concreto.

## Cómo evitamos engañarnos
1. **Prueba de futuro:** cambiar precios posteriores a D no puede alterar nada hasta D.
2. **Controles sintéticos:** el motor debe ganar con pares fabricados para cointegrar y no con series independientes.
3. **Placebo:** 1.000 carteras con pares al azar del mismo sector, igual número de pares y mismas reglas de operativa. Mide si la cointegración aporta algo.
4. **Incertidumbre:** intervalo del 95 % del Sharpe con bootstrap estacionario (2.000 muestras, bloque medio de 21 días).
5. **Sensibilidad, solo en desarrollo:** entrada 1,5/2/2,5 × formación 252/504/756. Se publican las 9 combinaciones y no se elige la mejor.
6. **Cerrojo:** la reserva guarda la huella de la configuración y de los datos. Si cambian, se niega a ejecutarse otra vez.

## Veredicto, fijado antes de ver resultados
Se aplica al Sharpe neto de la reserva con costes de 5 puntos básicos:
- **A favor:** el intervalo del 95 % queda por encima de 0 y p del placebo < 0,05.
- **En contra:** el intervalo queda por debajo de 0.
- **No concluyente:** cualquier otro caso.

## Entregables
- `results/*.json`, con todas las cifras.
- `reports/index.html`: veredicto, curva neta de desarrollo y reserva, caídas, costes, placebo, sensibilidad, pares elegidos y limitaciones.
- README, tests y comprobación automática en GitHub.

## Queda a criterio de quien lo construya
Estructura interna de las funciones privadas y estilo visual del informe, con la skill `dataviz` si está disponible.
