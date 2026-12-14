"""gui/async_helper.py - run a slow function (network, microphone) off the GUI thread safely."""
from __future__ import annotations

import queue
import threading
from typing import Callable


def run_async(widget, work: Callable[[], object], done: Callable[[object, object], None]) -> None:
    """Run work() in a thread; call done(result, error) on the GUI thread when it finishes."""
    q: "queue.Queue" = queue.Queue()

    def target():
        try:
            q.put((work(), None))
        except Exception as exc:                      # handed to the GUI thread, never lost
            q.put((None, exc))

    threading.Thread(target=target, daemon=True).start()

    def poll():
        try:
            result, err = q.get_nowait()
        except queue.Empty:
            try:
                widget.after(80, poll)
            except Exception:
                pass                                  # widget was destroyed meanwhile
            return
        try:
            if widget.winfo_exists():
                done(result, err)
        except Exception:
            pass

    widget.after(80, poll)
