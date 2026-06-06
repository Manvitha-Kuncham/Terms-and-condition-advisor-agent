from __future__ import annotations
import httpx

def get_weather(lat: float, lon: float) -> dict:
    response = httpx.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "sunshine_duration,precipitation_sum",
            "timezone": "auto",
            "forecast_days": 7,
        },
    )
    data = response.json()
    daily = data.get("daily", {})

    sunshine_hours = daily.get("sunshine_duration", [])
    precipitation = daily.get("precipitation_sum", [])

    avg_sunshine = round(sum(sunshine_hours) / len(sunshine_hours) / 3600, 1) if sunshine_hours else 0
    avg_rain = round(sum(precipitation) / len(precipitation), 1) if precipitation else 0

    return {
        "avg_daily_sunshine_hours": avg_sunshine,
        "avg_daily_precipitation_mm": avg_rain,
        "solar_viable": avg_sunshine >= 4,
        "summary": f"{avg_sunshine} hrs/day sunshine, {avg_rain} mm/day rain on average",
    }