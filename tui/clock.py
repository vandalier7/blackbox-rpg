"""tui.clock - the game clock and background jobs."""

import math
import os
import random
import shutil
import sys
import textwrap
import threading
import time

IS_WIN = os.name == "nt"
if IS_WIN:
    import msvcrt
else:
    import select
    import termios
    import tty

from .core import _sfx

# ---------------------------------------------------------------- game clock & jobs

class Clock:
    """Game time in seconds. speed = game seconds per real second
    (speed=60 makes 1 real second one game minute). It only moves while
    the game runs, and can be paused (e.g. in a pause menu)."""

    def __init__(self, speed=1.0, start=0.0):
        self.speed = speed
        self.paused = False
        self._time = start
        self._last = time.monotonic()

    def now(self):
        t = time.monotonic()
        if not self.paused:
            self._time += (t - self._last) * self.speed
        self._last = t
        return self._time

    def pause(self):
        self.now()
        self.paused = True

    def resume(self):
        self.now()
        self.paused = False

    def set(self, game_seconds):
        """Jump to a time, e.g. the clock value from a save file."""
        self.now()
        self._time = game_seconds


game_clock = Clock()
jobs = []          # running background jobs


class Job:
    """Something that takes game time and runs in the background, like
    fusing items at a table. The player can do anything meanwhile.

        fuse = tui.start_job("fusing", 5 * 60, on_done=give_item)
        fuse.progress   0.0 .. 1.0
        fuse.remaining  game seconds left
        fuse.done
        fuse.cancel()

    on_done runs once, from the UI loop, whatever screen is open.
    Keep it light (add the item, show a toast), don't open menus in it.

    Saving: job.to_dict() -> put in your save. Loading:
        tui.start_job(**saved, on_done=give_item)   (picks up where it was)
    """

    def __init__(self, name, seconds, on_done=None, elapsed=0.0,
                 clock=None, data=None):
        self.name = name
        self.seconds = max(1e-6, seconds)
        self.on_done = on_done
        self.clock = clock or game_clock
        self.data = data                   # anything you want to keep with it
        self.started = self.clock.now() - elapsed
        self.cancelled = False
        self._fired = False

    @property
    def elapsed(self):
        return min(self.seconds, self.clock.now() - self.started)

    @property
    def progress(self):
        return max(0.0, min(1.0, self.elapsed / self.seconds))

    @property
    def remaining(self):
        return max(0.0, self.seconds - self.elapsed)

    @property
    def done(self):
        return not self.cancelled and self.progress >= 1.0

    def cancel(self):
        self.cancelled = True
        if self in jobs:
            jobs.remove(self)

    def to_dict(self):
        return {"name": self.name, "seconds": self.seconds,
                "elapsed": self.elapsed, "data": self.data}


def start_job(name, seconds, on_done=None, elapsed=0.0, clock=None,
              data=None):
    """Start a background job (seconds are game seconds). Returns the Job."""
    job = Job(name, seconds, on_done, elapsed, clock, data)
    jobs.append(job)
    return job


def find_job(name):
    """The running job with this name, or None."""
    return next((j for j in jobs if j.name == name), None)


_ticking_jobs = False


def _tick_jobs():
    global _ticking_jobs
    if _ticking_jobs:
        return
    _ticking_jobs = True
    try:
        for job in list(jobs):
            if job.done and not job._fired:
                job._fired = True
                jobs.remove(job)
                _sfx("job_done")
                if job.on_done:
                    job.on_done(job)
    finally:
        _ticking_jobs = False


def format_time(seconds):
    """Game seconds -> '4m 05s' style text."""
    seconds = int(round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"
