# Guía para dirigir el proyecto

## Preparación, una sola vez
1. Abre una terminal en esta carpeta y comprueba que tienes `uv` con `uv --version`. Si falta: `brew install uv`.
2. Ejecuta `git init` y después `claude`. Acepta la confianza en la carpeta: sin eso no se activan los permisos ni los hooks.
3. Si no tienes superpowers: `/plugin install superpowers@claude-plugins-official`.
4. Comprueba que `/context all` muestra `CLAUDE.md` y que `/hooks` muestra dos hooks.

No actives `/sandbox`: el bloqueo de `results/` también impediría que el programa guarde sus resultados.

## Un mensaje por sesión
Usa `/clear` entre bloques. Las casillas del plan guardan el progreso.

**Sesión 1 · 23 dic**
```text
Lee @docs/superpowers/specs/2026-12-23-pairs-backtester-design.md y @docs/superpowers/plans/2026-12-23-pairs-backtester.md. Apruebo el diseño. Usa superpowers:executing-plans para la Tarea 1 y para en el punto de control A. Enséñame la salida de los tests y el informe de calidad de datos.
```

**Sesión 2 · 23 dic**
```text
Apruebo el punto de control A. Sigue el plan con superpowers:executing-plans: solo la Tarea 2. Enséñame la salida de los tests.
```

**Sesión 3 · 24 dic** (antes, `/effort high`)
```text
Sigue el plan con superpowers:executing-plans: Tareas 3 y 4. Al acabar, explícame con números la operación calculada a mano de la Tarea 4.
```

**Sesión 4 · 26 dic** (`/effort high`)
```text
Sigue el plan con superpowers:executing-plans: Tareas 5 y 6, y para en el punto de control B. Antes de enseñármelo, usa el agente quant-reviewer y corrige solo lo que afecte al resultado.
```

**Sesión 5 · 27 dic** (`/effort high`)
```text
Apruebo el punto de control B. Haz los pasos 1 y 2 de la Tarea 7 y para. No abras la reserva.
```
Cuando estés conforme, escribe tú `/abrir-reserva`. Claude no puede iniciar ese comando.

**Sesión 6 · 28 dic**
```text
Sigue el plan con superpowers:executing-plans: Tarea 8, y para en el punto de control D. Sé ambicioso con el informe: que se entienda en dos minutos y se vea bien en el móvil. No subas nada a GitHub.
```

## Mientras trabaja
| Situación | Qué hacer |
|---|---|
| Se desvía | `Esc` y corrígelo |
| Va peor que antes | `/rewind` |
| Has corregido lo mismo dos veces | `/clear` y un mensaje mejor, no una tercera corrección |
| Quieres preguntar algo sin ensuciar la sesión | `/btw` |
| Gasta demasiado | `/usage` |
| Llegas al límite a medias | `claude --continue` cuando se renueve |

## Qué está bloqueado y por qué
| Regla | Cómo se aplica |
|---|---|
| No terminar con tests o lint rotos | Hook al acabar cada turno |
| No editar resultados a mano | Permiso denegado |
| Abrir la reserva y subir a GitHub | Pide tu permiso |

Son barreras contra despistes, no una caja fuerte: un script podría saltárselas.
