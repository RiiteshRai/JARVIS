import queue
import time
import tkinter as tk

from jarvis.vision.screen import capture_screen, exclude_from_capture


class Overlay:
    def __init__(self, events, answers, on_submit):
        self.events = events                          # notes from the hotkey thread
        self.answers = answers                        # answers from the worker thread
        self.on_submit = on_submit                    # called as on_submit(question, image)
        self.waiting = False                          # True while an answer is on its way
        self.excluded = False                         # did Windows accept "exclude from capture"?

        self.root = tk.Tk()
        self.root.overrideredirect(True)              # no title bar or border
        self.root.attributes("-topmost", True)        # stay above other windows
        self.root.geometry("600x60+400+200")          # width x height + x + y

        frame = tk.Frame(self.root)
        frame.pack(fill="x", padx=8, pady=8)

        # Pack the checkbox FIRST so it keeps its space; the entry takes what is left
        self.use_screen = tk.BooleanVar(value=True)   # the checkbox's on/off value lives here
        self.screen_check = tk.Checkbutton(frame, text="Screen", variable=self.use_screen)
        self.screen_check.pack(side="right", padx=(8, 0))

        self.entry = tk.Entry(frame, font=("Segoe UI", 16))
        self.entry.pack(side="left", fill="both", expand=True)

        # Created now but NOT packed, so it stays invisible until there is something to show
        self.answer_box = tk.Text(self.root, wrap="word", font=("Segoe UI", 12),
                                  height=10, state="disabled")

        self.entry.bind("<Return>", self.submit)      # Enter -> submit()
        self.root.bind("<Escape>", self.hide)         # Esc -> hide (the program keeps running)
        self.root.withdraw()                          # start hidden

    def show(self):
        self.answer_box.pack_forget()                 # hide the old answer
        self.root.geometry("600x60")                  # back to bar size (position is kept)
        self.entry.delete(0, tk.END)
        self.root.deiconify()                         # make the window visible
        self.root.lift()                              # bring it to the front
        self.root.update_idletasks()                  # let tkinter finish drawing it now
        if not self.excluded:                         # keep the bar out of screenshots
            self.excluded = exclude_from_capture(self.root)
        self.root.focus_force()                       # ask Windows to focus the window
        self.entry.focus_force()                      # then focus the text box inside it
        self.root.after(30, self.entry.focus_force)   # try once more after Windows settles

    def hide(self, event=None):                       # event=None: tkinter passes one from bind()
        self.root.withdraw()

    def toggle(self):
        if self.root.state() == "withdrawn":          # hidden -> show
            self.show()
        elif self.root.focus_displayof() is None:     # visible, but another app has focus -> refocus
            self.root.lift()
            self.root.focus_force()
            self.entry.focus_force()
        else:                                         # visible and focused -> hide
            self.hide()

    def quit(self):
        self.root.destroy()                           # mainloop() ends, then main() cleans up

    def _grab_screen(self):
        # Called at ask time, so the screenshot shows what you are looking at NOW
        try:
            if self.excluded:                         # the bar is invisible to capture: just grab
                return capture_screen()
            self.root.withdraw()                      # fallback: hide the bar for a moment
            self.root.update()                        # make tkinter really hide it now
            time.sleep(0.15)                          # give Windows time to repaint the screen
            try:
                return capture_screen()
            finally:
                self.root.deiconify()                 # always bring the bar back, even on error
                self.entry.focus_force()
        except Exception as e:
            print("capture failed:", e)
            return None

    def submit(self, event=None):
        if self.waiting:                              # an answer is already on its way
            return
        question = self.entry.get().strip()
        if not question:
            return
        image = self._grab_screen() if self.use_screen.get() else None
        self.waiting = True
        self.show_answer("Thinking...")
        self.on_submit(question, image)

    def show_answer(self, text):
        self.root.geometry("600x320")                 # make the window taller
        self.answer_box.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.answer_box.config(state="normal")        # unlock to change the text
        self.answer_box.delete("1.0", tk.END)         # clear ("line.column" indexes)
        self.answer_box.insert(tk.END, text)
        self.answer_box.config(state="disabled")      # lock again

    def _poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event == "toggle":
                    self.toggle()
                elif event == "quit":
                    self.quit()
                    return                            # the window is gone: stop polling
        except queue.Empty:
            pass

        try:
            while True:
                answer = self.answers.get_nowait()
                self.waiting = False                  # answer (or error) arrived: allow a new question
                self.show_answer(answer)
        except queue.Empty:
            pass

        try:
            self.root.after(50, self._poll)           # check again in 50 ms
        except tk.TclError:                           # window already destroyed
            pass

    def run(self):
        self._poll()
        self.root.mainloop()
