import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_key: str
    provider: str  # "openweathermap" or "weatherapi"


def get_settings() -> Settings:
    weatherapi_key = os.environ.get("WEATHERAPI_KEY", "").strip()
    if weatherapi_key:
        return Settings(api_key=weatherapi_key, provider="weatherapi")

    owm_key = os.environ.get("OWM_API_KEY", "").strip()
    if owm_key:
        return Settings(api_key=owm_key, provider="openweathermap")

    raise RuntimeError(
        "Missing API key. Set WEATHERAPI_KEY (preferred) or OWM_API_KEY, or create a .env file."
    )


