import queue
import re
import time
import tkinter as tk
from tkinter import ttk

from jarvis.vision.screen import capture_screen, exclude_from_capture

# --- Theme colors ---
BG_MAIN = "#1b1d24"
BG_HEADER = "#22252f"
BG_INPUT = "#2a2e3b"
BG_CODE = "#12141a"
BG_INLINE_CODE = "#2d3242"
BG_BORDER = "#323747"
BG_CLOSE_HOVER = "#d9534f"

FG_TEXT = "#e6e9f2"
FG_MUTED = "#8d95ab"
FG_HEADING_1 = "#7aa2f7"
FG_HEADING_2 = "#9ab8f5"
FG_ACCENT = "#7dcfff"
FG_CODE = "#d1dcf7"
FG_LINK = "#61afef"
FG_ERROR = "#f7768e"
FG_DIVIDER = "#3b4156"

# Inline Markdown matcher (ignores underscores inside identifiers like my_var
# and spaces around * so multiplication like 2 * 3 * 4 stays untouched).
INLINE_PATTERN = re.compile(
    r"(`[^`\n]+`)"                                      # 1: `inline code`
    r"|(\*\*\*(?!\s)(.+?)(?<!\s)\*\*\*)"                # 2,3: ***bold italic***
    r"|(\*\*(?!\s)(.+?)(?<!\s)\*\*)"                    # 4,5: **bold**
    r"|(?<!\w)(__(?!\s)(.+?)(?<!\s)__)(?!\w)"           # 6,7: __bold__
    r"|(?<!\*)(\*(?!\s|\*)(.+?)(?<!\s|\*)\*)(?!\*)"     # 8,9: *italic*
    r"|(?<!\w)(_(?!\s|_)(.+?)(?<!\s|_)_)(?!\w)"         # 10,11: _italic_
    r"|(\[([^\]]+)\]\((https?://[^)\s]+)\))"            # 12,13,14: [label](url)
)


