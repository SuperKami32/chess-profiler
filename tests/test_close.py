"""Closing engines while Ctrl+C arrives."""

import os
import signal

from src.engine import close_engines
from src.trainer.app import _quit_all
from src.trainer.store import Store


class FakeEngine:
    def __init__(self, interrupt=False, fail=False):
        self.interrupt, self.fail, self.closed = interrupt, fail, False

    def quit(self):
        if self.interrupt:
            os.kill(os.getpid(), signal.SIGINT)
        if self.fail:
            raise RuntimeError("gone")
        self.closed = True


def _check(closer):
    before = signal.getsignal(signal.SIGINT)
    engines = [FakeEngine(), FakeEngine(interrupt=True), FakeEngine(fail=True), FakeEngine()]
    closer(engines)  # must not raise KeyboardInterrupt
    assert [e.closed for e in engines] == [True, True, False, True]
    assert signal.getsignal(signal.SIGINT) is before


def test_close_engines_survives_sigint_during_quit():
    _check(close_engines)


def test_quit_all_survives_sigint_during_quit():
    _check(_quit_all)


def test_store_close_is_safe_to_repeat(tmp_path):
    store = Store(tmp_path / "t.db")
    store.close()
    store.close()
