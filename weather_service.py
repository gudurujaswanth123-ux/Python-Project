from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Any, Dict, List, Tuple

import requests


OPENWEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5"
WEATHERAPI_BASE_URL = "https://api.weatherapi.com/v1"


class WeatherServiceError(Exception):
    pass


def _request(endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
    try:
        response = requests.get(endpoint, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        raise WeatherServiceError(f"Network error contacting weather service: {exc}") from exc

    # For OpenWeatherMap, errors come via 'cod' != 200. WeatherAPI uses HTTP codes.
    cod = data.get("cod")
    if cod is not None and str(cod) != "200":
        message = data.get("message", "Unknown error from weather service")
        raise WeatherServiceError(f"Weather service error: {message}")

    return data


def _owm_current(city: str, api_key: str) -> Dict[str, Any]:
    endpoint = f"{OPENWEATHER_BASE_URL}/weather"
    params = {
        "q": city,
        "appid": api_key,
        "units": "metric",
    }
    data = _request(endpoint, params)

    # Normalize relevant fields
    main = data.get("main", {})
    weather_list = data.get("weather", [])
    wind = data.get("wind", {})
    sys = data.get("sys", {})
    weather = weather_list[0] if weather_list else {}

    return {
        "city": data.get("name", city),
        "country": sys.get("country", ""),
        "temperature": round(main.get("temp", 0)),
        "description": weather.get("description", "").title(),
        "icon_url": f"https://openweathermap.org/img/wn/{weather.get('icon', '01d')}@2x.png",
        "humidity": main.get("humidity"),
        "wind_speed": wind.get("speed"),
        "feels_like": round(main.get("feels_like", 0)),
    }


def _owm_forecast(city: str, api_key: str) -> List[Dict[str, Any]]:
    endpoint = f"{OPENWEATHER_BASE_URL}/forecast"
    params = {
        "q": city,
        "appid": api_key,
        "units": "metric",
    }
    data = _request(endpoint, params)

    # Group 3-hourly forecasts by date
    by_date: Dict[dt.date, List[Dict[str, Any]]] = defaultdict(list)
    for item in data.get("list", []):
        ts = item.get("dt", 0)
        date = dt.datetime.utcfromtimestamp(ts).date()
        by_date[date].append(item)

    # Create up to 5 daily summaries starting from today
    days: List[Dict[str, Any]] = []
    for date in sorted(by_date.keys())[:5]:
        items = by_date[date]
        temps = [entry.get("main", {}).get("temp", 0) for entry in items]
        min_temp = round(min(temps)) if temps else None
        max_temp = round(max(temps)) if temps else None

        # Pick the entry closest to 12:00 for description/icon; fallback to first
        def hour_distance(entry: Dict[str, Any]) -> int:
            timestamp = entry.get("dt", 0)
            hour = dt.datetime.utcfromtimestamp(timestamp).hour
            return abs(hour - 12)

        representative = sorted(items, key=hour_distance)[0] if items else {}
        weather_list = representative.get("weather", [])
        weather = weather_list[0] if weather_list else {}

        days.append(
            {
                "date": date,
                "weekday": date.strftime("%a"),
                "min": min_temp,
                "max": max_temp,
                "description": weather.get("description", "").title(),
                "icon_url": f"https://openweathermap.org/img/wn/{weather.get('icon', '01d')}@2x.png",
            }
        )

    return days


def _wap_current(city: str, api_key: str) -> Dict[str, Any]:
    # WeatherAPI current weather endpoint
    endpoint = f"{WEATHERAPI_BASE_URL}/current.json"
    params = {
        "key": api_key,
        "q": city,
        "aqi": "no",
    }
    data = _request(endpoint, params)

    location = data.get("location", {})
    current = data.get("current", {})
    condition = current.get("condition", {})

    # WeatherAPI returns temp_c, wind_kph
    wind_speed_ms = None
    if isinstance(current.get("wind_kph"), (int, float)):
        wind_speed_ms = round((current["wind_kph"] / 3.6), 2)

    return {
        "city": location.get("name", city),
        "country": location.get("country", ""),
        "temperature": round(current.get("temp_c", 0)),
        "description": (condition.get("text") or "").title(),
        "icon_url": condition.get("icon"),  # already a URL path (may be //cdn)
        "humidity": current.get("humidity"),
        "wind_speed": wind_speed_ms,
        "feels_like": round(current.get("feelslike_c", 0)),
    }


def _wap_forecast(city: str, api_key: str) -> List[Dict[str, Any]]:
    # WeatherAPI forecast endpoint: up to 10 days; we'll request 5
    endpoint = f"{WEATHERAPI_BASE_URL}/forecast.json"
    params = {
        "key": api_key,
        "q": city,
        "days": 5,
        "aqi": "no",
        "alerts": "no",
    }
    data = _request(endpoint, params)

    forecast_days: List[Dict[str, Any]] = []
    for day in data.get("forecast", {}).get("forecastday", []):
        date_str = day.get("date")
        try:
            date_obj = dt.datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else None
        except ValueError:
            date_obj = None
        day_info = day.get("day", {})
        condition = day_info.get("condition", {})
        forecast_days.append(
            {
                "date": date_obj,
                "weekday": date_obj.strftime("%a") if date_obj else "",
                "min": round(day_info.get("mintemp_c", 0)),
                "max": round(day_info.get("maxtemp_c", 0)),
                "description": (condition.get("text") or "").title(),
                "icon_url": condition.get("icon"),
            }
        )

    return forecast_days


def get_current_weather(city: str, api_key: str, provider: str = "openweathermap") -> Dict[str, Any]:
    if provider == "weatherapi":
        return _wap_current(city, api_key)
    return _owm_current(city, api_key)


def get_five_day_forecast(city: str, api_key: str, provider: str = "openweathermap") -> List[Dict[str, Any]]:
    if provider == "weatherapi":
        return _wap_forecast(city, api_key)
    return _owm_forecast(city, api_key)


