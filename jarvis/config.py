import os 
from dotenv import load_dotenv
load_dotenv()

HOTKEY = os.getenv("HOTKEY")
CLOSEKEY = os.getenv("CLOSEKEY")
GEMINI_API_KEY= os.getenv("GEMINI_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL")