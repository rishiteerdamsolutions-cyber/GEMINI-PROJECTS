"""
cusear™ WRA Engine — Shared Signal Bus
Version 2.1

Three-way signal system: Agami → AHA™
  MOVE    : Agami → AHA™  : element confirmed, execute your step now
  LANDED  : AHA™ → Agami  : Tab batch complete, read element now
  DONE    : AHA™ → Agami  : payload step complete, ready for next MOVE
  ABORT   : any  → all    : unrecoverable failure, stop immediately

Threading safety note:
  session_steps (the live session clone list) is mutated by Agami
  and read by AHA™.  Both must acquire session_lock before touching
  that list.  This prevents race conditions when Agami inserts extra
  Tab steps while AHA™ is iterating.
"""

import threading


class SharedState:
    """Thread-safe signal bus for Lucky → Agami → AHA™ coordination."""

    def __init__(self):
        self._lock          = threading.Lock()
        self._move_event    = threading.Event()
        self._done_event    = threading.Event()
        self._landed_event  = threading.Event()

        self.abort          = False
        self.abort_reason   = ""

        # GREEN flag: Lucky sets this before Agami starts
        self.green          = False

        # Shared mutable session-clone list — always acquire session_lock
        self.session_steps  = []
        self.session_lock   = threading.Lock()

    # ──────────────────────────────────────────
    # MOVE  (Agami → AHA™)
    # ──────────────────────────────────────────
    def send_move(self):
        """Agami: element confirmed — tell AHA™ to execute its step."""
        self._move_event.set()

    def wait_for_move(self, timeout: float = 15.0) -> str:
        """AHA™: block until MOVE, ABORT, or timeout.
        Returns: 'MOVE' | 'ABORT' | 'TIMEOUT'
        """
        fired = self._move_event.wait(timeout=timeout)
        self._move_event.clear()
        if not fired:
            return "TIMEOUT"
        if self.abort:
            return "ABORT"
        return "MOVE"

    # ──────────────────────────────────────────
    # LANDED  (AHA™ → Agami)
    # ──────────────────────────────────────────
    def send_landed(self):
        """AHA™: Tab batch complete — Agami may read the active element."""
        self._landed_event.set()

    def wait_for_landed(self, timeout: float = 10.0) -> bool:
        """Agami: block until LANDED or timeout."""
        fired = self._landed_event.wait(timeout=timeout)
        self._landed_event.clear()
        return fired

    # ──────────────────────────────────────────
    # DONE  (AHA™ → Agami)
    # ──────────────────────────────────────────
    def send_done(self):
        """AHA™: payload step finished — Agami may advance."""
        self._done_event.set()

    def wait_for_done(self, timeout: float = 30.0) -> bool:
        """Agami: block until DONE or timeout.
        Agami MUST receive DONE before sending the next MOVE.
        """
        fired = self._done_event.wait(timeout=timeout)
        self._done_event.clear()
        return fired

    # ──────────────────────────────────────────
    # ABORT  (any → all)
    # ──────────────────────────────────────────
    def send_abort(self, reason: str = ""):
        """Any component: unrecoverable failure — stop the whole run."""
        with self._lock:
            self.abort        = True
            self.abort_reason = reason
        # Unblock anyone waiting on any event
        self._move_event.set()
        self._done_event.set()
        self._landed_event.set()

    # ──────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────
    def reset(self):
        """Reset all signals for a fresh run."""
        with self._lock:
            self.abort        = False
            self.abort_reason = ""
            self.green        = False
        self._move_event.clear()
        self._done_event.clear()
        self._landed_event.clear()
        with self.session_lock:
            self.session_steps = []
