import queue
import tkinter as tk


class Overlay:
    def __init__(self, events, answers, on_submit):
        self.events = events                          # notes from the hotkey thread
        self.answers = answers                        # answers from the worker thread
        self.on_submit = on_submit                    # function to call when Enter is pressed

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.geometry("600x60+400+200")

        frame = tk.Frame(self.root)
        frame.pack(fill="x", padx=8, pady=8)          # fill x only: the answer area sits below it

        self.entry = tk.Entry(frame, font=("Segoe UI", 16))
        self.entry.pack(fill="both", expand=True)

        # The answer area is created now but NOT packed, so it stays invisible until needed
        self.answer_box = tk.Text(self.root, wrap="word", font=("Segoe UI", 12),
                                  height=10, state="disabled")   # disabled = read-only

        self.entry.bind("<Return>", self.submit)      # Enter key -> submit()
        self.root.bind("<Escape>", self.hide)
        self.root.withdraw()

    def show(self):
        self.answer_box.pack_forget()                 # hide the answer area from last time
        self.root.geometry("600x60")                  # shrink back to bar size (position is kept)
        self.entry.delete(0, tk.END)
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()

    def hide(self, event=None):
        self.root.withdraw()

    def toggle(self):
        if self.root.state() == "withdrawn":
            self.show()
        else:
            self.hide()

    def quit(self):
        self.root.destroy()

    def submit(self, event=None):                     # event: tkinter passes one for key bindings
        question = self.entry.get().strip()           # text in the box, minus spaces at the ends
        if not question:                              # empty? do nothing
            return
        self.show_answer("Thinking...")               # immediate feedback
        self.on_submit(question)                      # hand the question to whoever wired this up

    def show_answer(self, text):
        self.root.geometry("600x320")                 # make the window taller
        self.answer_box.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.answer_box.config(state="normal")        # unlock to change the text
        self.answer_box.delete("1.0", tk.END)         # clear (Text indexes are "line.column")
        self.answer_box.insert(tk.END, text)          # write the new text
        self.answer_box.config(state="disabled")      # lock again

    def _poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event == "toggle":
                    self.toggle()
                elif event == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass

        try:
            while True:                                # also check for finished answers
                answer = self.answers.get_nowait()
                self.show_answer(answer)
        except queue.Empty:
            pass

        try:
            self.root.after(50, self._poll)
        except tk.TclError:
            pass

    def run(self):
        self._poll()
        self.root.mainloop()