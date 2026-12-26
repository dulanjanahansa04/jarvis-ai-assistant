"""Live weather for JARVIS - free, keyless (Open-Meteo).

Live bug 2026-12-26: "Dubai wala ada weather eka kohomada?" went
to generic internet search (DuckDuckGo/Wikipedia), which has no
live weather answer, so JARVIS said it could not find it. Weather
now has its own source: Open-Meteo geocoding + forecast, no API
key, urllib only, Python 3.8 compatible.

Privacy: only the city name is sent. JARVIS_SEARCH=off disables
weather lookups too, same as internet search. Every failure
(offline, timeout, unknown city) returns None so callers can say
so honestly instead of inventing a forecast. Never crashes.
"""

import json
import os
import urllib.parse
import urllib.request

_TIMEOUT = 4.0
_USER_AGENT = "JARVIS-Assistant/1.0 (personal assistant; contact: local)"
DEFAULT_CITY = "Dubai"  # where Dulanjan is; JARVIS_CITY overrides

# WMO weather interpretation codes -> short English condition.
# The brain/local reply wraps this in Dulanjan's language.
_CONDITIONS = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "fog",
    51: "light drizzle",
    53: "drizzle",
    55: "heavy drizzle",
    56: "freezing drizzle",
    57: "freezing drizzle",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    66: "freezing rain",
    67: "freezing rain",
    71: "light snow",
    73: "snow",
    75: "heavy snow",
    77: "snow grains",
    80: "light rain showers",
    81: "rain showers",
    82: "heavy rain showers",
    83: "snow showers",
    86: "snow showers",
    95: "thunderstorm",
    96: "thunderstorm with hail",
    99: "thunderstorm with hail",
}


def enabled():
    """Weather is on unless JARVIS_SEARCH=off (or 0/no/false)."""
    return os.environ.get("JARVIS_SEARCH", "on").strip().lower() \
        not in ("off", "0", "no", "false")


def default_city():
    return os.environ.get("JARVIS_CITY", "").strip() or DEFAULT_CITY


def _fetch_json(url):
    request = urllib.request.Request(
        url, headers={"User-Agent": _USER_AGENT,
                      "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def _geocode(city):
    url = "https://geocoding-api.open-meteo.com/v1/search?" + \
        urllib.parse.urlencode({
            "name": city, "count": "1", "language": "en",
            "format": "json"})
    data = _fetch_json(url)
    results = data.get("results") or []
    return results[0] if results else None


def _forecast(latitude, longitude):
    url = "https://api.open-meteo.com/v1/forecast?" + \
        urllib.parse.urlencode({
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,"
                       "apparent_temperature,is_day,weather_code,"
                       "wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,"
                     "temperature_2m_min,"
                     "precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": "1",
        })
    return _fetch_json(url)


def _first(values):
    if isinstance(values, list) and values:
        return values[0]
    return None


def get_weather(city=None):
    """Current weather for `city` (default Dubai) or None.

    Returns a plain dict the tool layer / local reply can format:
    city, country, temperature_c, feels_like_c, humidity_percent,
    wind_kmh, condition, high_c, low_c, rain_chance_percent,
    source. Unknown city / offline / bad reply -> None.
    """
    if not enabled():
        return None
    city = (city or "").strip() or default_city()
    try:
        place = _geocode(city)
        if not place:
            return None
        data = _forecast(place["latitude"], place["longitude"])
    except Exception:
        return None  # offline / timeout / bad reply: honest None
    current = data.get("current") or {}
    daily = data.get("daily") or {}
    if current.get("temperature_2m") is None:
        return None
    code = current.get("weather_code")
    return {
        "city": place.get("name") or city,
        "country": place.get("country") or "",
        "temperature_c": current.get("temperature_2m"),
        "feels_like_c": current.get("apparent_temperature"),
        "humidity_percent": current.get("relative_humidity_2m"),
        "wind_kmh": current.get("wind_speed_10m"),
        "condition": _CONDITIONS.get(code, "unknown"),
        "weather_code": code,
        "high_c": _first(daily.get("temperature_2m_max")),
        "low_c": _first(daily.get("temperature_2m_min")),
        "rain_chance_percent": _first(
            daily.get("precipitation_probability_max")),
        "source": "Open-Meteo",
    }
