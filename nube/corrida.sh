#!/usr/bin/env bash
# Pasos mecánicos de la tarea diaria en la nube (ver nube/TAREA.md). Uso: bash nube/corrida.sh <fase> [args]
# Repos esperados lado a lado: pronos-fut (este), pronos (sitio) y pronos-deportes.
set -uo pipefail
FUT="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(dirname "$FUT")"
WEB="$ROOT/pronos"
DEP="$ROOT/pronos-deportes"
NUBE="$FUT/nube"
TMP="${TAREA_TMP:-/tmp/tarea}"
mkdir -p "$TMP"
export FUTBOL_DATA_DIR="$FUT/datos" DEPORTES_DATA_DIR="$DEP/_datos" DEPORTES_DIR="$DEP/dashboard_datos"
export PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8
# 30-nov-2026: el contenedor está en UTC y los scripts de fútbol usan la hora de la máquina para fecha y hora de
# cada partido y para fecha_prediccion; sin esto las horas salían 6 h adelantadas.
export TZ=America/Mexico_City
HOY=$(TZ=America/Mexico_City date +%F)
AYER=$(TZ=America/Mexico_City date -d "$HOY -1 day" +%F)
HORA=$(TZ=America/Mexico_City date +%H)
DOW=$(TZ=America/Mexico_City date +%u)   # 1 = lunes
LIGAS="MEX SP1 SP2 E0 I1 D1 D2 F1 N1 N2 P1 T1 AUT B1 NOR G1 DNK E1 E2 E3 USA BRA ARG SAU UCL UEL UECL CDR CRB CIT FAC SCC UNL CNL"
R="python3 $NUBE/https_run.py"

fase="${1:-}"; shift || true
case "$fase" in
  info)
    if   [ "$HORA" -lt 11 ]; then corrida=manana
    elif [ "$HORA" -lt 16 ]; then corrida=mediodia
    else corrida=tarde; fi
    echo "{\"hoy\": \"$HOY\", \"ayer\": \"$AYER\", \"hora\": \"$HORA\", \"lunes\": $([ "$DOW" = 1 ] && echo true || echo false), \"corrida\": \"$corrida\"}"
    ;;
  preparar)
    for d in "$FUT" "$WEB" "$DEP"; do [ -d "$d/.git" ] || { echo "FALTA el repositorio $d"; exit 1; }; done
    python3 -m pip install -q -r "$FUT/requirements.txt" pyarrow requests 2>&1 | grep -v -i "warning" || true
    for d in "$FUT" "$WEB" "$DEP"; do git -C "$d" pull -q --rebase --autostash origin main || { echo "git pull falló en $d"; exit 1; }; done
    ln -sfn "$DEP/_datos" "$ROOT/deportes_data"
    mkdir -p "$HOME/.claude/skills"; ln -sfn "$DEP/_skill" "$HOME/.claude/skills/deportes-predictor"
    echo "listo: $HOY $HORA h (México)"
    ;;
  futbol_datos)      # descarga + lista provisional para noticias
    cd "$FUT"
    python3 scripts/fetch_data.py --league $LIGAS --seasons 4 --fixtures > "$TMP/fetch.log" 2>&1
    grep -E "^== |ERROR|partidos jugados" "$TMP/fetch.log" | grep -B1 -E "ERROR" || echo "fetch sin errores"
    grep -c "403\|Tunnel connection failed" "$TMP/fetch.log" | sed 's/^/bloqueos de red: /'
    python3 scripts/dashboard_export.py --league $LIGAS --out datos/dashboard_tmp --no-registro --no-jugadores > "$TMP/provisional.log" 2>&1
    tail -3 "$TMP/provisional.log"
    ;;
  notas)             # $1 = carpeta con <id>.json de las notas del Cuaderno
    cd "$FUT"; python3 scripts/notas_analista.py --dir "$1"
    ;;
  fiabilidad)        # backtest de ligas con más de 7 días (campo "fecha" del json), 4 en paralelo
    cd "$FUT"
    python3 - "$LIGAS" > "$TMP/viejas.txt" <<'E'
