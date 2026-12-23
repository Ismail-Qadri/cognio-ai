"""Weather from Open-Meteo, which is free for non-commercial use and needs no key."""

import httpx2
from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError

PLACES_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class WeatherInput(BaseModel):
    city: str = Field(min_length=2, max_length=80, description='A city name, such as "Pune"')


def describe(code: int) -> str:
    """Weather codes follow an international standard (WMO 4677)."""
    for highest, words in (
        (0, "clear"),
        (3, "partly cloudy"),
        (48, "foggy"),
        (57, "drizzle"),
        (67, "rain"),
        (77, "snow"),
        (82, "rain showers"),
        (86, "snow showers"),
    ):
        if code <= highest:
            return words
    return "thunderstorm"


def weather_tool(client: httpx2.AsyncClient) -> Tool[WeatherInput]:
    async def get(url: str, params: dict) -> dict:
        for attempt in range(2):  # A free service is sometimes slow, so try twice.
            try:
                response = await client.get(url, params=params, timeout=5)
                response.raise_for_status()
                return response.json()
            except httpx2.HTTPError as error:
                if attempt == 1:
                    raise ToolError("The weather service isn't responding.") from error
        raise AssertionError("unreachable")

    async def run(request: WeatherInput) -> str:
        # The service finds "Mumbai" but not "Mumbai, India", so use the rest to choose a match.
        city, *hints = [part.strip() for part in request.city.split(",")]
        places = (await get(PLACES_URL, {"name": city, "count": 10})).get("results")
        if not places:
            raise ToolError(f'No place called "{request.city}" was found. Check the spelling.')
        wanted = {hint.casefold() for hint in hints}
        place = max(  # On a tie, max() keeps the first, which is the best-known place.
            places,
            key=lambda one: sum(
                str(one.get(field, "")).casefold() in wanted for field in ("admin1", "country")
            ),
        )
        forecast = await get(
            FORECAST_URL,
            {
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 5,
            },
        )
        now, daily = forecast["current"], forecast["daily"]
        current = f"{now['temperature_2m']} °C, {describe(now['weather_code'])}"
        lines = [
            f"{place['name']}, {place.get('country', 'unknown country')}",
            f"Now ({now['time']} local time): {current}",
        ]
        for i, day in enumerate(daily["time"]):
            lines.append(
                f"{day}: {daily['temperature_2m_min'][i]} to {daily['temperature_2m_max'][i]} °C, "
                f"{describe(daily['weather_code'][i])}, "
                f"{daily['precipitation_probability_max'][i]}% chance of rain"
            )
        lines.append("Weather data by Open-Meteo.com")
        return "\n".join(lines)

    return Tool(
        name="get_weather",
        description="Get the current weather and a 5-day forecast for one city.",
        input=WeatherInput,
        run=run,
        label=lambda request: f"Check the weather in {request.city}",
    )
