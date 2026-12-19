import time

from google import genai                     # Google's official library
from google.genai import types               # settings and message parts

from jarvis import config

BASE_INSTRUCTIONS = (
    "You are Jarvis, a helpful assistant for a student who studies and codes. "
    "Be clear and concise. When the user asks about code, point to the exact line or idea."
)

# Asked only when a screenshot is attached. The note is stripped before the user sees the reply.
NOTE_RULE = (
    "A screenshot of the user's screen is attached to the latest message. "
    "End your reply with one extra line in exactly this form:\n"
    "<note>one sentence, at most 40 words: what the screen showed, the problem, and the fix or answer</note>"
)

SUMMARY_PROMPT = """You maintain a short running summary of a conversation between a student and an assistant.

Current summary:
{summary}

Older exchanges to fold into the summary:
{transcript}

Write the updated summary. Keep the user's goals, decisions, errors and their fixes, names of files, functions and variables, exact numbers, and any unresolved questions. Drop greetings and repeated explanations. Maximum 150 words. Output only the summary."""


class LLMClient:
    def __init__(self):
        # Create the connection once and reuse it. timeout is in milliseconds (30 s).
        # api_version="v1beta": system instructions are not enabled on v1, which caused a 400 error.
        self.client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version="v1beta", timeout=30_000),
        )
        self.model = config.LLM_MODEL

    def _generate(self, contents, system_instruction=None):
        """One place for the retry loop. Blocking: call it from a worker thread."""
        cfg = types.GenerateContentConfig(system_instruction=system_instruction) if system_instruction else None
        for attempt in range(3):                          # attempt is 0, 1, 2
            try:
                response = self.client.models.generate_content(
                    model=self.model, contents=contents, config=cfg,
                )
                return response.text or ""
            except Exception:
                if attempt == 2:                          # last try failed: pass the error up
                    raise
                time.sleep(2 ** attempt)                  # wait 1 s, then 2 s, before retrying

    def ask(self, question, image=None, history=None):
        """Returns the raw reply (it may still contain a <note> tag; main.py strips it)."""
        contents = []

        # 1. The sliding window, as text only (old screenshots are never re-sent)
        if history is not None:
            for role, text in history.as_messages():
                gemini_role = "model" if role == "assistant" else "user"   # Gemini's name for the assistant
                contents.append(types.Content(role=gemini_role, parts=[types.Part(text=text)]))

        # 2. The current question, with the fresh screenshot if there is one
        parts = []
        text = question
        if image is not None:
            parts.append(types.Part.from_bytes(data=image, mime_type="image/jpeg"))
            text = "The attached image is a screenshot of my screen right now. " + question
        parts.append(types.Part(text=text))
        contents.append(types.Content(role="user", parts=parts))

        # 3. Instructions: base rules + memory block (+ the note rule when an image is attached)
        system = BASE_INSTRUCTIONS
        if history is not None:
            memory = history.memory_block()
            if memory:
                system += "\n\n" + memory
        if image is not None:
            system += "\n\n" + NOTE_RULE

        return self._generate(contents, system) or "(The model returned an empty answer.)"

    def summarize(self, old_summary, exchanges):
        """Fold old exchanges into the rolling summary. Raises if it fails, so nothing is lost."""
        transcript = "\n\n".join(
            f"User: {e.question}\nAssistant: {e.answer[:1500]}" for e in exchanges   # cap long answers
        )
        prompt = SUMMARY_PROMPT.format(summary=old_summary or "(none yet)", transcript=transcript)
        summary = self._generate(prompt).strip()
        if not summary:
            raise RuntimeError("the model returned an empty summary")
        return summary
