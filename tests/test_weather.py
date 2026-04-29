import os
from dotenv import load_dotenv
import requests

load_dotenv()
key = os.getenv("OPENWEATHER_API_KEY")
url = f"http://api.openweathermap.org/data/2.5/weather?q=London&appid={key}&units=metric"
r = requests.get(url)
print(r.status_code, r.json())