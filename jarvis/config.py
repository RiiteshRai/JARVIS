import os 
from dotenv import load_dotenv
load_dotenv()

HOTKEY = os.getenv("HOTKEY")
CLOSEKEY = os.getenv("CLOSEKEY")