class Overlay:
    MIN_WIDTH = 420
    MIN_BAR_HEIGHT = 92
    MIN_ANSWER_HEIGHT = 200
    EDGE_SIZE = 4
    CORNER_SIZE = 12

    def __init__(self, events, answers, on_submit, on_new_chat):
        self.events = events                          # notes from the hotkey thread
        self.answers = answers                        # answers from the worker thread
        self.on_submit = on_submit                    # called as on_submit(question, image)
        self.on_new_chat = on_new_chat                # called when the user starts a new chat
        self.waiting = False                          # True while an answer is on its way
        self.excluded = False                         # did Windows accept "exclude from capture"?
        self.answer_visible = False
        self.current_question = ""                    # shown above the answer

        # Remembered position & dimensions so dragging/resizing persists
        self.win_x = 400
        self.win_y = 180
        self.win_w = 640
        self.bar_h = 96
        self.answer_h = 380

        # Drag / resize state
        self._drag_start_mx = 0
        self._drag_start_my = 0
        self._drag_start_x = 0
        self._drag_start_y = 0

        self._resize_edge = None
        self._resize_start_mx = 0
        self._resize_start_my = 0
        self._resize_start_x = 0
        self._resize_start_y = 0
        self._resize_start_w = 0
        self._resize_start_h = 0

        self.root = tk.Tk()
        self.root.overrideredirect(True)              # custom borderless window (drag + resize below)
        self.root.attributes("-topmost", True)        # stay above other windows
        self.root.configure(bg=BG_BORDER)
        self._apply_geometry(self.win_w, self.bar_h)

        # Dark flat scrollbar theme
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Jarvis.Vertical.TScrollbar",
            gripcount=0,
            background="#3c4257",
            darkcolor=BG_MAIN,
            lightcolor=BG_MAIN,
            troughcolor=BG_MAIN,
            bordercolor=BG_MAIN,
            arrowcolor=FG_MUTED,
            width=8,
        )
        style.map(
            "Jarvis.Vertical.TScrollbar",
            background=[("active", "#555d78"), ("pressed", "#687294")],
        )

        # Main inner container (4 px border frame around it acts as resize edge)
        self.container = tk.Frame(self.root, bg=BG_MAIN)
        self.container.pack(fill="both", expand=True, padx=self.EDGE_SIZE, pady=self.EDGE_SIZE)

        # --- Top drag / title bar ---
        self.title_bar = tk.Frame(self.container, bg=BG_HEADER, height=28)
        self.title_bar.pack(fill="x")
        self.title_bar.pack_propagate(False)

        self.title_label = tk.Label(
            self.title_bar,
            text="JARVIS    ·    Ctrl+N: new chat",
            bg=BG_HEADER,
            fg=FG_MUTED,
            font=("Segoe UI", 8, "bold"),
            padx=10,
        )
        self.title_label.pack(side="left", fill="y")

        self.close_btn = tk.Button(
            self.title_bar,
            text="×",
            command=self.hide,                        # hides the bar; the program keeps running
            bg=BG_HEADER,
            fg=FG_MUTED,
            activebackground=BG_CLOSE_HOVER,
            activeforeground="#ffffff",
            font=("Segoe UI", 12),
            width=3,
            bd=0,
            highlightthickness=0,
            relief="flat",
            cursor="hand2",
        )
        self.close_btn.pack(side="right", fill="y")
        self.close_btn.bind("<Enter>", lambda _e: self.close_btn.config(bg=BG_CLOSE_HOVER, fg="#ffffff"))
        self.close_btn.bind("<Leave>", lambda _e: self.close_btn.config(bg=BG_HEADER, fg=FG_MUTED))

        self.use_screen = tk.BooleanVar(value=True)
        self.screen_check = tk.Checkbutton(
            self.title_bar,
            text="Screen",
            variable=self.use_screen,
            bg=BG_HEADER,
            fg=FG_MUTED,
            activebackground=BG_HEADER,
            activeforeground=FG_TEXT,
            selectcolor=BG_INPUT,
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self.screen_check.pack(side="right", padx=(0, 8))

        # Bind window dragging to the empty title bar area and title label
        for widget in (self.title_bar, self.title_label):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._do_drag)

        # --- Question input row ---
        input_outer = tk.Frame(self.container, bg=BG_MAIN)
        input_outer.pack(fill="x", padx=10, pady=(10, 10))

        input_box = tk.Frame(
            input_outer,
            bg=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BG_BORDER,
            highlightcolor=FG_HEADING_1,
        )
        input_box.pack(fill="x")

        self.entry = tk.Entry(
            input_box,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=("Segoe UI", 13),
            bd=0,
            relief="flat",
        )
        self.entry.pack(fill="x", ipady=6, padx=10)

        # --- Answer area (hidden until a question is submitted) ---
        self.answer_frame = tk.Frame(self.container, bg=BG_MAIN)

        self.scrollbar = ttk.Scrollbar(
            self.answer_frame,
            orient="vertical",
            style="Jarvis.Vertical.TScrollbar",
        )
        self.answer_box = tk.Text(
            self.answer_frame,
            wrap="word",
            bg=BG_MAIN,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            selectbackground="#3d59a1",
            selectforeground="#ffffff",
            font=("Segoe UI", 10),
            bd=0,
            highlightthickness=0,
            padx=6,
            pady=4,
            spacing1=1,
            spacing3=2,
            state="disabled",
            yscrollcommand=self.scrollbar.set,
        )
        self.scrollbar.config(command=self.answer_box.yview)
        self.scrollbar.pack(side="right", fill="y", padx=(2, 0))
        self.answer_box.pack(side="left", fill="both", expand=True)

        self._configure_text_tags()
        self._build_resize_handles()

        self.entry.bind("<Return>", self.submit)      # Enter -> submit()
        self.root.bind("<Escape>", self.hide)         # Esc -> hide (memory is kept)
        self.root.bind("<Control-n>", self.new_chat)  # Ctrl+N -> forget the conversation
        self.root.bind("<Control-N>", self.new_chat)  # same, when Caps Lock is on
        self.root.withdraw()                          # start hidden

    # ------------------------------------------------------------------
    # Geometry, moving & resizing
    # ------------------------------------------------------------------
    def _apply_geometry(self, w, h, x=None, y=None):
        if x is not None:
            self.win_x = int(x)
        if y is not None:
            self.win_y = max(0, int(y))               # keep the title bar from leaving the top of the screen
        self.root.geometry(f"{int(w)}x{int(h)}+{self.win_x}+{self.win_y}")

    def _start_drag(self, event):
        self._drag_start_mx = event.x_root
        self._drag_start_my = event.y_root
        self._drag_start_x = self.root.winfo_x()
        self._drag_start_y = self.root.winfo_y()

    def _do_drag(self, event):
        dx = event.x_root - self._drag_start_mx
        dy = event.y_root - self._drag_start_my
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        self._apply_geometry(w, h, self._drag_start_x + dx, self._drag_start_y + dy)

    def _build_resize_handles(self):
        e = self.EDGE_SIZE
        c = self.CORNER_SIZE

        specs = [
            # Edges
            ("n", "size_ns", {"x": c, "y": 0, "relwidth": 1.0, "width": -2 * c, "height": e}),
            ("s", "size_ns", {"x": c, "rely": 1.0, "y": -e, "relwidth": 1.0, "width": -2 * c, "height": e}),
            ("w", "size_we", {"x": 0, "y": c, "width": e, "relheight": 1.0, "height": -2 * c}),
            ("e", "size_we", {"relx": 1.0, "x": -e, "y": c, "width": e, "relheight": 1.0, "height": -2 * c}),
            # Corners
            ("nw", "size_nw_se", {"x": 0, "y": 0, "width": c, "height": c}),
            ("ne", "size_ne_sw", {"relx": 1.0, "x": -c, "y": 0, "width": c, "height": c}),
            ("sw", "size_ne_sw", {"x": 0, "rely": 1.0, "y": -c, "width": c, "height": c}),
        ]

        for edge, cursor, place_opts in specs:
            handle = tk.Frame(self.root, bg=BG_BORDER, cursor=cursor, bd=0, highlightthickness=0)
            handle.place(**place_opts)
            handle.lift()
            self._bind_resize(handle, edge)

        # Visible subtle bottom-right resize grip
        grip = tk.Label(
            self.root,
            text="◢",
            bg=BG_MAIN,
            fg="#555e7a",
            font=("Segoe UI", 8),
            cursor="size_nw_se",
            bd=0,
            highlightthickness=0,
        )
        grip.place(relx=1.0, rely=1.0, anchor="se", width=14, height=14)
        grip.lift()
        self._bind_resize(grip, "se")

    def _bind_resize(self, widget, edge):
        widget.bind("<ButtonPress-1>", lambda ev, ed=edge: self._start_resize(ed, ev))
        widget.bind("<B1-Motion>", self._do_resize)
        widget.bind("<ButtonRelease-1>", self._stop_resize)

    def _start_resize(self, edge, event):
        self._resize_edge = edge
        self._resize_start_mx = event.x_root
        self._resize_start_my = event.y_root
        self._resize_start_x = self.root.winfo_x()
        self._resize_start_y = self.root.winfo_y()
        self._resize_start_w = self.root.winfo_width()
        self._resize_start_h = self.root.winfo_height()

    def _do_resize(self, event):
        if not self._resize_edge:
            return
        dx = event.x_root - self._resize_start_mx
        dy = event.y_root - self._resize_start_my

        x = self._resize_start_x
        y = self._resize_start_y
        w = self._resize_start_w
        h = self._resize_start_h
        edge = self._resize_edge

        min_w = self.MIN_WIDTH
        min_h = self.MIN_ANSWER_HEIGHT

        if "e" in edge:
            w = max(min_w, w + dx)
        if "w" in edge:
            new_w = max(min_w, w - dx)
            x += w - new_w
            w = new_w

        # Height only changes while the answer area is showing; the bare bar keeps its height
        if self.answer_visible:
            if "s" in edge:
                h = max(min_h, h + dy)
            if "n" in edge:
                new_h = max(min_h, h - dy)
                y += h - new_h
                h = new_h
            self.answer_h = h

        self.win_w = w
        self._apply_geometry(w, h, x, y)

    def _stop_resize(self, _event):
        self._resize_edge = None

    # ------------------------------------------------------------------
    # Rich text / Markdown rendering inside tk.Text
    # ------------------------------------------------------------------
    def _configure_text_tags(self):
        t = self.answer_box
        t.tag_configure("body", font=("Segoe UI", 10), foreground=FG_TEXT, spacing1=1, spacing3=3)

        for lvl in range(4):
            pad = lvl * 18
            t.tag_configure(
                f"bullet_{lvl}",
                font=("Segoe UI", 10),
                foreground=FG_TEXT,
                lmargin1=10 + pad,
                lmargin2=24 + pad,
                spacing1=1,
                spacing3=2,
            )
            t.tag_configure(
                f"num_{lvl}",
                font=("Segoe UI", 10),
                foreground=FG_TEXT,
                lmargin1=10 + pad,
                lmargin2=30 + pad,
                spacing1=1,
                spacing3=2,
            )

        t.tag_configure("quote", foreground="#aeb6cf", lmargin1=14, lmargin2=22, spacing1=2, spacing3=2)
        t.tag_configure("quote_bar", foreground=FG_HEADING_1, font=("Segoe UI", 10, "bold"))
        t.tag_configure("bullet_mark", foreground=FG_ACCENT, font=("Segoe UI", 10, "bold"))
        t.tag_configure("num_mark", foreground=FG_ACCENT, font=("Segoe UI", 10, "bold"))

        t.tag_configure("bold", font=("Segoe UI", 10, "bold"), foreground="#f3f5fc")
        t.tag_configure("italic", font=("Segoe UI", 10, "italic"), foreground=FG_TEXT)
        t.tag_configure("bold_italic", font=("Segoe UI", 10, "bold italic"), foreground="#f3f5fc")
        t.tag_configure("link", foreground=FG_LINK, underline=True)

        t.tag_configure(
            "code_inline",
            font=("Consolas", 10),
            background=BG_INLINE_CODE,
            foreground="#ffcb8b",
        )

        # Headings (higher priority than body/bold/italic)
        t.tag_configure("h2", font=("Segoe UI", 11, "bold"), foreground=FG_HEADING_2, spacing1=8, spacing3=3)
        t.tag_configure("h1", font=("Segoe UI", 13, "bold"), foreground=FG_HEADING_1, spacing1=10, spacing3=4)
        t.tag_configure("h2_code", font=("Consolas", 10, "bold"), background=BG_INLINE_CODE, foreground="#ffcb8b")
        t.tag_configure("h1_code", font=("Consolas", 11, "bold"), background=BG_INLINE_CODE, foreground="#ffcb8b")

        t.tag_configure("code_lang", font=("Segoe UI", 8, "bold"), foreground=FG_MUTED, lmargin1=12, spacing1=6, spacing3=1)
        t.tag_configure(
            "code_block",
            font=("Consolas", 9),
            background=BG_CODE,
            foreground=FG_CODE,
            lmargin1=12,
            lmargin2=12,
            rmargin=10,
            spacing1=1,
            spacing3=1,
        )
        t.tag_configure("hr", font=("Consolas", 8), foreground=FG_DIVIDER, spacing1=5, spacing3=5)
        t.tag_configure("table_hdr", font=("Consolas", 9, "bold"), foreground=FG_HEADING_2, lmargin1=8, spacing1=3, spacing3=1)
        t.tag_configure("table", font=("Consolas", 9), foreground=FG_TEXT, lmargin1=8, spacing1=1, spacing3=1)
        t.tag_configure("status", font=("Segoe UI", 10, "italic"), foreground=FG_MUTED, spacing1=4)
        t.tag_configure("error", font=("Segoe UI", 10), foreground=FG_ERROR, spacing1=4)

        # Your own question, shown above the answer
        t.tag_configure("question_label", font=("Segoe UI", 8, "bold"), foreground=FG_ACCENT)
        t.tag_configure("question", font=("Segoe UI", 10, "italic"), foreground=FG_MUTED, spacing3=2)

    def _strip_inline_md(self, text):
        def replace(match):
            if match.group(1):
                return match.group(1)[1:-1]
            if match.group(3):
                return match.group(3)
            if match.group(5):
                return match.group(5)
            if match.group(7):
                return match.group(7)
            if match.group(9):
                return match.group(9)
            if match.group(11):
                return match.group(11)
            if match.group(13):
                return match.group(13)
            return match.group(0)

        return INLINE_PATTERN.sub(replace, text)

    def _insert_inline(self, text, base_tags=("body",), heading_level=None):
        t = self.answer_box
        pos = 0
        for match in INLINE_PATTERN.finditer(text):
            if match.start() > pos:
                t.insert(tk.END, text[pos:match.start()], base_tags)

            if match.group(1):  # `inline code`
                code = match.group(1)[1:-1]
                if heading_level == 1:
                    t.insert(tk.END, f" {code} ", ("h1_code",))
                elif heading_level == 2:
                    t.insert(tk.END, f" {code} ", ("h2_code",))
                else:
                    t.insert(tk.END, f" {code} ", base_tags + ("code_inline",))
            elif match.group(3):  # ***bold italic***
                tag = base_tags if heading_level else base_tags + ("bold_italic",)
                t.insert(tk.END, match.group(3), tag)
            elif match.group(5):  # **bold**
                tag = base_tags if heading_level else base_tags + ("bold",)
                t.insert(tk.END, match.group(5), tag)
            elif match.group(7):  # __bold__
                tag = base_tags if heading_level else base_tags + ("bold",)
                t.insert(tk.END, match.group(7), tag)
            elif match.group(9):  # *italic*
                tag = base_tags if heading_level else base_tags + ("italic",)
                t.insert(tk.END, match.group(9), tag)
            elif match.group(11):  # _italic_
                tag = base_tags if heading_level else base_tags + ("italic",)
                t.insert(tk.END, match.group(11), tag)
            elif match.group(13):  # [text](url)
                t.insert(tk.END, match.group(13), base_tags + ("link",))

            pos = match.end()

        if pos < len(text):
            t.insert(tk.END, text[pos:], base_tags)

    def _insert_table(self, raw_rows):
        t = self.answer_box
        parsed = []
        for row in raw_rows:
            stripped = row.strip()
            if re.match(r"^\|?[\s:\-]+\|[\s:\-\|]+\|?$", stripped):
                continue
            cells = [self._strip_inline_md(c.strip()) for c in stripped.strip("|").split("|")]
            parsed.append(cells)

        if not parsed:
            return

        num_cols = max(len(r) for r in parsed)
        for r in parsed:
            r.extend([""] * (num_cols - len(r)))

        widths = [min(32, max(len(r[c]) for r in parsed)) for c in range(num_cols)]

        def fmt_row(cells):
            return "  │  ".join(c.ljust(widths[idx]) for idx, c in enumerate(cells))

        header = fmt_row(parsed[0])
        t.insert(tk.END, header + "\n", ("table_hdr",))
        t.insert(tk.END, "─" * min(len(header), 72) + "\n", ("hr",))
        for r in parsed[1:]:
            t.insert(tk.END, fmt_row(r) + "\n", ("table",))

    def _render_markdown(self, text):
        t = self.answer_box
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        i = 0
        last_blank = True

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # Fenced code block: ```lang ... ```
            if stripped.startswith("```"):
                lang = stripped[3:].strip()
                if lang:
                    t.insert(tk.END, lang.upper() + "\n", ("code_lang",))
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    t.insert(tk.END, " " + lines[i] + " \n", ("code_block",))
                    i += 1
                if i < len(lines):
                    i += 1
                t.insert(tk.END, "\n", ("body",))
                last_blank = True
                continue

            # Blank line (collapse repeated blanks)
            if not stripped:
                if not last_blank:
                    t.insert(tk.END, "\n", ("body",))
                    last_blank = True
                i += 1
                continue

            last_blank = False

            # Horizontal divider: --- or *** or ___
            if re.match(r"^([-*_])\s*(\1\s*){2,}$", stripped):
                t.insert(tk.END, "─" * 44 + "\n", ("hr",))
                i += 1
                continue

            # Markdown table block
            if (
                "|" in stripped
                and i + 1 < len(lines)
                and re.match(r"^\s*\|?[\s:\-]+\|[\s:\-\|]+\|?\s*$", lines[i + 1])
            ):
                table_rows = []
                while i < len(lines) and "|" in lines[i].strip():
                    table_rows.append(lines[i])
                    i += 1
                self._insert_table(table_rows)
                t.insert(tk.END, "\n", ("body",))
                last_blank = True
                continue

            # Heading: # .. ######
            m_head = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", stripped)
            if m_head:
                level = 1 if len(m_head.group(1)) <= 2 else 2
                tag = ("h1",) if level == 1 else ("h2",)
                self._insert_inline(m_head.group(2), base_tags=tag, heading_level=level)
                t.insert(tk.END, "\n", tag)
                i += 1
                continue

            # Blockquote: > text
            m_quote = re.match(r"^>\s?(.*)$", stripped)
            if m_quote:
                t.insert(tk.END, "│ ", ("quote", "quote_bar"))
                self._insert_inline(m_quote.group(1), base_tags=("quote",))
                t.insert(tk.END, "\n", ("quote",))
                i += 1
                continue

            # Bullet list: - item / * item / + item
            m_bullet = re.match(r"^(\s*)([-*+•])\s+(.+)$", line)
            if m_bullet:
                lvl = min(3, len(m_bullet.group(1).expandtabs(4)) // 2)
                mark = "•  " if lvl == 0 else "◦  "
                b_tag = (f"bullet_{lvl}",)
                t.insert(tk.END, mark, b_tag + ("bullet_mark",))
                self._insert_inline(m_bullet.group(3), base_tags=b_tag)
                t.insert(tk.END, "\n", b_tag)
                i += 1
                continue

            # Numbered list: 1. item / 1) item
            m_num = re.match(r"^(\s*)(\d+[.)])\s+(.+)$", line)
            if m_num:
                lvl = min(3, len(m_num.group(1).expandtabs(4)) // 2)
                n_tag = (f"num_{lvl}",)
                t.insert(tk.END, f"{m_num.group(2)}  ", n_tag + ("num_mark",))
                self._insert_inline(m_num.group(3), base_tags=n_tag)
                t.insert(tk.END, "\n", n_tag)
                i += 1
                continue

            # Regular paragraph line
            self._insert_inline(line, base_tags=("body",))
            t.insert(tk.END, "\n", ("body",))
            i += 1

    # ------------------------------------------------------------------
    # Visibility, submit & polling
    # ------------------------------------------------------------------
    def _ensure_answer_area(self):
        if not self.answer_visible:
            self.answer_visible = True
            self._apply_geometry(self.win_w, self.answer_h)
            self.answer_frame.pack(fill="both", expand=True, padx=10, pady=(0, 12))

    def show(self):
        self.answer_frame.pack_forget()               # collapse back to compact bar (memory is NOT touched)
        self.answer_visible = False
        self._apply_geometry(self.win_w, self.bar_h)  # keep remembered position & width
        self.entry.delete(0, tk.END)
        self.root.deiconify()
        self.root.lift()
        self.root.update_idletasks()
        if not self.excluded:                         # keep the bar out of screenshots
            self.excluded = exclude_from_capture(self.root)
        self.root.focus_force()
        self.entry.focus_force()
        self.root.after(30, self.entry.focus_force)

    def hide(self, event=None):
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
        self.root.destroy()

    def new_chat(self, event=None):
        self.on_new_chat()                            # main.py clears the History
        self.current_question = ""
        self.entry.delete(0, tk.END)
        self.show_status("New chat started. Earlier questions are forgotten.")

    def _grab_screen(self):
        try:
            if self.excluded:
                return capture_screen()
            self.root.withdraw()
            self.root.update()
            time.sleep(0.15)
            try:
                return capture_screen()
            finally:
                self.root.deiconify()
                self.entry.focus_force()
        except Exception as e:
            print("capture failed:", e)
            return None

    def submit(self, event=None):
        if self.waiting:
            return
        question = self.entry.get().strip()
        if not question:
            return
        self.entry.delete(0, tk.END)                  # clear the box so the next question can be typed
        image = self._grab_screen() if self.use_screen.get() else None
        self.current_question = question
        self.waiting = True
        self.show_status("Thinking...")
        self.on_submit(question, image)

    def _insert_question_header(self):
        # Your question stays visible above the answer, as plain text (not Markdown)
        if not self.current_question:
            return
        t = self.answer_box
        t.insert(tk.END, "YOU  ", ("question_label",))
        t.insert(tk.END, self.current_question + "\n", ("question",))
        t.insert(tk.END, "─" * 44 + "\n", ("hr",))

    def show_status(self, text):
        self._ensure_answer_area()
        self.answer_box.config(state="normal")
        self.answer_box.delete("1.0", tk.END)
        self._insert_question_header()
        self.answer_box.insert(tk.END, text, ("status",))
        self.answer_box.config(state="disabled")

    def show_answer(self, text):
        self._ensure_answer_area()
        self.answer_box.config(state="normal")
        self.answer_box.delete("1.0", tk.END)
        self._insert_question_header()
        if text.startswith("Error:"):
            self.answer_box.insert(tk.END, text, ("error",))
        else:
            self._render_markdown(text)
        self.answer_box.yview_moveto(0)               # always scroll to top of new answer
        self.answer_box.config(state="disabled")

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
            self.root.after(50, self._poll)
        except tk.TclError:
            pass

    def run(self):
        self._poll()
        self.root.mainloop()
