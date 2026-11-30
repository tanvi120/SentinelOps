
import os
import requests
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()

api_key = os.getenv("OLOSTEP_API_KEY")

if not api_key:
    print("ERROR: API key not found in .env")
    raise SystemExit

# Test Olostep API
url = "https://api.olostep.com/v1/scrapes"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

payload = {
    "url_to_scrape": "https://example.com",
    "formats": ["markdown"]
}

print("Connecting to Olostep...")

response = requests.post(
    url,
    headers=headers,
    json=payload,
    timeout=60
)

print("HTTP Status:", response.status_code)

if response.ok:
    data = response.json()

    print("SUCCESS: Olostep API connected!")
    print("Credits consumed:", data.get("credits_consumed", "Not reported"))

    result = data.get("result", {})
    print("Website content:")
    print((result.get("markdown_content") or "")[:300])

else:
    print("API Error:")
    print(response.text[:1000])
