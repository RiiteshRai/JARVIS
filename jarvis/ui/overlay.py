import queue
import tkinter as tk


class Overlay:
    def __init__(self, events):
        self.events = events                          # the queue we read notes from

        self.root = tk.Tk()                           # the main window
        self.root.overrideredirect(True)              # remove title bar and borders
        self.root.attributes("-topmost", True)        # keep above all other windows
        self.root.geometry("600x60+400+200")          # width x height + x + y

        frame = tk.Frame(self.root)                   # a container for the box and button
        frame.pack(fill="both", expand=True, padx=8, pady=8)

        # Pack the button FIRST so it keeps its space; the entry takes what is left
   

        self.entry = tk.Entry(frame, font=("Segoe UI", 16))
        self.entry.pack(side="left", fill="both", expand=True)

        self.root.bind("<Escape>", self.hide)         # Esc hides the bar (program keeps running)
        self.root.withdraw()                          # start hidden

    def show(self):
        self.entry.delete(0, tk.END)                  # clear old text
        self.root.deiconify()                         # make the window visible
        self.root.lift()                              # bring it to the front
        self.root.focus_force()                       # ask Windows to give us keyboard focus
        self.entry.focus_set()                        # put the cursor in the text box

    def hide(self, event=None):                       # event=None: tkinter passes one when called from bind()
        self.root.withdraw()                          # hide, but do not quit

    def toggle(self):
        if self.root.state() == "withdrawn":          # currently hidden?
            self.show()
        else:
            self.hide()

    def quit(self):
        self.root.destroy()                           # close the window; mainloop() then ends

    def _poll(self):
        try:
            while True:
                event = self.events.get_nowait()      # read a note without waiting
                if event == "toggle":
                    self.toggle()
                elif event =="quit":
                    self.quit()
                    return
        except queue.Empty:                           # the queue ran out of notes
            pass
        try:
            self.root.after(50, self._poll)           # check again in 50 ms
        except tk.TclError:                           # window already destroyed: stop quietly
            pass

    def run(self):
        self._poll()                                  # start the checking loop
        self.root.mainloop()                          # run the window until it is destroyed