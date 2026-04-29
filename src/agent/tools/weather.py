import os
import requests
from langchain_core.tools import tool
from dotenv import load_dotenv

load_dotenv()  # Load environment variables

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

@tool
def get_weather(city: str) -> str:
    """
    Get current weather for a specified city.
    Use this tool when the user asks about the weather, temperature, or conditions in a location.
    """
    if not OPENWEATHER_API_KEY:
        return ("Weather API key not configured. Please set OPENWEATHER_API_KEY in the .env file "
                "and ensure it is valid. You can get a free key at https://openweathermap.org/api")
    
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_API_KEY}&units=metric"
    try:
        response = requests.get(url)
        data = response.json()
        
        if response.status_code == 401:
            return ("Invalid API key. Please check that your OpenWeatherMap API key is correct "
                    "and activated. New keys may take a few hours to activate.")
        elif response.status_code != 200:
            return f"Weather error: {data.get('message', 'Unknown error')}. Status code: {response.status_code}"
        
        # Extract relevant info
        weather_desc = data['weather'][0]['description']
        temp = data['main']['temp']
        feels_like = data['main']['feels_like']
        humidity = data['main']['humidity']
        wind_speed = data['wind']['speed']
        
        return (f"Weather in {city}: {weather_desc}, "
            f"Temperature: {temp}C (feels like {feels_like}C), "
            f"Humidity: {humidity}%, Wind: {wind_speed} m/s")
    except requests.exceptions.RequestException as e:
        return f"Weather request failed due to network error: {str(e)}"
    except Exception as e:
        return f"Weather request failed: {str(e)}"