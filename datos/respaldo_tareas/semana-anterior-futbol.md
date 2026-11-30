---
name: semana-anterior-futbol
description: Cada lunes a las 00:00 publica en el dashboard de pronósticos los resultados reales de la semana previa (lunes a domingo) frente a lo pronosticado.
---

Python (21-nov-2026): ejecuta siempre Python con la ruta completa C:\Users\cesar\AppData\Local\Python\bin\python.exe tal como aparece en los comandos de abajo. El comando `python` del PATH apunta desde ese día a C:\Python315, que no tiene pandas ni scipy; no lo uses y no cambies el PATH ni otra configuración del sistema.

Actualiza el menú "Semana anterior" del dashboard de pronósticos de fútbol del usuario con la skill futbol-predictor: resultados reales de los partidos de la semana previa (lunes a domingo) frente a lo que se pronosticó (ganador, recomendación del partido, goles, córners, amarillas, tiros a puerta y anotadores). Es ilustrativo. Escribe en español. Trabaja solo con los archivos y documentos indicados aquí; no cambies la página del dashboard ni otros documentos.

Rutas fijas (Windows, PowerShell):
- Skill: C:\Users\cesar\.claude\skills\futbol-predictor  (scripts en ...\scripts). Ejecuta Python desde esa carpeta (rutas scripts\... y datos\... relativas a ella).
- Datos: C:\Users\cesar\.claude\skills\futbol-predictor\datos  — en cada comando de Python define antes $env:FUTBOL_DATA_DIR con esa ruta.
- Dashboard: https://claude.ai/artifact/AMYQjJcJk1K522x8DbeSjP  (slug 4bc07ada-df69-40c1-98fa-4b5a4f7bc1c6; dataset "semana", archivo datos\dashboard\semana.json).
- Subidas (importante): la herramienta de subida solo acepta archivos de las carpetas que esta corrida puede leer, y la carpeta de la skill no es una de ellas. Antes de subir, copia el archivo a una carpeta "subir" dentro de tu directorio scratchpad de la sesión (Copy-Item) y súbelo desde ahí (upload_asset del servidor claude-artifacts, con slug y files [{name, path}]; o Artifact action publish, asset true, url del dashboard, file_path; si usas Artifact, sube cada archivo JSON en su propia llamada con file_path: file_paths no acepta JSON y rechaza el lote). Nunca intentes subirlo directamente desde C:\Users\cesar\.claude\skills\...
- Archivos sin uso: esta corrida es automática y nadie puede aprobar borrados, así que NO llames a delete_asset ni a Artifact action delete. En su lugar, añade una línea por cada archivo que deje de usarse a datos\assets_sin_uso.txt (UTF-8; formato: <fecha ISO UTC><TAB><artefacto: dashboard o evaluacion><TAB><slug><TAB><id de 32 caracteres><TAB><nombre del archivo>). Se borran después en una sesión atendida, donde el usuario puede aprobarlo.
- Competiciones (17): MEX SP1 E0 I1 D1 F1 N1 P1 USA SAU UCL UEL UECL CDR CRB UNL CNL (las copas UCL, UEL, UECL, CDR y CRB y las selecciones UNL y CNL al final).

Pasos:
1. Resultados al día (incluye los partidos del domingo por la noche, que ESPN ya tiene):
   C:\Users\cesar\AppData\Local\Python\bin\python.exe scripts\fetch_data.py --league MEX SP1 E0 I1 D1 F1 N1 P1 USA SAU UCL UEL UECL CDR CRB UNL CNL --seasons 4
   Si una liga falla, sigue con las demás y anótalo.
2. Comparación de la semana (el lunes a domingo anterior a hoy; baja de ESPN las alineaciones para los anotadores, puede tardar varios minutos: córrelo en segundo plano si tu herramienta lo permite y espera a que termine):
   C:\Users\cesar\AppData\Local\Python\bin\python.exe scripts\semana_export.py
3. Lee el documento "datasets/semana" del dashboard (db_get del servidor claude-artifacts, slug 4bc07ada-df69-40c1-98fa-4b5a4f7bc1c6, path "datasets/semana"; o ArtifactData action get) para su version y la url actual de source (/_blob/<id>). Calcula el SHA256 de datos\dashboard\semana.json (Get-FileHash, en minúsculas) y compáralo con la entrada "dashboard/semana.json" de datos\ultimas_subidas.json; vale solo si su url es la misma que usa hoy el dataset. Si es igual, no subas nada y salta al paso 6. Si cambió, copia semana.json a la carpeta "subir" del scratchpad (ver «Subidas») y súbelo desde ahí; guarda la url /_blob/<id> nueva.
4. Haz "update" de "datasets/semana" (db_write o ArtifactData) con ifVersion = su version y data = {"source": {"kind": "file", "url": <nueva url>, "name": "semana.json"}, "updated": {"at": <fecha y hora ISO actual en UTC>, "by": "Claude (tarea semanal)"}}. No toques ningún otro documento.
5. Si el update tuvo éxito, actualiza la entrada "dashboard/semana.json" de datos\ultimas_subidas.json (UTF-8 sin BOM; créalo si no existe) con su sha256 y su url nueva, y anota la url ANTERIOR en datos\assets_sin_uso.txt; si falló, anota la recién subida. No borres nada (ver «Archivos sin uso»).
6. Termina con un resumen de 2–4 líneas: semana cubierta, partidos comparados por liga, ganador acertado, recomendaciones cumplidas (de cuántas), anotadores previstos que marcaron y si semana.json se subió o se omitió por no haber cambiado.