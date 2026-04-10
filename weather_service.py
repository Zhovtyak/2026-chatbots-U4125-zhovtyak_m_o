from __future__ import annotations

import json
import logging
import re
from typing import Any

import requests


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 10
logger = logging.getLogger(__name__)


class WeatherServiceError(Exception):
    """Controlled error for weather API failures."""


WEATHER_CODE_DESCRIPTIONS = {
    0: "ясно",
    1: "в основном ясно",
    2: "переменная облачность",
    3: "пасмурно",
    45: "туман",
    48: "туман с инеем",
    51: "слабая морось",
    53: "умеренная морось",
    55: "сильная морось",
    56: "слабая ледяная морось",
    57: "сильная ледяная морось",
    61: "слабый дождь",
    63: "умеренный дождь",
    65: "сильный дождь",
    66: "слабый ледяной дождь",
    67: "сильный ледяной дождь",
    71: "слабый снег",
    73: "умеренный снег",
    75: "сильный снег",
    77: "снежные зерна",
    80: "слабые ливни",
    81: "умеренные ливни",
    82: "сильные ливни",
    85: "слабый снегопад",
    86: "сильный снегопад",
    95: "гроза",
    96: "гроза с небольшим градом",
    99: "гроза с сильным градом",
}


def _city_query_variants(city: str) -> list[str]:
    variants = [city]
    lowered = city.lower()

    if len(city) > 3 and lowered.endswith("е"):
        variants.append(city[:-1])
        variants.append(f"{city[:-1]}а")

    if len(city) > 3 and lowered.endswith("у"):
        variants.append(city[:-1])
        variants.append(f"{city[:-1]}а")

    if len(city) > 4 and lowered.endswith("ии"):
        variants.append(city[:-1])

    unique_variants: list[str] = []
    for value in variants:
        cleaned = value.strip()
        if cleaned and cleaned not in unique_variants:
            unique_variants.append(cleaned)
    return unique_variants


def _log_json_response(source: str, payload: dict[str, Any]) -> None:
    logger.info(
        "%s JSON response: %s",
        source,
        json.dumps(payload, ensure_ascii=False),
    )


def detect_weather_intent(text: str) -> bool:
    normalized = text.lower().strip()
    if not normalized:
        return False

    keywords = ("погод", "прогноз", "weather")
    return any(keyword in normalized for keyword in keywords)


def extract_city(text: str) -> str | None:
    cleaned_text = text.strip()
    if not cleaned_text:
        return None

    patterns = [
        r"(?i)\b(?:погода|погоде|прогноз)\b.*?\b(?:в|для)\s+([a-zA-Zа-яА-ЯёЁ\-\s]+)$",
        r"(?i)^\s*(?:погода|прогноз)\s+([a-zA-Zа-яА-ЯёЁ\-\s]+)$",
    ]

    city: str | None = None
    for pattern in patterns:
        match = re.search(pattern, cleaned_text)
        if match:
            city = match.group(1)
            break

    if city is None and detect_weather_intent(cleaned_text):
        fallback_match = re.search(r"(?i)\bв\s+([a-zA-Zа-яА-ЯёЁ\-\s]+)$", cleaned_text)
        if fallback_match:
            city = fallback_match.group(1)

    if not city:
        return None

    city = re.sub(r"[\s\.,!?;:]+$", "", city).strip()
    return city if len(city) >= 2 else None


def get_coordinates(city: str) -> dict[str, Any] | None:
    top_result: dict[str, Any] | None = None
    for city_query in _city_query_variants(city):
        params = {
            "name": city_query,
            "count": 1,
            "language": "ru",
            "format": "json",
        }

        try:
            response = requests.get(GEOCODING_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise WeatherServiceError(
                "Не удалось получить данные о городе. Попробуйте позже."
            ) from exc

        payload = response.json()
        _log_json_response("Open-Meteo Geocoding", payload)
        results = payload.get("results") or []
        if results:
            top_result = results[0]
            break

    if top_result is None:
        return None

    city_name = top_result.get("name")
    country = top_result.get("country")

    display_name = city_name or city
    if country and country.lower() not in display_name.lower():
        display_name = f"{display_name}, {country}"

    return {
        "city_name": display_name,
        "latitude": top_result.get("latitude"),
        "longitude": top_result.get("longitude"),
    }


def get_weather(latitude: float, longitude: float) -> dict[str, Any]:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current_weather": "true",
        "daily": "temperature_2m_max,temperature_2m_min,weathercode",
        "forecast_days": 1,
        "timezone": "auto",
    }

    try:
        response = requests.get(WEATHER_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise WeatherServiceError(
            "Сервис погоды временно недоступен. Попробуйте позже."
        ) from exc

    payload = response.json()
    _log_json_response("Open-Meteo Weather", payload)
    if "current_weather" not in payload:
        raise WeatherServiceError("Не удалось обработать ответ сервиса погоды.")

    return payload


def weather_code_to_text(code: int | None) -> str:
    if code is None:
        return "без уточнения"
    return WEATHER_CODE_DESCRIPTIONS.get(code, "без уточнения")


def format_weather_response(city_name: str, weather_data: dict[str, Any]) -> str:
    current = weather_data.get("current_weather", {})
    current_temp = current.get("temperature")
    current_code = current.get("weathercode")

    if current_temp is None:
        raise WeatherServiceError("В ответе погоды нет текущей температуры.")

    current_temp_rounded = round(float(current_temp))
    current_description = weather_code_to_text(current_code)

    daily = weather_data.get("daily", {})
    min_values = daily.get("temperature_2m_min") or []
    max_values = daily.get("temperature_2m_max") or []
    daily_codes = daily.get("weathercode") or []

    if min_values and max_values:
        min_temp = round(float(min_values[0]))
        max_temp = round(float(max_values[0]))
        daily_description = weather_code_to_text(daily_codes[0] if daily_codes else None)
        return (
            f"Погода в городе {city_name}: сейчас {current_temp_rounded}°C, {current_description}. "
            f"Сегодня: {daily_description}, от {min_temp}°C до {max_temp}°C."
        )

    return f"Погода в городе {city_name}: сейчас {current_temp_rounded}°C, {current_description}."
