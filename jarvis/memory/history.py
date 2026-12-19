import re
import threading
from dataclasses import dataclass

# Matches <note>...</note> anywhere in the model's reply (DOTALL: the note may span lines)
NOTE_PATTERN = re.compile(r"<note>(.*?)</note>", re.DOTALL | re.IGNORECASE)


@dataclass
class Exchange:
    """One question and its answer."""
    question: str
    answer: str
    had_image: bool = False              # was a screenshot attached to this question?
    screen_note: str | None = None       # one-sentence description of that screen (never the image)


def split_note(raw_answer):
    """Separate the visible answer from the hidden <note>...</note> the model appends.
    Returns (clean_answer, note_or_None). A missing note is normal, not an error."""
    match = NOTE_PATTERN.search(raw_answer)
    if match is None:
        return raw_answer.strip(), None
    note = " ".join(match.group(1).split())          # collapse newlines and extra spaces
    clean = NOTE_PATTERN.sub("", raw_answer).strip()
    return clean, (note or None)


class History:
    """Conversation memory in four layers:
       summary  - rolling summary of old exchanges
       notes    - screen notes of exchanges that already left the window
       recent   - the sliding window: last exchanges word for word
    The current question is added by the caller. Nothing here talks to a model,
    so this class can be tested with plain fake data."""

    def __init__(self, max_recent=8, compact_batch=4, max_notes=20):
        self.max_recent = max_recent          # when recent grows past this, compaction is due
        self.compact_batch = compact_batch    # how many of the oldest exchanges get summarized at once
        self.max_notes = max_notes
        self.hard_limit = max_recent * 2      # safety net if summarizing keeps failing

        self.summary = ""
        self.notes = []
        self.recent = []
        self.generation = 0                   # bumped by clear(); lets stale results be rejected
        self._lock = threading.Lock()         # the worker thread and the summarizer thread both touch this

    # ---------- writing ----------
    def add(self, question, answer, had_image=False, screen_note=None, generation=None):
        with self._lock:
            if generation is not None and generation != self.generation:
                return False                  # the chat was cleared while this request was in flight
            self.recent.append(Exchange(question, answer, had_image, screen_note))
            while len(self.recent) > self.hard_limit:      # never grow without bound
                self._move_to_notes(self.recent.pop(0))
            return True

    def clear(self):
        with self._lock:
            self.summary = ""
            self.notes = []
            self.recent = []
            self.generation += 1

    # ---------- compaction (the caller makes the model call between these two) ----------
    def needs_compaction(self):
        with self._lock:
            return len(self.recent) > self.max_recent

    def take_oldest(self):
        """Returns (generation, current_summary, oldest_exchanges). Removes NOTHING yet."""
        with self._lock:
            return self.generation, self.summary, list(self.recent[: self.compact_batch])

    def apply_summary(self, generation, count, new_summary):
        """Call after the summary succeeded. Removes the `count` oldest exchanges."""
        with self._lock:
            if generation != self.generation:
                return False                  # chat was cleared meanwhile: drop this result
            for exchange in self.recent[:count]:
                self._move_to_notes(exchange)
            del self.recent[:count]
            self.summary = new_summary
            return True

    def _move_to_notes(self, exchange):
        # Only the one-line note survives when an exchange leaves the window
        if exchange.screen_note:
            self.notes.append(exchange.screen_note)
            self.notes = self.notes[-self.max_notes:]

    # ---------- reading ----------
    def as_messages(self):
        """The sliding window as [("user", text), ("assistant", text), ...]."""
        with self._lock:
            messages = []
            for ex in self.recent:
                question = ex.question + (" [screenshot attached]" if ex.had_image else "")
                answer = ex.answer + (f"\n[Screen note: {ex.screen_note}]" if ex.screen_note else "")
                messages.append(("user", question))
                messages.append(("assistant", answer))
            return messages

    def memory_block(self):
        """Summary + screen notes as text for the system instruction ('' if there is nothing)."""
        with self._lock:
            parts = []
            if self.summary:
                parts.append("Summary of the earlier conversation:\n" + self.summary)
            if self.notes:
                lines = "\n".join(f"- {note}" for note in self.notes)
                parts.append("Notes about screens the user showed earlier (oldest first):\n" + lines)
            return "\n\n".join(parts)
