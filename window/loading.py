"""Pictures made ahead of time, in a thread of their own.

The game says what may come next (Window.prepare) and the loader makes those
pictures while you play. A new list from the same place replaces the old one,
so what you no longer look at is dropped after the piece at hand. Only
pictures are made here, from items that are already filled in: nothing in this
file knows the game or its world.
"""
import threading
import time
from collections import OrderedDict

MADE_OF = ("land", "town", "world", "scene", "arena", "home", "stage", "slots")    # the kinds that take time to make


class Shelf:
    """Keeps the newest `limit` pictures; both threads may use it."""

    def __init__(self, limit):
        self.limit, self.kept, self.lock = limit, OrderedDict(), threading.Lock()

    def __len__(self):
        return len(self.kept)

    def get(self, key):
        with self.lock:
            if key in self.kept:
                self.kept.move_to_end(key)
                return self.kept[key]

    def put(self, key, value):
        with self.lock:
            self.kept[key] = value
            self.kept.move_to_end(key)
            while len(self.kept) > self.limit:
                self.kept.popitem(last=False)
        return value


class Loader:
    def __init__(self, painter):
        self.painter = painter
        self.done = Shelf(400)               # what each finished item was made of
        self.wanted = {}                     # who asked -> [(item, size)]
        self.urgent = []                     # what the window is waiting for
        self.wake = threading.Condition()
        self.closed = False
        painter.open()
        threading.Thread(target=self.work, name="pictures", daemon=True).start()

    def close(self):
        with self.wake:
            self.closed = True
            self.wake.notify()

    def prepare(self, who, items):
        """What `who` may need soon, the likeliest first: [(item, (columns, rows))]."""
        with self.wake:
            self.wanted[who] = list(items)
            self.wake.notify()

    def made(self, item, size):
        """Whether an item's pictures are there. One that has no usable sign
        can't be made ahead: the window draws it on the spot."""
        try:
            return self.done.get(self.painter.sign(item, size))
        except Exception:
            return True

    def ready(self, scene):
        """Whether a scene can be drawn without making anything. If not, what
        it lacks comes before everything else."""
        missing = [(item, (w, h)) for (_, _, w, h), items in scene.hosts for item in items
                   if item["kind"] in MADE_OF and not self.made(item, (w, h))]
        with self.wake:
            self.urgent = missing
            if missing:
                self.wake.notify()
        return not missing

    def next(self):
        """The next (item, size, sign, is urgent) to make, or None."""
        for items, urgent in ((self.urgent, True), *((items, False) for items in self.wanted.values())):
            while items:
                item, size = items[0]
                try:
                    sign = self.painter.sign(item, size)
                    if not self.done.get(sign):
                        return item, size, sign, urgent
                except Exception:            # not a picture that can be made: leave it out
                    pass
                items.pop(0)

    def work(self):
        while True:
            with self.wake:
                job = self.next()
                while job is None and not self.closed:
                    self.wake.wait()
                    job = self.next()
                if self.closed:
                    return
            item, size, sign, urgent = job
            try:
                for _ in self.painter.prepare(item, size):
                    if self.closed:
                        return
                    if not urgent:
                        time.sleep(.002)     # the screen comes first
                        with self.wake:
                            if self.urgent or not any(items and items[0][0] is item for items in self.wanted.values()):
                                break        # (its finished pieces are kept)
                else:
                    self.done.put(sign, True)
            except Exception:                # then the window tries, and shows what's wrong
                self.done.put(sign, True)
