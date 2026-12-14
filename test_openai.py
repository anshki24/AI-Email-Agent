import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
model = os.getenv("OPENAI_MODEL", "gpt-6-luna")

if not api_key:
    raise ValueError("API key missing. Check your .env file.")

client = OpenAI(api_key=api_key)

try:
    response = client.responses.create(
        model=model,
        input="Write a short professional greeting for a cybersecurity job recruiter."
    )

    print("\nOPENAI CONNECTION SUCCESSFUL!")
    print("\nAI RESPONSE:")
    print(response.output_text)

except Exception as e:
    print("\nAPI CONNECTION FAILED")
    print(str(e))