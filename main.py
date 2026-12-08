import queue

from jarvis import config, hotkey                 # our settings and hotkey module
from jarvis.ui.overlay import Overlay             # our window class


def main():
    events = queue.Queue()
    hotkey.register(events, config.HOTKEY,config.CLOSEKEY)
    try:
        overlay = Overlay(events)
        overlay.run()
    finally:
        hotkey.unregister_all()  

if __name__ == "__main__":                        # run main() only when this file is run directly
    main()