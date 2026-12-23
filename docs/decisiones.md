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
- **Rama:** `main` contiene los archivos entregados; el código se desarrolló en `build-backtester` y se pasó a `main` al publicar.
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

## Tarea 6
- **Datos visibles en `dev`:** los precios se cortan el 2019-12-31 antes de calcular nada. Un test cambia los precios de la reserva y comprueba que `dev.json` solo cambia en la huella de los datos.
- **Semilla:** `pairs dev` admite `--seed`; `pairs holdout` no, para que no se pueda repetir la reserva hasta que salga una semilla favorable.
- **Cartera que nunca opera, en placebo y bootstrap:** cuenta como efectivo, con Sharpe 0.
- **Empates en el placebo:** un sorteo con el mismo Sharpe que la estrategia cuenta en contra de la estrategia.
- **`pairs report`** se deja para la Tarea 8, que es la que crea el informe.
- **Tests añadidos al plan:** empates y casos límite del veredicto, anchura del intervalo frente a la teoría, longitud de los bloques, máximo por acción, sorteo imposible, límites de beta, placebo igual al motor cuando solo hay un par posible, contenido de `dev.json` y cerrojo previo al cálculo.
- **Reproducible:** dos ejecuciones de `pairs dev` dan archivos idénticos byte a byte.
- **Tres operaciones de `dev.json` recalculadas con pandas, sin usar el paquete** (regresión, z, fechas, beneficio, costes y préstamo). Diferencia máxima: 3e-17.

| Par | Sentido | Entrada | Salida | Motivo de salida | Beneficio neto por unidad de hueco |
|---|---|---|---|---|---|
| AEP/SO | largo | 2012-04-13 | 2012-06-21 | z cruza −0,5 | +0,016786 |
| AMGN/BMY | corto | 2014-08-06 | 2014-10-29 | stop | −0,107021 |
| PM/CL | largo | 2012-10-19 | 2013-01-03 | fin de ventana | −0,004441 |

- **Revisión de `quant-reviewer`:** ningún fallo en las cifras de desarrollo y uno en el cerrojo. La semilla, las muestras y el bloque del bootstrap, el número de placebos y los escenarios de coste no entraban en la huella: se podía repetir la reserva cambiándolos y alterar el veredicto. Ahora están en `config.py` y en la huella, con tests que fallaban antes del cambio. Al repetir `pairs dev` solo cambió `config_hash`.

## Tarea 7, antes de abrir la reserva
- **Punto de control B aprobado por Sergio (2026-12-23),** con los parámetros congelados como están en el diseño.
- **Segunda revisión de `quant-reviewer`:** el hueco del cerrojo quedó cerrado y no hay fallos en el recorrido de `pairs holdout`. Encontró otro resquicio menor: el orden de los sectores cambia el sorteo del placebo y no entraba en la huella. Ya entra, con un test que fallaba antes. Al repetir `pairs dev` solo cambió `config_hash`.
- **Datos:** la huella de `data/prices.parquet` coincide con la de `results/dev.json` y `results/data_quality.json`.

## Reserva abierta (2026-12-23)
- Sergio la abrió con `/abrir-reserva`, sobre el commit de la etiqueta `pre-holdout`. Se ejecutó una sola vez.
- **Veredicto: no concluyente.** Las cifras están en `results/holdout.json`. No se ha cambiado ningún parámetro ni código de cálculo desde entonces.

## Tarea 8
- **Curvas y caídas:** cada periodo empieza en 100, para que coincidan con sus métricas. No se encadenan los dos.
- **`pairs report`** se niega si `dev.json` y `holdout.json` no comparten configuración y datos.
- **Gráfico del README:** `pairs report` escribe también `reports/equity.svg`, porque GitHub no muestra HTML.
- **Solo tema claro** en el informe: es lo más simple.
- **`reports/index.html` pesa unos 5 MB** porque lleva Plotly dentro, para que se abra sin internet.
- **Comprobado:** página vista a 1280 y 390 píxeles, cifras del README contrastadas con `results/` y tests en una copia limpia del repositorio.

## Publicación (2026-12-23)
- Sergio aprobó el punto de control D y pidió publicar. El repositorio público es https://github.com/sergiocanteroo/pairs-backtester.
- **Comprobado:** los 116 tests y `ruff` pasan también en GitHub, el README se ve bien sin iniciar sesión y los precios de Yahoo no están publicados.

## Estado final (2026-12-23)
- **Hecho:** Tareas 1 a 8 y los cuatro puntos de control, en la rama `main`.
- **Pendiente:** nada. El paso 5 de la Tarea 7 sigue sin marcar porque solo se usa si aparece un fallo real del código.

## Historia visual (2026-12-23)
- **Qué es:** `reports/historia.html` y tres imágenes SVG para el README, porque GitHub no muestra HTML. Las genera `pairs report` (`story.py`) a partir de `results/`.
- **Alcance:** no cambia ningún cálculo, parámetro ni resultado.
- **Única imagen inventada:** el ejemplo de una pareja, rotulado como tal, porque los precios de Yahoo no se publican.
- **Texto ligado al veredicto:** está escrito para «no concluyente». Con otro veredicto, `pairs report` no genera la historia.
- **Cifra nueva:** de las 113 parejas elegidas en las 13 primeras ventanas de la reserva, 24 volvieron a salir en la siguiente. Se calcula con `windows` de `results/holdout.json`.
- **`equity.svg`** cambia de colores para ir a juego; los datos son los mismos.
- **GitHub Pages:** activado a petición de Sergio, desde la rama `main`, en https://sergiocanteroo.github.io/pairs-backtester/. `index.html` de la raíz solo redirige a la historia, y `.nojekyll` hace que los archivos se publiquen tal cual.
