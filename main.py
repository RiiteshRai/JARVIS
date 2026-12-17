import queue
import threading                                   # lets us run work in the background

from jarvis import config, hotkey
from jarvis.llm.client import LLMClient
from jarvis.ui.overlay import Overlay


def main():
    events = queue.Queue()                         # hotkey thread -> window
    answers = queue.Queue()                        # worker thread -> window
    client = LLMClient()

    def ask_in_background(question, image=None):
        def work():                                # runs on the worker thread
            try:
                answers.put(client.ask(question, image))   # slow call; only this thread waits
            except Exception as e:                 # reached only after all retries failed
                answers.put(f"Error: {e}")

        # daemon=True: if the program quits mid-call, don't wait for it
        threading.Thread(target=work, daemon=True).start()

    hotkey.register(events, config.HOTKEY, config.CLOSEKEY)
    try:
        overlay = Overlay(events, answers, ask_in_background)
        overlay.run()
    finally:
        hotkey.unregister_all()                    # runs on normal quit and on errors


if __name__ == "__main__":
    main()
