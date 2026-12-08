import keyboard

def register(events, hotkey,closekey):
    keyboard.add_hotkey(hotkey,lambda :events.put("toggle"))
    keyboard.add_hotkey(closekey,lambda : events.put("quit"))

def unregister_all():
    keyboard.unhook_all()