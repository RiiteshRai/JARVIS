import keyboard

def on_hotkey():
    print("Hotkey pressed!")
def check():
    print("hurray")
keyboard.add_hotkey("ctrl+alt+j", on_hotkey)
keyboard.add_hotkey("ctrl+alt+1",check)
print("Listening... press Ctrl+Alt+J anywhere. Press Ctrl+Alt+Q to quit.")
keyboard.wait("esc")