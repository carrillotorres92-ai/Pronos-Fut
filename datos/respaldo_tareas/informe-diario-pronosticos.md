---
name: informe-diario-pronosticos
description: Cada día a las 06:45 genera un archivo MD con los pronósticos del día: recomendación por partido, listado completo de selecciones, justificación estadística y factores subjetivos registrados.
---

Python (21-nov-2026): ejecuta siempre Python con la ruta completa C:\Users\cesar\AppData\Local\Python\bin\python.exe tal como aparece en los comandos de abajo. El comando `python` del PATH apunta desde ese día a C:\Python315, que no tiene pandas ni scipy; no lo uses y no cambies el PATH ni otra configuración del sistema.

Genera el informe diario en Markdown de los pronósticos de fútbol del usuario con la skill futbol-predictor. Escribe en español. No cambies ningún artefacto ni otros archivos.

Rutas fijas (Windows, PowerShell):
- Skill: C:\Users\cesar\.claude\skills\futbol-predictor  (ejecuta Python desde esa carpeta).
- Datos: C:\Users\cesar\.claude\skills\futbol-predictor\datos  — define antes $env:FUTBOL_DATA_DIR con esa ruta.
- Informes: C:\Users\cesar\Documents\Pronosticos Futbol\informes  (un archivo pronosticos_AAAA-MM-DD.md por día).

Pasos:
1. C:\Users\cesar\AppData\Local\Python\bin\python.exe scripts\informe_md.py
   Usa los datos de la última actualización del dashboard (la de las 06:00) y escribe el informe de los partidos de hoy: recomendación por partido, justificación estadística (probabilidades final, del modelo y del mercado, goles esperados, Elo, tiros, córners, amarillas, escenarios y fiabilidad de la liga), factores subjetivos ya registrados (noticias revisadas, notas del analista, opiniones de medios y analistas con sus motivos, partidos de otra competición en los días siguientes, importancia en la tabla, clásicos y equipos con pocos datos) y el listado completo de selecciones.
2. Si datos\dashboard\partidos.json tiene más de 8 horas (la actualización de las 06:00 no corrió), genera el informe igual y dilo en el resumen.
3. Termina con 2–3 líneas: ruta del archivo, número de partidos y competiciones, y las tres recomendaciones con mayor probabilidad (selección y porcentaje). Recuerda que son probabilidades, no consejos de apuesta.