import keyboard                                     # watches the keyboard globally


def register(events, hotkey, closekey):
    # Both shortcuts run on the keyboard thread, so each one only drops a note
    # in the queue. The main thread reads the notes and touches the window.
    keyboard.add_hotkey(hotkey, lambda: events.put("toggle"))
    keyboard.add_hotkey(closekey, lambda: events.put("quit"))


def unregister_all():
    keyboard.unhook_all()                           # stop listening; called when the app quits
