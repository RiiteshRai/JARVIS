import queue
import threading                                   # lets us run work in the background

from jarvis import config, hotkey
from jarvis.llm.client import LLMClient
from jarvis.memory.history import History, split_note
from jarvis.ui.overlay import Overlay


def main():
    events = queue.Queue()                         # hotkey thread -> window
    answers = queue.Queue()                        # worker thread -> window
    client = LLMClient()
    history = History()                            # lives only while the program runs

    def compact_if_needed():
        # Runs on the worker thread AFTER the answer is already on screen, so nobody waits for it
        if not history.needs_compaction():
            return
        generation, old_summary, oldest = history.take_oldest()   # nothing is removed yet
        try:
            new_summary = client.summarize(old_summary, oldest)
        except Exception as e:                     # on failure keep everything and retry later
            if config.DEBUG:
                print("[memory] summary failed:", e)
            return
        if history.apply_summary(generation, len(oldest), new_summary) and config.DEBUG:
            print("[memory] new summary:", new_summary)

    def ask_in_background(question, image=None):
        generation = history.generation            # remember which chat this question belongs to

        def work():                                # runs on the worker thread
            try:
                raw = client.ask(question, image, history)       # slow call; only this thread waits
            except Exception as e:                 # reached only after all retries failed
                answers.put(f"Error: {e}")         # errors are shown but never saved as conversation
                return
            answer, note = split_note(raw)         # hide the <note> tag from the user
            if config.DEBUG and image is not None:
                print("[memory] screen note:", note)
            history.add(question, answer, had_image=image is not None,
                        screen_note=note, generation=generation)
            answers.put(answer)                    # show the answer first ...
            compact_if_needed()                    # ... then tidy up the memory

        # daemon=True: if the program quits mid-call, don't wait for it
        threading.Thread(target=work, daemon=True).start()

    def new_chat():
        history.clear()

    hotkey.register(events, config.HOTKEY, config.CLOSEKEY)
    try:
        overlay = Overlay(events, answers, ask_in_background, new_chat)
        overlay.run()
    finally:
        hotkey.unregister_all()                    # runs on normal quit and on errors


if __name__ == "__main__":
    main()
