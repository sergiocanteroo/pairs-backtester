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
- **Detector probado con series fabricadas:** detecta 100 de 100 pares que cointegran y da 6 falsos positivos en 100 pares sin relación. El plan exige al menos 90 y como mucho 12.

## Tarea 3
- **Fechas del periodo:** si el inicio cae en día sin bolsa, se empieza el siguiente día con precios. El final está incluido.
- **Falta de historia:** si no hay 504 días antes del periodo, el programa se detiene con un error; no acorta la formación.
- **Límites de los filtros:** p debe ser estrictamente menor que 0,05; en beta y vida media, los extremos (1/3 y 3; 5 y 63 días) son válidos.
- **Máximo de 2 pares por acción:** cuenta igual si la acción es `y` o `x`. Si un par no cabe, se salta y se prueba el siguiente de la lista.
- **Empates en p-valor:** por nombre de `y` y después de `x`.
- **Historia incompleta:** una acción a la que le falte un precio en la formación no se prueba en esa ventana. Como `load_prices` rellena hacia delante, una acción que dejara de cotizar parecería completa. Hoy no hay ninguna (`stale_from` está vacío); revisarlo si se vuelven a descargar los datos.
- **Recuentos:** `tested`, `below_p` y `fdr_survivors` se calculan sobre todos los pares probados, antes de filtrar por beta, vida media o máximo de pares.
- **Tests añadidos al plan:** límites de fechas, mínimo exacto de 21 días, beta baja, vida media corta, máximo de 10 pares, empates, recuentos, un par fabricado que debe encontrar y ventana sin acciones válidas.
- **Comprobación con datos reales, solo desarrollo (2026-12-23).** Cifras provisionales, no salen de `results/` y no deben citarse en el informe. Hay 16 ventanas, la última de 122 días, con 270 pares probados en cada una. Pasan p < 0,05 entre 8 y 27 pares por ventana, 15,9 de media; por azar cabría esperar hasta unos 13,5. Solo 12 superan Benjamini-Hochberg en total, y en 11 ventanas ninguno. Se eligen entre 7 y 10 pares por ventana. No se ha cambiado ningún parámetro por esto. La reserva no se ha mirado.
- **Lectura de esa comprobación:** hay pocos más pares con p < 0,05 de los que daría el azar, así que muchos de los elegidos podrían ser casualidad. No dice si la estrategia gana o pierde: faltan operaciones, costes y placebo. No es motivo para tocar parámetros.

## Tarea 4
- **Límites de z:** los valores exactos cuentan: 2 abre, 0,5 cierra y 4 activa el stop.
- **Stop sin posición abierta:** si |z| llega a 4 estando fuera, el par tampoco vuelve a operar en esa ventana. Lo exige un test del plan.
- **Tras un cierre normal** se puede volver a entrar, como pronto con la señal del día siguiente.
- **Señales al final de la ventana:** no se abre nada en el último día, porque ese día se cierra todo.
- **Préstamo:** se cobra cada día desde el siguiente a la entrada hasta el de salida, incluido.
- **Tests añadidos al plan:** límites exactos, stop sin posición, corto con patas desiguales calculado a mano, señal demasiado tardía, beneficio separado por operación, parámetros congelados y desviación 0.
- **Control sintético:** con 200 pares fabricados para cointegrar y coste 5, el beneficio medio es 0,0245 por unidad de capital (el plan exige más de 0,015). Con series sin relación y coste 0, t = -0,20 en los 94 casos con beta positiva (el plan exige menos de 2 en valor absoluto).

## Tarea 5
- **`benchmark` en `summarize`** son los precios de `SPY`, no sus rentabilidades. Deben incluir el día anterior al primero operado.
- **Días medios en posición:** sesiones de bolsa entre la entrada y la salida, no días naturales.
- **Operación ganadora:** beneficio neto mayor que 0; un empate no cuenta como ganada.
- **`pnl` en la tabla de operaciones** es por unidad de capital del hueco. Su efecto en la cartera es una décima parte.
- **Caída máxima** en negativo (-0,10 es una caída del 10 %).
- **Más pares que huecos** es un error; no se recorta en silencio.
- **Tests añadidos al plan:** capital encadenado entre ventanas, tabla de operaciones frente al motor, ventana sin pares, cartera que nunca opera, resumen completo calculado con cifras conocidas y exceso de pares.
- **Prueba de futuro comprobada:** se modificó a propósito la selección para que viera también los días operados y la prueba falló, como debe. El cambio se deshizo.

## Repaso antes de la Tarea 6 (2026-12-23)
- **Contabilidad recalculada con otro método** (caja más valor de mercado de las posiciones): 6.782 operaciones aleatorias y todos los pares elegidos en desarrollo con precios reales. Diferencia máxima: 2e-15. No se miraron rentabilidades ni la reserva.
- **Errores introducidos a propósito:** los tests detectaron 12 de 13. El que se escapaba (quitar la protección de desviación 0) no cambiaba el resultado, solo provocaba una división por cero. Se reforzó ese test y ya lo detecta.
- **Código del programa:** sin cambios; no se encontró ningún fallo.
- **Datos:** la huella de `data/prices.parquet` coincide con la de `results/data_quality.json`.

## Estado al cerrar la sesión (2026-12-23)
- **Hecho:** Tareas 1 a 5, en la rama `build-backtester`. Punto de control A aprobado por Sergio. Pasan los 68 tests y `ruff` no da avisos.
- **Siguiente:** Tarea 6 (validación, comandos y desarrollo), sin empezar. Al terminarla se para en el punto de control B.
- **Dudas abiertas para Sergio:** ninguna.
