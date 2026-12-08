from google import genai
from google.genai import types
from jarvis import config

class LLMClient:
    def __init__(self):
        self.client = genai.Client(api_key=config.GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30_000))
        self.model = config.LLM_MODEL

    def ask(self,question):
        response = self.client.models.generate_content(model = self.model,contents = question)
        return response.text or "(The model returned an empty answer.)"