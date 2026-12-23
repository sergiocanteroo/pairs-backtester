# ¿Aporta algo elegir pares de acciones por cointegración?

**[Ver la historia interactiva](https://sergiocanteroo.github.io/pairs-backtester/)** | *[English summary below](#english-summary)*

![Mil carteras elegidas al azar, ordenadas de peor a mejor, y la nuestra en color. Queda hacia la mitad: 462 quedaron peor y 538 quedaron igual o mejor.](reports/mil-carteras.svg)

El trading de pares compra una acción y vende en corto otra parecida cuando sus precios se separan, esperando que vuelvan a juntarse. La **cointegración** es la prueba estadística clásica para decidir qué parejas usar. Este proyecto mide si elegir así aporta algo **después de costes y en años que no se usaron para diseñar la estrategia**.

![Ejemplo inventado: dos acciones se mueven juntas, se separan y vuelven a juntarse. Al separarse se compra la barata y se vende la cara; al juntarse se cierra.](reports/una-pareja.svg)

## Respuesta: no concluyente

En la reserva (2020-2026), la estrategia perdió un 0,30 % al año después de costes, y elegir los pares por cointegración no se distinguió de elegirlos al azar.

![Valor de 100 invertidos al inicio de cada periodo, después de costes. En desarrollo sube hasta 106 y vuelve a 100; en la reserva baja hasta cerca de 98.](reports/equity.svg)

| | Reserva 2020-2026 | Desarrollo 2012-2019 |
|---|---|---|
| Sharpe neto | **−0,12** | 0,03 |
| Intervalo del 95 % del Sharpe | **−0,74 a 0,52** | −0,65 a 0,68 |
| p del placebo | **0,54** | 0,38 |
| Rentabilidad anual neta | **−0,30 %** | 0,03 % |
| Caída máxima | **−5,0 %** | −6,1 % |
| Operaciones | **135** | 168 |

- **El intervalo incluye el 0.** Los datos son compatibles con una pequeña ganancia y con una pequeña pérdida. «No concluyente» no significa «demostrado que no funciona».
- **El placebo no nota la diferencia.** De 1.000 carteras con pares al azar, mismas reglas y mismos costes, 538 igualaron o superaron a la nuestra.
- **Los costes no son la única causa.** Incluso sin coste de operar, el Sharpe de la reserva fue −0,03.

Hay dos páginas para ver el resultado:

- [La historia en imágenes](https://sergiocanteroo.github.io/pairs-backtester/reports/historia.html), interactiva y sin tecnicismos.
- [El informe completo](https://sergiocanteroo.github.io/pairs-backtester/reports/index.html), con todas las cifras.

También funcionan sin internet si descargas los archivos de [`reports/`](reports/).

## Método en cinco pasos

![Las 270 parejas posibles entre 60 acciones de seis sectores, dibujadas como una constelación. En naranja, las 9 elegidas en el primer semestre de 2020.](reports/constelacion.svg)

Las parejas elegidas cambian casi por completo cada semestre: de 113, solo 24 volvieron a salir en el siguiente.

1. **Datos.** 60 acciones grandes de EE. UU. en seis sectores, con precios diarios ajustados de Yahoo Finance. Solo se emparejan dentro de su sector: 270 pares posibles.
2. **Elegir.** Con los 504 días de bolsa anteriores se aplica el test de Engle-Granger a cada par. Se eligen 10 como máximo.
3. **Operar.** Durante los 126 días siguientes se entra cuando la diferencia se aleja 2 desviaciones de su media. La señal de un día se ejecuta al cierre del siguiente. Después se avanza 126 días y se repite.
4. **Descontar costes.** 5 puntos básicos sobre cada importe comprado o vendido y un 0,5 % anual por el préstamo de acciones.
5. **Intentar desmentirlo.** Intervalo por bootstrap, placebo con pares al azar y una reserva que se abrió una sola vez, con la regla del veredicto escrita de antemano en el [diseño](docs/superpowers/specs/2026-12-23-pairs-backtester-design.md).

En desarrollo se probaron nueve combinaciones de parámetros. Alguna salió mejor que la del diseño, con un Sharpe de hasta 0,50, pero no se cambió nada: elegir la mejor después de verla es una forma de engañarse. Están todas en el informe.

## Cómo reproducirlo

Hace falta [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest -q       # no usa internet
uv run pairs report    # rehace las páginas y las imágenes con los resultados guardados
```

Para repetirlo desde los datos:

```bash
uv run pairs fetch     # descarga los precios en data/
uv run pairs dev       # periodo de desarrollo, alrededor de un minuto
```

Los precios no se publican aquí. Yahoo los recalcula con el tiempo, así que una descarga nueva puede dar cifras algo distintas. Además, `pairs holdout --confirm` se negará a ejecutarse con otros datos: `results/holdout_lock.json` guarda la huella de los originales. Para repetir la reserva con tu descarga, borra ese archivo en tu copia.

## Limitaciones

- **Solo hay supervivientes.** La lista de acciones se eligió hoy, así que faltan las empresas que quebraron o dejaron de cotizar. Esto puede mejorar los resultados de forma artificial y no se puede corregir con datos gratuitos.
- **El préstamo de acciones es un supuesto:** mismo coste para todas y siempre disponible.
- **Se supone que se opera al precio de cierre,** sin mover el mercado.
- **El efectivo rinde un 0 %,** así que los huecos sin par no ganan nada.
- **Es una sola estrategia.** El resultado no vale para todo el trading de pares.

**No es una recomendación de inversión.**

## Uso de Claude Code

El código, los tests y los textos los escribió [Claude Code](https://claude.com/claude-code). Sergio Cantero dirigió el proyecto: aprobó el diseño y los puntos de control y abrió la reserva. Las reglas de trabajo están en [`CLAUDE.md`](CLAUDE.md), y las decisiones y los fallos encontrados, en [`docs/decisiones.md`](docs/decisiones.md).

## English summary

**Does choosing stock pairs by cointegration add value, after costs and out of sample?** This walk-forward backtest covers 60 large US stocks. The answer is **inconclusive**: in the 2020-2026 holdout, opened only once, the net Sharpe ratio was −0.12 (95% bootstrap interval −0.74 to 0.52). Of 1,000 portfolios of random same-sector pairs traded under identical rules, 538 did at least as well (p = 0.54).

The engine is written from scratch and tested, including a test that future prices cannot change past results. The verdict rule was fixed before seeing any result. The main limitation is survivorship bias, because the stock list was chosen today. Code and commits are in English; the report and documentation are in Spanish. This is not investment advice.

## Licencia

[MIT](LICENSE)
