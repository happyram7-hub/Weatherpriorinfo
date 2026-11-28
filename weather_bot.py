#!/usr/bin/env python3
"""Daily weather advisory -> Telegram.

Source : Open-Meteo (free, no API key)
Sends  : tomorrow's forecast + advance advice (umbrella, sunscreen, water...)
Config : environment variables LAT, LON, PLACE, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
"""
import json
import os
import time
import urllib.parse
import urllib.request

LAT = os.environ["LAT"]
LON = os.environ["LON"]
PLACE = os.environ.get("PLACE", "Your town")
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
# One or more recipients, comma-separated. Each can be a user ID (123456789),
# a group ID (-1001234567890) or a channel (@my_weather_channel).
CHAT_IDS = [c.strip() for c in os.environ["TELEGRAM_CHAT_IDS"].split(",") if c.strip()]

WMO = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    80: "Rain showers", 81: "Rain showers", 82: "Violent rain showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail",
}

DAILY = [
    "weather_code", "temperature_2m_max", "temperature_2m_min",
    "apparent_temperature_max", "precipitation_probability_max",
    "precipitation_sum", "uv_index_max",
]


def get_forecast():
    params = {
        "latitude": LAT,
        "longitude": LON,
        "daily": ",".join(DAILY),
        "timezone": "Asia/Kolkata",
        "forecast_days": 2,
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)["daily"]


def build_message(d):
    i = 1  # index 1 = tomorrow (we send in the evening, so this is the advance notice)
    date = d["time"][i]
    code = d["weather_code"][i]
    tmax = d["temperature_2m_max"][i]
    tmin = d["temperature_2m_min"][i]
    feels = d["apparent_temperature_max"][i]
    rain_p = d["precipitation_probability_max"][i] or 0
    rain_mm = d["precipitation_sum"][i] or 0
    uv = d["uv_index_max"][i] or 0

    advice = []

    # Rain
    if code in (95, 96, 99):
        advice.append("⛈️ Thunderstorm likely - avoid open areas and keep phone charged.")
    if rain_mm >= 15 or rain_p >= 80:
        advice.append("☔ Heavy rain expected - carry an umbrella/raincoat, leave early.")
    elif rain_p >= 40:
        advice.append("☂️ Chance of rain - take an umbrella.")

    # Heat
    if feels >= 38:
        advice.append("🥵 Very hot - avoid midday sun, drink water every hour, wear light cotton.")
    elif feels >= 33:
        advice.append("💧 Hot day - keep a water bottle with you and drink regularly.")

    # UV
    if uv >= 8:
        advice.append("🧴 Very high UV - apply sunscreen, wear a cap/sunglasses.")
    elif uv >= 6:
        advice.append("🧴 High UV - apply sunscreen before going out.")

    # Cold
    if tmin <= 18:
        advice.append("🧥 Cool morning - keep a light jacket.")

    if not advice:
        advice.append("✅ Comfortable weather - no special precautions needed.")

    return (
        f"🌤️ Weather for tomorrow ({date}) - {PLACE}\n"
        f"{WMO.get(code, 'Mixed conditions')}\n"
        f"🌡️ {tmin:.0f}°C to {tmax:.0f}°C (feels up to {feels:.0f}°C)\n"
        f"🌧️ Rain chance: {rain_p:.0f}% ({rain_mm:.1f} mm)\n"
        f"☀️ UV index: {uv:.0f}\n\n"
        + "\n".join(advice)
        + "\n\nSource: Open-Meteo forecast"
    )


def send_telegram(chat_id, text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30) as resp:
        resp.read()


if __name__ == "__main__":
    message = build_message(get_forecast())
    sent, failed = 0, []
    for chat_id in CHAT_IDS:
        try:
            send_telegram(chat_id, message)
            sent += 1
        except Exception as e:  # e.g. user never pressed Start, or blocked the bot
            failed.append(f"{chat_id} ({e})")
        time.sleep(0.1)  # stay well under Telegram's rate limit
    print(f"Sent to {sent} of {len(CHAT_IDS)} recipients.")
    for f in failed:
        print("FAILED:", f)
    if failed and sent == 0:
        raise SystemExit(1)
