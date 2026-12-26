"""Live weather for JARVIS - free, keyless (Open-Meteo + wttr.in).

Live bug 2026-12-26: "Dubai wala ada weather eka kohomada?" went
to generic internet search (DuckDuckGo/Wikipedia), which has no
live weather answer, so JARVIS said it could not find it. Weather
now has its own sources, no API key, urllib only, Python 3.8
compatible:

1. Open-Meteo forecast. Known cities (Dubai first - where
   Dulanjan is) use hardcoded coordinates, so no geocoding
   round-trip is needed; other cities are geocoded first.
2. wttr.in (format=j1) as a fallback when Open-Meteo times out,
   is blocked, or returns no usable data - the live Render
   server failed Open-Meteo even though it answers fine from
   other machines, so one source is not enough.

Privacy: only the city name is sent. JARVIS_SEARCH=off disables
weather lookups too, same as internet search. Every failure
(offline, timeout, unknown city) returns None so callers can say
so honestly instead of inventing a forecast, and
get_weather_detailed() also returns the per-source error reason
so the failure reply / diagnose can show WHY it failed.
Never crashes.
"""

import json
import os
import urllib.parse
import urllib.request

# Generous per-request timeout: the free Render instance is slow
# to wake and its outbound calls can crawl; 4s was not enough.
_TIMEOUT = 8.0
_USER_AGENT = ("Mozilla/5.0 (compatible; JARVIS-Assistant/1.0; "
               "+https://github.com/dulanjanahansa04/"
               "jarvis-ai-assistant)")
DEFAULT_CITY = "Dubai"  # where Dulanjan is; JARVIS_CITY overrides

# Known cities -> (display name, country, latitude, longitude).
# Skipping geocoding removes one whole round-trip (and one whole
# failure point) for the places Dulanjan actually asks about.
KNOWN_CITIES = {
    "dubai": ("Dubai", "United Arab Emirates", 25.276987, 55.296249),
    "abu dhabi": ("Abu Dhabi", "United Arab Emirates",
                  24.453884, 54.377344),
    "sharjah": ("Sharjah", "United Arab Emirates",
                25.346255, 55.420931),
    "ajman": ("Ajman", "United Arab Emirates", 25.405216, 55.513643),
    "ras al khaimah": ("Ras Al Khaimah", "United Arab Emirates",
                       25.789531, 55.943202),
    "fujairah": ("Fujairah", "United Arab Emirates",
                 25.128807, 56.326483),
    "al ain": ("Al Ain", "United Arab Emirates", 24.207500, 55.744722),
    "colombo": ("Colombo", "Sri Lanka", 6.927079, 79.861244),
    "galle": ("Galle", "Sri Lanka", 6.053519, 80.220978),
    "kandy": ("Kandy", "Sri Lanka", 7.290572, 80.633728),
    "nuwara eliya": ("Nuwara Eliya", "Sri Lanka", 6.949722, 80.789117),
    "negombo": ("Negombo", "Sri Lanka", 7.208348, 79.835831),
    "jaffna": ("Jaffna", "Sri Lanka", 9.661498, 80.025546),
    "kurunegala": ("Kurunegala", "Sri Lanka", 7.486303, 80.364719),
    "anuradhapura": ("Anuradhapura", "Sri Lanka", 8.311400, 80.403700),
    "matara": ("Matara", "Sri Lanka", 5.954890, 80.555000),
    "trincomalee": ("Trincomalee", "Sri Lanka", 8.587400, 81.215200),
}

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

# Last failure detail, for diagnose ("weather: last error ...").
_last_error = ""


def enabled():
    """Weather is on unless JARVIS_SEARCH=off (or 0/no/false)."""
    return os.environ.get("JARVIS_SEARCH", "on").strip().lower() \
        not in ("off", "0", "no", "false")


def default_city():
    return os.environ.get("JARVIS_CITY", "").strip() or DEFAULT_CITY


def last_error():
    """Per-source reason the last lookup failed ("" if none)."""
    return _last_error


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


def _forecast(latitude, longitude, days=1):
    url = "https://api.open-meteo.com/v1/forecast?" + \
        urllib.parse.urlencode({
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,"
                       "apparent_temperature,is_day,weather_code,"
                       "wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,"
                     "temperature_2m_min,apparent_temperature_max,"
                     "apparent_temperature_min,"
                     "precipitation_probability_max,"
                     "wind_speed_10m_max",
            "timezone": "auto",
            "forecast_days": str(days),
        })
    return _fetch_json(url)


def _first(values):
    if isinstance(values, list) and values:
        return values[0]
    return None


def _at(values, index):
    if isinstance(values, list) and len(values) > index:
        return values[index]
    return None


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _error_text(source, exc):
    """Short, safe one-line reason: 'Open-Meteo: URLError ...'."""
    text = "%s: %s %s" % (source, type(exc).__name__, exc)
    return " ".join(text.split())[:160]


