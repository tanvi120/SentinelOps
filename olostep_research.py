
import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OLOSTEP_API_KEY")

url = "https://api.olostep.com/v1/scrapes"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

payload = {
    "url_to_scrape": "https://httpd.apache.org/docs/2.4/mod/core.html",
    "formats": ["markdown"]
}

print("SentinelOps: Fetching server troubleshooting documentation...")

try:
    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=180
    )

    print("HTTP Status:", response.status_code)

    if response.ok:
        data = response.json()
        result = data.get("result", {})
        content = result.get("markdown_content", "")

        if content:
            with open("research_data.txt", "w", encoding="utf-8") as file:
                file.write(content)

            print("SUCCESS: Documentation retrieved!")
            print("Saved to research_data.txt")
            print("Characters retrieved:", len(content))
        else:
            print("No documentation content returned.")

    else:
        print("API Error:", response.text[:1000])

except requests.RequestException as error:
    print("Connection Error:", error)
