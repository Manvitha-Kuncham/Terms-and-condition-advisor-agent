from __future__ import annotations

import requests
from google.adk.tools import ToolContext


def geocode_address(address: str, tool_context: ToolContext) -> dict:
    """Convert a street address to lat/lon coordinates using OpenStreetMap Nominatim."""
    print(f"[location] geocoding: {address!r}")
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": address, "format": "json", "limit": 1, "addressdetails": 1}
    headers = {"User-Agent": "TC-Advisor/1.0 (agreement-analysis-tool)"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        r.raise_for_status()
        results = r.json()
    except Exception as e:
        print(f"[location] geocode error: {e}")
        return {"success": False, "error": str(e)}

    if not results:
        return {"success": False, "error": "Address not found. Please provide a more specific address."}

    place = results[0]
    lat = float(place["lat"])
    lon = float(place["lon"])
    display_name = place.get("display_name", address)

    tool_context.state["lat"] = lat
    tool_context.state["lon"] = lon
    tool_context.state["display_name"] = display_name

    print(f"[location] geocoded => lat={lat}, lon={lon}")
    return {"success": True, "lat": lat, "lon": lon, "display_name": display_name}


def get_weather_and_sunlight(lat: float, lon: float, tool_context: ToolContext) -> dict:
    """Get annual sunlight hours and weather patterns for a location using Open-Meteo (free)."""
    print(f"[location] fetching sunlight data for ({lat}, {lon})")
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": ["sunshine_duration", "precipitation_sum", "wind_speed_10m_max"],
        "timezone": "auto",
        "past_days": 92,
        "forecast_days": 1,
    }
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print(f"[location] weather error: {e}")
        return {"success": False, "error": str(e)}

    daily = data.get("daily", {})
    sunshine = [s for s in daily.get("sunshine_duration", []) if s is not None]
    precip = [p for p in daily.get("precipitation_sum", []) if p is not None]
    wind = [w for w in daily.get("wind_speed_10m_max", []) if w is not None]

    avg_daily_sun_sec = sum(sunshine) / len(sunshine) if sunshine else 0
    avg_daily_sun_hours = avg_daily_sun_sec / 3600
    annual_sun_hours = int(avg_daily_sun_hours * 365)
    avg_precip = round(sum(precip) / len(precip), 1) if precip else 0
    avg_wind = round(sum(wind) / len(wind), 1) if wind else 0

    if avg_daily_sun_hours >= 5:
        quality = "excellent"
    elif avg_daily_sun_hours >= 4:
        quality = "good"
    elif avg_daily_sun_hours >= 3:
        quality = "moderate"
    else:
        quality = "poor"

    result = {
        "success": True,
        "avg_daily_sun_hours": round(avg_daily_sun_hours, 1),
        "annual_sun_hours_estimate": annual_sun_hours,
        "solar_quality": quality,
        "avg_daily_precip_mm": avg_precip,
        "avg_wind_speed_kmh": avg_wind,
    }
    tool_context.state["solar_data"] = result
    print(f"[location] solar quality={quality}, {avg_daily_sun_hours:.1f} hrs/day")
    return result


def get_nearby_hazards(lat: float, lon: float, tool_context: ToolContext) -> dict:
    """Find nearby hazards relevant to solar panel installation (golf courses, airports, etc.)."""
    print(f"[location] searching nearby hazards around ({lat}, {lon})")
    radius = 800  # meters

    # Overpass API query — golf courses (projectile risk) and airports (shadow/regulations)
    query = f"""
[out:json][timeout:15];
(
  way["leisure"="golf_course"](around:{radius},{lat},{lon});
  relation["leisure"="golf_course"](around:{radius},{lat},{lon});
  node["aeroway"="aerodrome"](around:3000,{lat},{lon});
  way["aeroway"="aerodrome"](around:3000,{lat},{lon});
  way["natural"="wood"](around:200,{lat},{lon});
);
out tags;
"""
    hazards = []
    try:
        r = requests.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            timeout=20,
        )
        r.raise_for_status()
        elements = r.json().get("elements", [])

        types_found = set()
        for el in elements:
            tags = el.get("tags", {})
            leisure = tags.get("leisure", "")
            aeroway = tags.get("aeroway", "")
            natural = tags.get("natural", "")

            if leisure == "golf_course" and "golf_course" not in types_found:
                types_found.add("golf_course")
                name = tags.get("name", "Unnamed golf course")
                hazards.append({
                    "type": "golf_course",
                    "name": name,
                    "description": f"Golf course '{name}' found within {radius}m — stray balls can damage panels",
                    "severity": "high",
                    "recommendation": (
                        "Request that the contractor amend the liability clause to cover "
                        "projectile/external-object damage, OR add a rider to your homeowner's policy."
                    ),
                })
            if aeroway == "aerodrome" and "airport" not in types_found:
                types_found.add("airport")
                name = tags.get("name", "Nearby airport/airfield")
                hazards.append({
                    "type": "airport",
                    "name": name,
                    "description": f"Airport/airfield '{name}' nearby — may affect installation permits or reflectivity regulations",
                    "severity": "medium",
                    "recommendation": "Verify local regulations on panel placement near aviation facilities.",
                })
            if natural == "wood" and "forest" not in types_found:
                types_found.add("forest")
                hazards.append({
                    "type": "forest",
                    "description": "Wooded area within 200m — falling branches and shading risk",
                    "severity": "medium",
                    "recommendation": "Check contract coverage for falling tree/branch damage.",
                })

    except Exception as e:
        print(f"[location] hazard lookup error: {e}")
        # Non-fatal — return empty hazards
        hazards = []

    result = {"hazards": hazards, "radius_checked_m": radius}
    tool_context.state["nearby_hazards"] = hazards
    print(f"[location] found {len(hazards)} hazards")
    return result
