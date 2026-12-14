
import os
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

api_key = os.getenv("GEMINI_API_KEY")
model = "gemini-flash-lite-latest"

url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

headers = {
    "Content-Type": "application/json",
    "x-goog-api-key": api_key
}

payload = {
    "contents": [{
        "parts": [{
            "text": "Reply with only the word: SUCCESS"
        }]
    }]
}

try:
    print("Testing Gemini text generation...", flush=True)
    start = time.time()

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=(15, 120)
    )

    print("HTTP STATUS:", response.status_code)
    print("TIME TAKEN:", round(time.time() - start, 2), "seconds")

    if response.ok:
        data = response.json()
        print("AI RESPONSE:")
        print(data["candidates"][0]["content"]["parts"][0]["text"])
    else:
        print("API ERROR:")
        print(response.text[:2000])

except requests.exceptions.Timeout:
    print("REQUEST TIMED OUT after waiting.")

except requests.exceptions.RequestException as e:
    print("NETWORK ERROR:", type(e).__name__, str(e))

except Exception as e:
    print("ERROR:", type(e).__name__, str(e))
