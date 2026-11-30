
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("ERROR: Groq API key not found!")
    raise SystemExit

try:
    client = Groq(api_key=api_key)

    print("Connecting to Groq AI...")

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "user",
                "content": "Explain a server failure in 3 simple sentences."
            }
        ]
    )

    print("\nSUCCESS: Groq AI connected!")
    print("\nAI Response:")
    print(response.choices[0].message.content)

except Exception as error:
    print("\nGroq connection failed:")
    print(type(error).__name__)
    print(str(error)[:1000])
