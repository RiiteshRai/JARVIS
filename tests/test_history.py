from jarvis.memory.history import History, split_note


def fill(history, n, note_every=None):
    for i in range(n):
        note = f"note {i}" if note_every and i % note_every == 0 else None
        history.add(f"q{i}", f"a{i}", had_image=note is not None, screen_note=note)


def test_split_note_extracts_and_cleans():
    clean, note = split_note("Use long long.\n<note>VS Code, WA on test 5, int overflow, use long long</note>")
    assert clean == "Use long long."
    assert note == "VS Code, WA on test 5, int overflow, use long long"


def test_split_note_missing_is_fine():
    clean, note = split_note("Just an answer.")
    assert clean == "Just an answer."
    assert note is None


def test_compaction_trigger_and_apply():
    h = History(max_recent=4, compact_batch=2)
    fill(h, 4)
    assert not h.needs_compaction()          # exactly at the limit: not yet
    h.add("q4", "a4")
    assert h.needs_compaction()              # past the limit
    gen, old_summary, oldest = h.take_oldest()
    assert [e.question for e in oldest] == ["q0", "q1"]
    assert len(h.recent) == 5                # take_oldest removes nothing
    assert h.apply_summary(gen, len(oldest), "SUMMARY")
    assert h.summary == "SUMMARY"
    assert [e.question for e in h.recent] == ["q2", "q3", "q4"]   # the two oldest are gone


def test_notes_survive_when_exchange_leaves_window():
    h = History(max_recent=3, compact_batch=2)
    fill(h, 4, note_every=2)                 # notes on q0 and q2
    gen, _, oldest = h.take_oldest()
    h.apply_summary(gen, len(oldest), "S")
    assert h.notes == ["note 0"]             # q0 left the window; q1 had no note
    assert "note 0" in h.memory_block()


def test_failed_summary_loses_nothing():
    h = History(max_recent=3, compact_batch=2)
    fill(h, 4)
    h.take_oldest()                          # the model call "fails": apply_summary is never called
    assert len(h.recent) == 4


def test_clear_rejects_stale_results():
    h = History(max_recent=3, compact_batch=2)
    fill(h, 4)
    gen, _, oldest = h.take_oldest()
    h.clear()                                # user pressed Ctrl+N while the summarizer was running
    assert not h.apply_summary(gen, len(oldest), "OLD CHAT SUMMARY")
    assert h.summary == "" and h.recent == []
    assert not h.add("q", "a", generation=gen)   # a late answer from the old chat is dropped too


def test_hard_limit_prevents_unbounded_growth():
    h = History(max_recent=3, compact_batch=2)      # hard limit = 6
    fill(h, 20, note_every=1)
    assert len(h.recent) == 6
    assert len(h.notes) <= h.max_notes


def test_as_messages_marks_screenshots_and_notes():
    h = History()
    h.add("why WA?", "overflow", had_image=True, screen_note="test 5 overflow")
    messages = h.as_messages()
    assert messages[0] == ("user", "why WA? [screenshot attached]")
    assert messages[1] == ("assistant", "overflow\n[Screen note: test 5 overflow]")