import json, sys, datetime as dt, os
hoy = dt.date.today()
for l in sys.argv[1].split():
    f = f"datos/{l}_backtest.json"
    try: fecha = dt.date.fromisoformat(json.load(open(f))["fecha"][:10])
    except Exception: fecha = None
    if fecha is None or (hoy - fecha).days > 7: print(l)
E
    echo "ligas a recalcular: $(tr '\n' ' ' < "$TMP/viejas.txt")"
    mkdir -p datos/backtest_dump
    xargs -a "$TMP/viejas.txt" -P 4 -I{} sh -c 'case {} in UCL|UEL|UECL|CDR|CRB|CIT|FAC|SCC|UNL|CNL) x="--refit-days 14";; *) x="";; esac; python3 scripts/backtest.py --league {} --json --dump datos/backtest_dump/bt_{}.csv $x > /tmp/tarea/bt_{}.log 2>&1 && echo "ok {}" || echo "FALLÓ {}"'
    ;;
  futbol_final)      # exportación con ajustes, evaluación y menús
    cd "$FUT"
    python3 scripts/dashboard_export.py --league $LIGAS --ajustes datos/ajustes.json --out datos/dashboard > "$TMP/export.log" 2>&1 || { tail -20 "$TMP/export.log"; exit 1; }
    grep -E "^[A-Z0-9]+: |Listo|1 MB|AVISO" "$TMP/export.log"
    for s in evaluar_registro calibracion posiciones tarjetas recomendaciones; do
      a=""; [ "$s" = tarjetas ] && a="--dashboard"
      python3 scripts/$s.py $a > "$TMP/$s.log" 2>&1 && echo "ok $s" || { echo "FALLÓ $s"; tail -5 "$TMP/$s.log"; }
    done
    # 9-dic-2026: partes < 1 MB de mercados (12), jugadores (2) y evaluados (2) para los dashboards
    python3 scripts/partes.py mercados jugadores evaluados | grep -i aviso || true
    ;;
  resultados)        # Día anterior siempre; Semana anterior si es lunes. $1 = carpeta de picks del Cuaderno
    cd "$FUT"; picks="${1:-$TMP/picks_vacio}"; mkdir -p "$picks"
    python3 scripts/semana_export.py --dia "$AYER" --picks "$picks" 2>&1 | grep -v -i warning | grep -v read_csv
    if [ "$DOW" = 1 ]; then python3 scripts/semana_export.py --hasta "$AYER" 2>&1 | grep -v -i warning | grep -v read_csv; fi
    ;;
  deportes)
    cd "$DEP"; F=_skill/scripts/fetch_data.py
    { $R $F --sport nfl --seasons 4; $R $F --sport nba nhl mlb lmp lmb ncaam ncaaw --seasons 3
      $R deportes_completar.py --dias 3; $R deportes_momios.py --dias 3
      $R jugadores.py --bajar   # box scores por jugador (NBA, NHL, NFL) para los props
      if [ "$DOW" = 1 ]; then   # lunes: walk-forward de todas las opciones y calibración por mercado
        $R deportes_wf.py; $R calibracion_mercados.py; $R jugadores.py --probar; fi
      $R deportes_export.py --hoy "$HOY"; $R deportes_menus.py --hoy "$HOY"
      $R deportes_analisis.py --hoy "$HOY"; $R partes.py; } > "$TMP/deportes.log" 2>&1
    grep -E "ERROR|Traceback|juegos próximos|próximos,|AVISO" "$TMP/deportes.log" | grep -v "hoopR\|pyarrow\|fastparquet"
    ;;
  analisis_pendientes)  # marcadores de hoy y partidos a cubrir -> $TMP/pendientes.json
    cd "$FUT/datos/analisis"
    python3 resultados.py "$HOY" > "$TMP/resultados_analisis.log" 2>&1 || tail -3 "$TMP/resultados_analisis.log"
    python3 diario.py pendientes --dias 3 > "$TMP/pendientes.json" && python3 -c "
