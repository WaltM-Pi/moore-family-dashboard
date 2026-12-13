import requests
import time
from threading import Lock

weather_cache = None
last_update = 0
cache_duration = 600
weather_lock = Lock()


def get_weather():
    global weather_cache, last_update

    with weather_lock:
        current_time = time.monotonic()

        if (
            weather_cache is not None
            and current_time - last_update < cache_duration
        ):
            return weather_cache

        url = "https://api.open-meteo.com/v1/forecast"

        params = {
            "latitude": 34.00,
            "longitude": -81.03,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,pressure_msl,wind_speed_10m",
            "temperature_unit": "fahrenheit",
            "wind_speed_unit": "mph",
            "timezone": "America/New_York"
        }

        try:
            response = requests.get(
                url,
                params=params,
                timeout=10
            )

            response.raise_for_status()
            data = response.json()

            weather_cache = data["current"]
            last_update = time.monotonic()

            print("Weather updated successfully.")

            return weather_cache

        except (requests.RequestException, ValueError, KeyError) as error:
            print(f"Weather update failed: {error}")

            if weather_cache is not None:
                return weather_cache

            return {
                "temperature_2m": "--",
                "relative_humidity_2m": "--",
                "apparent_temperature": "--",
                "pressure_msl": "--",
                "wind_speed_10m": "--"
            }


if __name__ == "__main__":
    print(get_weather())
