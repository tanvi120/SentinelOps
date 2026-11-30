
import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("ERROR: Gemini API key not found!")
    raise SystemExit

url = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/models/gemini-3.8-flash:generateContent"
)

headers = {
    "x-goog-api-key": api_key,
    "Content-Type": "application/json"
}

payload = {
    "contents": [
        {
            "parts": [
                {
                    "text": "Explain what a server failure is in 3 simple sentences."
                }
            ]
        }
    ],
    "generationConfig": {
        "temperature": 0.2,
        "maxOutputTokens": 150
    }
}

for attempt in range(1, 4):

    print(f"\nConnecting to Gemini... Attempt {attempt}/3")

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=(10, 120)
        )

        print("HTTP Status:", response.status_code)

        if response.ok:
            data = response.json()
            answer = data["candidates"][0]["content"]["parts"][0]["text"]

            print("\nSUCCESS: Gemini AI connected!")
            print("\nGemini Response:")
            print(answer)
            break

        elif response.status_code == 503:
            if attempt < 3:
                wait_time = 2 ** attempt
                print(f"Model overloaded. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print("Gemini is still overloaded. Try again later.")

        else:
            print("API Error:")
            print(response.text[:1000])
            break

    except requests.RequestException as error:
        print("Connection Error:", error)
        break
