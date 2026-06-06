from __future__ import annotations
import httpx

PLACE_TYPES = ["golf_course", "airport", "industrial", "stadium", "power_plant", "cemetery", "quarry"]

def get_nearby_places(lat: float, lon: float, radius_km: int = 5, search_term: str = None) -> dict:

    delta = radius_km / 111
    viewbox = f"{lon - delta},{lat + delta},{lon + delta},{lat - delta}"

    if search_term:
        response = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": search_term,
                "format": "json",
                "limit": 5,
                "viewbox": viewbox,
                "bounded": 0,  # don't restrict strictly, solar installers may be slightly outside
            },
            headers={"User-Agent": "tc-advisor-app"},
        )
        results = response.json()
        found = [{"name": r.get("display_name", "").split(",")[0], "address": r.get("display_name")} for r in results]
        return {
            "search_term": search_term,
            "results": found,
            "count": len(found),
            "summary": ", ".join(p["name"] for p in found) if found else "No results found nearby",
        }

    found = []
    for place_type in PLACE_TYPES:
        response = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": place_type.replace("_", " "),
                "format": "json",
                "limit": 3,
                "viewbox": viewbox,
                "bounded": 1,
            },
            headers={"User-Agent": "tc-advisor-app"},
        )
        results = response.json()
        for r in results:
            found.append({"type": place_type, "name": r.get("display_name", "").split(",")[0]})

    return {
        "radius_km": radius_km,
        "nearby_places": found,
        "has_concerns": len(found) > 0,
        "summary": ", ".join(p["name"] for p in found) if found else "No notable nearby places found",
    }