def _open_meteo(city, tomorrow=False):
    """Open-Meteo result dict; raises on any failure.

    tomorrow=True reads daily index 1 (heta forecast) instead
    of presenting today's weather as tomorrow's.
    """
    known = KNOWN_CITIES.get(city.strip().lower())
    if known:
        name, country, latitude, longitude = known
    else:
        place = _geocode(city)
        if not place:
            raise LookupError("city not found: %s" % city)
        name = place.get("name") or city
        country = place.get("country") or ""
        latitude = place["latitude"]
        longitude = place["longitude"]
    data = _forecast(latitude, longitude,
                     days=2 if tomorrow else 1)
    current = data.get("current") or {}
    daily = data.get("daily") or {}
    index = 1 if tomorrow else 0
    high = _at(daily.get("temperature_2m_max"), index)
    if tomorrow:
        if high is None:
            raise LookupError("no tomorrow forecast in reply")
        code = _at(daily.get("weather_code"), index)
        return {
            "city": name,
            "country": country,
            "day": "tomorrow",
            "date": _at(daily.get("time"), index),
            "temperature_c": high,
            "feels_like_c": _at(
                daily.get("apparent_temperature_max"), index),
            "humidity_percent": None,
            "wind_kmh": _at(daily.get("wind_speed_10m_max"),
                            index),
            "condition": _CONDITIONS.get(code, "unknown"),
            "weather_code": code,
            "high_c": high,
            "low_c": _at(daily.get("temperature_2m_min"), index),
            "rain_chance_percent": _at(
                daily.get("precipitation_probability_max"), index),
            "source": "Open-Meteo",
        }
    if current.get("temperature_2m") is None:
        raise LookupError("no current temperature in reply")
    code = current.get("weather_code")
    return {
        "city": name,
        "country": country,
        "day": "today",
        "date": _at(daily.get("time"), 0),
        "temperature_c": current.get("temperature_2m"),
        "feels_like_c": current.get("apparent_temperature"),
        "humidity_percent": current.get("relative_humidity_2m"),
        "wind_kmh": current.get("wind_speed_10m"),
        "condition": _CONDITIONS.get(code, "unknown"),
        "weather_code": code,
        "high_c": high,
        "low_c": _first(daily.get("temperature_2m_min")),
        "rain_chance_percent": _first(
            daily.get("precipitation_probability_max")),
        "source": "Open-Meteo",
    }


def _wttr(city, tomorrow=False):
    """wttr.in format=j1 result dict; raises on any failure.

    tomorrow=True reads weather[1] (heta), not weather[0].
    """
    url = "https://wttr.in/%s?format=j1" % urllib.parse.quote(city)
    data = _fetch_json(url)
    current_list = data.get("current_condition") or []
    if not current_list:
        raise LookupError("no current condition in reply")
    current = current_list[0]
    temperature = _num(current.get("temp_C"))
    if temperature is None:
        raise LookupError("no current temperature in reply")
    area = _first(data.get("nearest_area")) or {}
    name = (_first(area.get("areaName")) or {}).get("value") or city
    country = (_first(area.get("country")) or {}).get("value") or ""
    # Known city: keep Dulanjan's place name exactly ("Galle"),
    # never wttr.in's nearest-area variant of it.
    known = KNOWN_CITIES.get(city.strip().lower())
    if known:
        name, country = known[0], known[1]
    days = data.get("weather") or []
    today = _at(days, 1 if tomorrow else 0) or {}
    if tomorrow and not today:
        raise LookupError("no tomorrow forecast in reply")
    rain_chance = None
    for hour in today.get("hourly") or []:
        chance = _num(hour.get("chanceofrain"))
        if chance is not None and (rain_chance is None
                                   or chance > rain_chance):
            rain_chance = chance
    description = (_first(current.get("weatherDesc")) or {}) \
        .get("value", "").strip().lower()
    if tomorrow:
        hourly = today.get("hourly") or []
        midday = _at(hourly, len(hourly) // 2) or {}
        description = (_first(midday.get("weatherDesc")) or {}) \
            .get("value", "").strip().lower() or description
        temperature = _num(today.get("maxtempC"))
        if temperature is None:
            raise LookupError("no tomorrow forecast in reply")
    return {
        "city": name,
        "country": country,
        "day": "tomorrow" if tomorrow else "today",
        "date": today.get("date"),
        "temperature_c": temperature,
        "feels_like_c": None if tomorrow else _num(
            current.get("FeelsLikeC")),
        "humidity_percent": None if tomorrow else _num(
            current.get("humidity")),
        "wind_kmh": None if tomorrow else _num(
            current.get("windspeedKmph")),
        "condition": description or "unknown",
        "weather_code": _num(current.get("weatherCode")),
        "high_c": _num(today.get("maxtempC")),
        "low_c": _num(today.get("mintempC")),
        "rain_chance_percent": rain_chance,
        "source": "wttr.in",
    }


def get_weather_detailed(city=None, tomorrow=False):
    """(result_dict_or_None, error_detail) for `city`.

    Tries Open-Meteo first, then wttr.in. On success the detail
    is "" (or notes the first source failed, for diagnose). On
    failure the detail names each source and why it failed, e.g.
    "Open-Meteo: URLError <urlopen error timed out>; wttr.in: ..."
    so a live failure can be diagnosed from the reply itself.
    """
    global _last_error
    if not enabled():
        _last_error = "weather disabled (JARVIS_SEARCH=off)"
        return None, _last_error
    city = (city or "").strip() or default_city()
    errors = []
    for source, fetch in (("Open-Meteo", _open_meteo),
                          ("wttr.in", _wttr)):
        try:
            result = fetch(city, tomorrow=tomorrow)
        except Exception as exc:  # offline/timeout/blocked/bad JSON
            errors.append(_error_text(source, exc))
            continue
        _last_error = "; ".join(errors)
        return result, _last_error
    _last_error = "; ".join(errors)
    return None, _last_error


def get_weather(city=None, tomorrow=False):
    """Current weather for `city` (default Dubai) or None.

    Returns a plain dict the tool layer / local reply can format:
    city, country, temperature_c, feels_like_c, humidity_percent,
    wind_kmh, condition, high_c, low_c, rain_chance_percent,
    source. Unknown city / offline / bad reply -> None; use
    get_weather_detailed() when the failure reason matters.
    """
    result, _detail = get_weather_detailed(
        city, tomorrow=tomorrow)
    return result
