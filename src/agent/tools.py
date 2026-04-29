# agent/tools.py

import os
import json
import platform
from datetime import datetime
from langchain_core.tools import tool
from dotenv import load_dotenv
import requests
from duckduckgo_search import DDGS

# Load environment variables from .env file
load_dotenv()

# ----------------------------------------------------------------------
# Existing Tools
# ----------------------------------------------------------------------

@tool
def get_current_time(format: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Returns the current date and time. Use this tool when the user asks for the time, date, or current timestamp.
    You can optionally specify a format string (default: YYYY-MM-DD HH:MM:SS).
    """
    now = datetime.now()
    return now.strftime(format)

@tool
def get_system_info() -> str:
    """Returns basic system information like OS, machine, and processor."""
    return f"System: {platform.system()} {platform.release()}\nMachine: {platform.machine()}\nProcessor: {platform.processor()}"

# ----------------------------------------------------------------------
# Web Search Tool (DuckDuckGo) – Enhanced
# ----------------------------------------------------------------------

@tool
def web_search(query: str) -> str:
    """
    Search the web for up-to-date information on a given query.
    Use this tool when you need current information that may not be in your training data,
    such as recent news, current events, or specific facts.
    """
    try:
        # Use a realistic User-Agent to avoid blocking
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        with DDGS(headers=headers) as ddgs:
            results = list(ddgs.text(query, max_results=5))
        
        # If no results, try a simplified query (remove "current" etc.)
        if not results:
            simplified = query.replace("current", "").replace("latest", "").strip()
            if simplified and simplified != query:
                with DDGS(headers=headers) as ddgs:
                    results = list(ddgs.text(simplified, max_results=5))
        
        if not results:
            return "No results found. This could be due to network issues or the search engine blocking the request. Try a different query."
        
        # Format the results
        formatted = "\n\n".join(
            f"Title: {r.get('title', 'N/A')}\nLink: {r.get('href', 'N/A')}\nSnippet: {r.get('body', 'N/A')}"
            for r in results
        )
        return f"Search results for '{query}':\n\n{formatted}"
    except Exception as e:
        return f"Web search failed: {str(e)}. Check your internet connection and the duckduckgo-search library installation."

# ----------------------------------------------------------------------
# Weather Tool (OpenWeatherMap) – Enhanced error handling
# ----------------------------------------------------------------------

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

@tool
def get_weather(city: str) -> str:
    """
    Get current weather for a specified city.
    Use this tool when the user asks about the weather, temperature, or conditions in a location.
    """
    if not OPENWEATHER_API_KEY:
        return "Weather API key not configured. Please set OPENWEATHER_API_KEY in the .env file and ensure it is valid. You can get a free key at https://openweathermap.org/api"
    
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_API_KEY}&units=metric"
    try:
        response = requests.get(url)
        data = response.json()
        
        if response.status_code == 401:
            return "Invalid API key. Please check that your OpenWeatherMap API key is correct and activated. New keys may take a few hours to activate."
        elif response.status_code != 200:
            return f"Weather error: {data.get('message', 'Unknown error')}. Status code: {response.status_code}"
        
        # Extract relevant info
        weather_desc = data['weather'][0]['description']
        temp = data['main']['temp']
        feels_like = data['main']['feels_like']
        humidity = data['main']['humidity']
        wind_speed = data['wind']['speed']
        
        return (f"Weather in {city}: {weather_desc}, "
                f"Temperature: {temp}°C (feels like {feels_like}°C), "
                f"Humidity: {humidity}%, Wind: {wind_speed} m/s")
    except requests.exceptions.RequestException as e:
        return f"Weather request failed due to network error: {str(e)}"
    except Exception as e:
        return f"Weather request failed: {str(e)}"

# ----------------------------------------------------------------------
# Calendar / Reminders Tools (unchanged, they work)
# ----------------------------------------------------------------------

REMINDERS_FILE = os.path.join("data", "reminders.json")

def _load_reminders():
    """Load reminders from JSON file. Returns list of dicts."""
    if not os.path.exists(REMINDERS_FILE):
        return []
    try:
        with open(REMINDERS_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def _save_reminders(reminders):
    """Save reminders list to JSON file."""
    os.makedirs(os.path.dirname(REMINDERS_FILE), exist_ok=True)
    with open(REMINDERS_FILE, "w") as f:
        json.dump(reminders, f, indent=2)

@tool
def add_reminder(description: str, due_time: str = None) -> str:
    """
    Add a reminder. Optionally specify a due time (e.g., 'tomorrow 5pm', 'Monday 9am').
    Use this tool when the user asks you to remember something or set a reminder.
    """
    reminders = _load_reminders()
    new_reminder = {
        "description": description,
        "created": datetime.now().isoformat(),
        "due": due_time if due_time else "not specified"
    }
    reminders.append(new_reminder)
    _save_reminders(reminders)
    due_msg = f" due {due_time}" if due_time else ""
    return f"Reminder added: '{description}'{due_msg}"

@tool
def list_reminders() -> str:
    """
    List all saved reminders.
    Use this tool when the user asks what reminders they have.
    """
    reminders = _load_reminders()
    if not reminders:
        return "No reminders found."
    lines = ["Your reminders:"]
    for idx, r in enumerate(reminders, 1):
        due = f" (due: {r['due']})" if r['due'] != "not specified" else ""
        lines.append(f"{idx}. {r['description']}{due} [added {r['created'][:10]}]")
    return "\n".join(lines)

@tool
def delete_reminder(index: int) -> str:
    """
    Delete a reminder by its number (as shown in list_reminders).
    Use this tool when the user wants to remove a specific reminder.
    """
    reminders = _load_reminders()
    if not reminders:
        return "No reminders to delete."
    if 1 <= index <= len(reminders):
        removed = reminders.pop(index - 1)
        _save_reminders(reminders)
        return f"Deleted reminder: '{removed['description']}'"
    else:
        return f"Invalid index. You have {len(reminders)} reminders. Use list_reminders to see numbers."
    
@tool
def clear_reminders() -> str:
    """Delete all saved reminders. Use this if the user asks to clear all reminders."""
    if os.path.exists(REMINDERS_FILE):
        os.remove(REMINDERS_FILE)
    return "All reminders have been cleared."

# ----------------------------------------------------------------------
# All tools list
# ----------------------------------------------------------------------
all_tools = [
    get_current_time,
    get_system_info,
    web_search,
    get_weather,
    add_reminder,
    list_reminders,
    delete_reminder,
    clear_reminders,
]

tools_list = all_tools
