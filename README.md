# futbol-predictor — Habilidad para Claude Code

## Instalación
1. Descomprime la carpeta `futbol-predictor` en:
   - `~/.claude/skills/futbol-predictor/` (disponible en todos tus proyectos), o
   - `.claude/skills/futbol-predictor/` dentro de un proyecto concreto.
2. Instala las dependencias: `pip install pandas numpy scipy tabulate`
3. Abre Claude Code y pide, por ejemplo:
   - "Analiza las tendencias de la Liga MX y la Premier esta temporada"
   - "¿Quién gana el América vs Chivas? Dame probabilidades y marcador probable"
   - "Predice todos los partidos de LaLiga de este fin de semana"
   - "¿Qué tan fiable es el modelo en la Serie A?"

Claude detecta la habilidad automáticamente; también puedes invocarla con `/futbol-predictor`.

## Uso directo (sin Claude)
```bash
python scripts/fetch_data.py --league E0 MEX --seasons 4 --fixtures
python scripts/trends.py --league E0 MEX
python scripts/predict.py --league MEX --home America --away Guadalajara
python scripts/backtest.py --league E0
```

Datos: football-data.co.uk (gratis) y, para tiros/córners/descanso de ligas extra
(Liga MX, MLS…), la API pública no oficial de ESPN. Las predicciones son probabilísticas
y no garantizan resultados.
