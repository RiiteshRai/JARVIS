import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
key = os.getenv("GEMINI_API_KEY")
model = os.getenv("LLM_MODEL")
print("Key loaded:", bool(key))
print("Model:", model)

client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=30_000))

print("Sending...")
start = time.time()
try:
    response = client.models.generate_content(
        model=model,
        contents="Explain what a thread is in two sentences.",
    )
    print(response.text)
except Exception as e:
    print("Error:", type(e).__name__, e)
print(f"Took {time.time() - start:.1f}s")