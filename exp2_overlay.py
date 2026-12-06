import queue
import tkinter as tk
import keyboard

events = queue.Queue()

keyboard.add_hotkey("ctrl+alt+j", lambda: events.put("toggle"))
keyboard.add_hotkey("ctrl+alt+q", lambda: events.put("quit"))

root = tk.Tk()
root.overrideredirect(True)          # no title bar
root.attributes("-topmost", True)    # always on top
root.geometry("600x60+400+200")      # width x height + x + y

entry = tk.Entry(root, font=("Segoe UI", 16))
entry.pack(fill="both", expand=True, padx=8, pady=8)
root.withdraw()                      # start hidden

def show():
    entry.delete(0, tk.END)
    root.deiconify()
    root.lift()
    root.focus_force()
    entry.focus_set()

def hide(event=None):
    root.withdraw()

root.bind("<Escape>", hide)

def poll():
    try:
        while True:
            event = events.get_nowait()
            if event == "quit":
                root.destroy()
                return
            if root.state() == "withdrawn":
                show()
            else:
                hide()
    except queue.Empty:
        pass
    root.after(50, poll)

poll()
root.mainloop()