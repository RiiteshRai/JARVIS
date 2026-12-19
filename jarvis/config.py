import os                                   # lets us read environment variables
from dotenv import load_dotenv              # reads the .env file

load_dotenv()                               # load .env values into environment variables

# The second argument of getenv is the default used when .env has no such line
HOTKEY = os.getenv("HOTKEY", "ctrl+alt+j")          # shows / refocuses / hides the bar
CLOSEKEY = os.getenv("CLOSEKEY", "ctrl+alt+q")      # ends the program

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")        # no default: the key must come from .env
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")   # use the model name that worked for you

DEBUG = os.getenv("DEBUG", "0") == "1"              # DEBUG=1 in .env prints memory details