import json; p=json.load(open('$TMP/pendientes.json', encoding='utf-8-sig')); print(len(p), 'partidos;', sum(1 for x in p if not x.get('tiene_texto')), 'sin texto')"
    ;;
  analisis_guardar)  # $1 = fichas.json, $2 = claves.json (opcional)
    cd "$FUT/datos/analisis"; python3 diario.py guardar "$1"; [ -n "${2:-}" ] && python3 diario.py claves "$2"; true
    ;;
  informe)           # informe diario en Markdown (antes tarea de la PC informe-diario-pronosticos)
    cd "$FUT"; mkdir -p informes; python3 scripts/informe_md.py --fecha "$HOY" --out "$FUT/informes"
    ;;
  x_diario)          # imágenes para X e Instagram -> pronos/herramientas/x_diario/HOY/
    # 1-dic-2026 (a pedido del usuario): solo se publican los picks del parlay de riesgo bajo del día, no todos;
    # al día siguiente se califican esos mismos y se dice cuántos aciertos hubo en el resto de la jornada.
    # x_diario.py (imágenes con todos los picks) ya no se usa en la tarea.
    cd "$WEB"
    PYTHONPATH="$FUT/scripts" python3 herramientas/publicar_web.py --demo > "$TMP/demo.log" 2>&1 || { tail -5 "$TMP/demo.log"; exit 1; }
    X="XDIARIO_CHROME=$NUBE/chrome.sh PYTHONPATH=$FUT/scripts"
    env $X python3 herramientas/parlay_historia.py guardar
    env $X python3 herramientas/parlay_historia.py picks
    env $X python3 herramientas/parlay_historia.py historia --fecha "$AYER"
    ls herramientas/x_diario/"$HOY"/*.png 2>/dev/null; echo "textos: herramientas/x_diario/$HOY/picks.json e historias.json"
    ;;
  analisis_armar)
    cd "$FUT/datos/analisis"; python3 diario.py armar
    ;;
  web)               # sube fútbol y otros deportes al sitio (Supabase); la llave la pone el proxy
    cd "$WEB"
    PK=$(curl -sS https://webpronos.carrillo-torres92.workers.dev/js/config.js | grep -o "sb_publishable_[A-Za-z0-9_-]*" | head -1)
    [ -n "$PK" ] || { echo "no pude leer la llave publicable del sitio"; exit 1; }
    PK="$PK" SUPABASE_URL=https://fpavfoflrogeydjawfeq.supabase.co SUPABASE_SERVICE_ROLE_KEY=proxy-injected \
      PYTHONPATH="$FUT/scripts" python3 "$NUBE/subir_web.py" herramientas/publicar_web.py --subir
    ;;
  parlay_valor)      # 16-dic-2026: parlay con valor de USO PERSONAL (PNG solo para el usuario; NO se publica)
    # momios de hoy y mañana (1 crédito de The Odds API por liga con partidos) -> parlay de 2-3 patas en una casa
    cd "$FUT"; OUT="$FUT/informes/parlay_valor"; mkdir -p "$OUT"
    TZ=UTC python3 scripts/valor_hoy.py --rutina 2> "$TMP/valor_hoy.log" | head -1 || true
    grep -E "AVISO|error|créditos restantes" "$TMP/valor_hoy.log" | tail -3
    TZ=UTC XDIARIO_CHROME="$NUBE/chrome.sh" python3 scripts/parlay_valor.py proponer --top 3 --png "$OUT" | tail -40
    ;;
  guardar)           # commit y push de los tres repos
    msg="Corrida en la nube $(TZ=America/Mexico_City date '+%F %H:%M') (México)"
    for d in "$FUT" "$WEB" "$DEP"; do
      cd "$d"; git add -A -- . ':!**/__pycache__/**'
      git diff --cached --quiet && { echo "$(basename "$d"): sin cambios"; continue; }
      git commit -q -m "$msg"
      for i in 1 2 3; do git -c push.negotiate=true push -q origin HEAD:main 2>/dev/null && { echo "$(basename "$d"): push ok"; break; }
        git pull -q --rebase origin main || true; [ $i = 3 ] && echo "$(basename "$d"): PUSH FALLÓ"; done
    done
    ;;
  *) echo "fase desconocida: $fase"; exit 2;;
esac
