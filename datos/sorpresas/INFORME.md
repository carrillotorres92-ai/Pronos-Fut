# Sorpresas: qué no ven el mercado ni el modelo (9-dic-2026)

Datos: 33,743 partidos de liga 2023-2026 con cuota de cierre (23,745 con apertura), 7,872 con el pronóstico
walk-forward del modelo, 5,245 con primer gol y rojas de ESPN, 2,000 de copas (backtest) y 949 publicados en vivo.
Script: `scripts/sorpresas.py` (tabla y resumen en esta carpeta).

## 1. Las sorpresas son menos frecuentes de lo que pagan las cuotas
- Favoritos de 60%+ no ganaron 27.9% de las veces; la cuota de cierre esperaba 30.9%.
- Sesgo favorito / no favorito: el débil de menos de 10% gana 5.1% (la cuota dice 7.5%, ROI -36%); de 10-15%, 11.0% (12.7%, ROI -18%).
- El modelo subestima a los favoritos más que el mercado: en 70-80% el modelo dice 69%, el mercado 74% y pasa 79%.

## 2. Cómo pasan las sorpresas (dentro del partido, no se ven antes)
- En 51.5% de las sorpresas el débil anotó primero (14.1% cuando gana el favorito).
- Si el débil anota primero, el favorito gana: 16% (33-50%), 25% (50-60%), 35% (60-70%), 51% (70-80%), 70% (80%+).
- Roja al favorito: 11.3% de las sorpresas contra 4.0% cuando gana. No se puede anticipar: con árbitros más o menos
  estrictos la probabilidad de roja queda entre 12% y 14% y no agrega información al mercado.

## 3. Factores previos que el mercado NO ignora
Probados con temporada fuera de muestra, ninguno mejora a la cuota de cierre: descanso, partido europeo antes o
después, puntos o goles por encima de lo esperado (suerte), racha, inicio o final de temporada, árbitro.

## 4. Lo que el modelo no ve y el mercado sí
- Movimiento de la línea (apertura a cierre): con el modelo como base es el factor más fuerte (z = 3.2,
  +2.7 de log-loss por 1000 partidos). Si la línea se mueve 5+ puntos hacia el favorito, ni el cierre llega:
  cierre 53.5%, real 56.4%.
- Cerca del partido la línea es mejor: RPS apertura 0.2024, cierre 0.2014. En ligas, mezclar el modelo con la cuota
  de cierre ya no mejora a la cuota sola (0.1980).

## 5. Copas sin cuotas (backtest walk-forward)
- Champions, Europa League, Carabao y Copa Italia: el modelo se queda corto con los favoritos (Champions 70%+: dice 77%,
  pasa 95%). Calibración por potencia ajustada hacia atrás: RPS -0.0045 en Champions, -0.0031 en Carabao.
- Copa del Rey: al revés en los favoritos de 70%+ (dice 78%, pasa 62%, 71 partidos): partido único en la cancha
  del equipo modesto. La potencia no lo corrige; falta un ajuste por categoría del rival y la sede.

## Técnica propuesta
1. Actualizar con la línea más cercana al partido (corrida de 1 a 2 horas antes) y dar peso total al mercado cuando
   la línea se mueve 4+ puntos.
2. Calibración por copa (potencia k ajustada en el historial de cada copa) para los partidos sin cuotas, solo donde mejora.
3. Índice de fragilidad para parlays: probabilidad de que la selección se cumpla si el débil anota primero. Preferir
   selecciones que aguanten ese escenario (doble oportunidad, hándicap +, goles) y evitar no favoritos de menos de 15%.
4. No subir la probabilidad de la sorpresa por factores de contexto: el mercado ya los cobra; los sobresaltos son
   gol temprano del débil y rojas, que son azar.
