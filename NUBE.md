# Correr los pronósticos en la nube (sin la PC encendida)

Este repositorio contiene la skill `futbol-predictor` completa: scripts, datos históricos,
registros de pronósticos (`datos/registro_*.csv`, lo único irremplazable) y la caché de ESPN.

## 1. Subir el repositorio a GitHub (una sola vez)

Hecho el 27-oct-2026: repositorio privado https://github.com/carrillotorres92-ai/Pronos-Fut
(remoto `origin`, rama `main`). Para subir cambios desde la PC:

```
git -C C:\Users\cesar\.claude\skills\futbol-predictor push
```

## 2. Conectar GitHub con Claude Code en la nube

1. Entra a claude.ai/code (también funciona desde la app de Claude en el celular).
2. Conecta tu cuenta de GitHub y da acceso al repositorio `carrillotorres92-ai/Pronos-Fut`.
3. En el entorno de la nube ("Default"), cambia el acceso a la red para permitir
   exactamente estos dominios (la prueba del 27-oct falló con 403 sin ellos):
   - `www.football-data.co.uk`
   - `site.api.espn.com`
   Instala con `python -m pip install -r requirements.txt` (el `pip` suelto apunta a otra
   versión de Python en la nube).

Rutinas creadas (claude.ai/code/routines):
- `trig_01ALYifvyK96u31W6Czc6g6J` — Pronósticos de fútbol (nube, cada 6 h). Pausada hasta el cambio.
- `trig_014qxXqcn3gk9WEvNChhuZum` — corrida de prueba (una vez; se puede re-armar).

## 3. Crear la tarea programada en la nube

Usa como instrucciones las de la tarea local `pronosticos-futbol`, con estos cambios:

- Rutas relativas a la raíz del repositorio (Linux, bash): `export FUTBOL_DATA_DIR=$PWD/datos`
  y `python scripts/...` con barras normales.
- Al empezar: `git pull`. Al terminar (después del paso 11):
  `git add -A && git commit -m "Corrida <fecha hora>" && git push`.
  Si el push choca con otro cambio: `git pull --rebase` y reintenta.
- Notas del analista: `out_dir` = `/tmp/notas_tmp` y `--dir /tmp/notas_tmp`.
- Horario: 00:00, 06:00, 12:00 y 18:00 hora de México (06:00, 12:00, 18:00 y 00:00 UTC).

## 4. Cambio de la PC a la nube

Nunca deben correr las dos versiones a la vez (los registros se separarían):

1. Haz una corrida de prueba en la nube a mano y revisa los tres artefactos.
2. Si sale bien: desactiva la tarea local `pronosticos-futbol` y activa la de la nube.
3. Las tareas `dia-anterior-futbol` y `semana-anterior-futbol` se migran igual.

Desde ese momento la copia de GitHub es la fuente de verdad. Para trabajar en la PC,
antes haz `git pull`.
