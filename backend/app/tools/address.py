from __future__ import annotations
import httpx

def validate_address(address: str) -> dict:
    response = httpx.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": address, "format": "json", "limit": 1, "addressdetails": 1},
        headers={"User-Agent": "tc-advisor-app"},
    )
    results = response.json()

    if not results:
        return {"valid": False, "message": "Address not found. Please provide a more specific address including city and state."}

    r = results[0]
    a = r.get("address", {})

    return {
        "valid": True,
        "display_name": r["display_name"],
        "lat": float(r["lat"]),
        "lon": float(r["lon"]),
        "house_number": a.get("house_number"),
        "road": a.get("road"),
        "city": a.get("city") or a.get("town") or a.get("village"),
        "state": a.get("state"),
        "country": a.get("country"),
        "postcode": a.get("postcode"),
    }