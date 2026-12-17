import time

from google import genai                     # Google's official library
from google.genai import types               # settings and message parts

from jarvis import config


class LLMClient:
    def __init__(self):
        # Create the connection once and reuse it. timeout is in milliseconds (30 s).
        self.client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=30_000),
        )
        self.model = config.LLM_MODEL

    def ask(self, question, image=None):
        # Blocking call: it waits for the full answer, so run it on a worker thread.
        contents = question
        if image is not None:
            # A "part" is one piece of a message: here the picture first, then the text
            contents = [
                types.Part.from_bytes(data=image, mime_type="image/jpeg"),
                "The attached image is a screenshot of my screen. " + question,
            ]

        for attempt in range(3):                          # attempt is 0, 1, 2
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                )
                return response.text or "(The model returned an empty answer.)"
            except Exception:
                if attempt == 2:                          # last try failed: pass the error up
                    raise
                time.sleep(2 ** attempt)                  # wait 1 s, then 2 s, before retrying
