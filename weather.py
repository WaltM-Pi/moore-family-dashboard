import requests

def get_weather():
    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": 34.00,
        "longitude": -81.03,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,pressure_msl,wind_speed_10m",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "timezone": "America/New_York"
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    return data["current"]

if __name__ == "__main__":
    print(get_weather())
