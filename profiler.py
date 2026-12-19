"""profiler.py - press F12 in the game to start profiling.

F12 toggles it (a toast says "Profiler active" / "Profiler stopped").
While it runs it records:
  - every rendered frame: time to build it, time to write it to the
    console, and how many characters it sent;
  - a cProfile of the game's Python code (the main thread and the
    background render thread).
When Python exits, the screen is cleared and the report is printed.

Standard library only. Nothing is recorded until F12 is pressed.
"""
import atexit
import cProfile
import io
import os
import pstats
import sys
import threading
import time

_active = False
_registered = False
_profiles = {}            # thread id -> cProfile.Profile (pre-3.12 Pythons)
_frames = []              # (build seconds, write seconds, chars)
_spans = []               # (start, end) of each active stretch
_lock = threading.Lock()


def active():
    return _active


def toggle(screen=None):
    """F12: start or stop, with a toast."""
    if _active:
        stop()
        message, color = "Profiler stopped", "yellow"
    else:
        start()
        message, color = "Profiler active", "green"
    if screen is not None:
        try:
            from tui.popups import toast
            toast(screen, message, seconds=1.5, border_color=color)
        except Exception:
            pass


def start():
    global _active, _registered
    if _active:
        return
    _active = True
    _spans.append([time.perf_counter(), None])
    if not _registered:
        atexit.register(report)
        _registered = True
    _enable_here()


def stop():
    global _active
    if not _active:
        return
    _active = False
    _spans[-1][1] = time.perf_counter()
    _disable_here()


GLOBAL = sys.version_info >= (3, 12)   # one profile sees every thread


def _enable_here():
    """Start (or resume) profiling. 3.12+: one profile for every thread;
    older Pythons: one per thread, each resumed in its own thread."""
    key = "all" if GLOBAL else threading.get_ident()
    with _lock:
        prof = _profiles.get(key)
        if prof is None:
            prof = _profiles[key] = cProfile.Profile()
        try:
            prof.enable()
        except ValueError:          # already running
            pass


def _disable_here():
    key = "all" if GLOBAL else threading.get_ident()
    with _lock:
        prof = _profiles.get(key)
        if prof is not None:
            prof.disable()


def thread_tick():
    """Called by the background render thread each tick: on older
    Pythons it follows the on/off state for that thread."""
    if GLOBAL:
        return
    if _active:
        _enable_here()
    else:
        _disable_here()


def record_frame(build, write, chars):
    if _active:
        _frames.append((build, write, chars))


# ---------------------------------------------------------------- report

def _ms(values):
    if not values:
        return "-"
    values = sorted(values)
    avg = sum(values) / len(values)
    p95 = values[min(len(values) - 1, int(len(values) * 0.95))]
    return f"avg {avg * 1000:6.2f}  p95 {p95 * 1000:6.2f}  max {values[-1] * 1000:6.2f} ms"


IDLE = ("time.sleep", "method 'wait'", "method 'acquire'", "kbhit", "getwch",
        "select.select")
IDLE_FUNCS = {"wait", "_wait_for_tstate_lock", "join", "read_key", "_read_key",
              "run", "_run", "_bootstrap", "_bootstrap_inner"}


def report():
    """Clear the screen and print what was gathered."""
    if _active:
        stop()
    for prof in list(_profiles.values()):
        try:
            prof.disable()
        except Exception:
            pass
    if not _spans:
        return
    try:
        sys.stdout.write("\033[0m\033[?7h\033[?25h")
        sys.stdout.flush()
    except Exception:
        pass
    os.system("cls" if os.name == "nt" else "clear")
    seconds = sum((end or time.perf_counter()) - start for start, end in _spans)
    out = []
    add = out.append
    add("=" * 78)
    add(" PROFILER REPORT")
    add("=" * 78)
    add(f" Profiled for {seconds:.2f} s ({len(_spans)} stretch"
        f"{'es' if len(_spans) != 1 else ''})")
    add("")
    add(" RENDERING")
    n = len(_frames)
    if n:
        builds = [f[0] for f in _frames]
        writes = [f[1] for f in _frames]
        chars = [f[2] for f in _frames]
        busy = sum(builds) + sum(writes)
        add(f"   frames drawn      {n}  ({n / max(seconds, 1e-9):.1f} per second)")
        add(f"   build frame       {_ms(builds)}")
        add(f"   write to console  {_ms(writes)}")
        add(f"   chars per frame   avg {sum(chars) / n:7.0f}   max {max(chars):7d}")
        add(f"   time rendering    {busy:.2f} s = {100 * busy / max(seconds, 1e-9):.1f}% of the profiled time")
        slow = sorted(_frames, key=lambda f: f[0] + f[1], reverse=True)[:5]
        add("   slowest frames    " + ", ".join(
            f"{(b + w) * 1000:.1f} ms ({c} chars)" for b, w, c in slow))
    else:
        add("   no frames were drawn while profiling")
    add("")
    profs = [p for p in _profiles.values()]
    if profs:
        stats = None
        for prof in profs:
            try:
                stats = pstats.Stats(prof) if stats is None else stats.add(prof)
            except TypeError:       # a profile that never collected anything
                continue
        if stats is not None:
            stats.strip_dirs()
            # leave out time spent waiting (for keys, the next tick...)
            for key in list(stats.stats):
                if key[2] in IDLE_FUNCS or any(word in key[2] for word in IDLE):
                    del stats.stats[key]
            add(" Python time, waiting for keys and idle sleeps left out.")
            add("")
            add(" (cProfile slows small functions down, so their times read high.)")
            add("")
            for title, key, count in (("OWN TIME (where the time is spent)", "tottime", 35),
                                      ("INCLUDING CALLS (what it was spent for)", "cumulative", 35)):
                buf = io.StringIO()
                stats.stream = buf
                stats.sort_stats(key).print_stats(count)
                text = buf.getvalue()
                start = text.find("   ncalls")
                body = text[start:] if start >= 0 else text
                add(" " + title)
                add(body.rstrip())
                add("")
    report_text = "\n".join(out)
    print(report_text)
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profile_report.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(report_text + "\n")
        print(f"\n(saved to {path})")
    except Exception:
        pass
    try:
        if sys.stdin and sys.stdin.isatty():
            input("\nPress Enter to close.")
    except Exception:
        pass
