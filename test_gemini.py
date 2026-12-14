
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

from pathlib import Path
load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not api_key:
    raise ValueError("GEMINI_API_KEY missing in .env")

print("Connecting to Gemini...", flush=True)

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(timeout=90000)
)

try:
    response = client.interactions.create(
        model=model,
        input="Write a short professional greeting for a cybersecurity recruiter."
    )

    print("\nGEMINI CONNECTION SUCCESSFUL!")
    print("\nAI RESPONSE:")
    print(response.output_text)

except Exception as e:
    print("\nGEMINI CONNECTION FAILED")
    print(type(e).__name__, str(e))
