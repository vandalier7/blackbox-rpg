"""
quests.py - quests, each holding a conversation.

A Quest has an id, a title, a short description and a tui.Conversation.
Starting a quest plays its conversation (the game decides how to show
it). The QuestLog keeps every quest's state and the order conversations
were seen in, for the convo list.

States: "locked" (not started), "active", "done".

Steps: a quest can have a list of Steps, done in order. Each has a goal
(shown in the journal), a check fn(game) -> bool, and lines that get
added to the quest's conversation when it's done (so the talk continues
where it left off). Finishing the last step finishes the quest.

    log = QuestLog(story.QUESTS)
    quest = log.start("opening")      # -> the Quest, now active
    log.finish("opening")
"""

import copy


class QuestMod:
    """A modifier a quest puts on the game while it's active (see mods.py),
    until ends(kind, data) says so. The game reports events like
        ("encounter", {"enemy": name})
        ("drop", {"enemy": name, "drops": {item: n}})
    A quest's leftover mods are removed when the quest finishes."""

    def __init__(self, name, key, fn=None, add=0.0, mul=1.0, ends=None):
        self.name = name
        self.key = key
        self.fn = fn
        self.add = add
        self.mul = mul
        self.ends = ends or (lambda kind, data: False)
        self.on = False


class Step:
    def __init__(self, goal, check, lines=(), mods=(), on_start=None,
                 on_done=None, skip=None, reward_copper=0, reward_items=None):
        """goal: text, or fn(game) -> text (e.g. with a live count).
        lines: list, or fn(game) -> list, added to the talk when done.
        on_start / on_done: optional fn(game) when the step begins / ends.
        skip: optional fn(game) that does what the player would have done
        for this step (QuestLog.skip), so skipping leaves the same state.
        reward_copper / reward_items: metadata for the completion toast;
        the step still grants its own reward as usual."""
        self.goal = goal
        self.check = check          # fn(game) -> True once it's done
        self.lines = lines if callable(lines) else list(lines)
        self.mods = list(mods)      # QuestMods only on while this is the step
        self.on_start = on_start
        self.on_done = on_done
        self.skip = skip
        # Display metadata for rewards granted by this step, not a second payout.
        self.reward_copper = reward_copper
        self.reward_items = dict(reward_items or {})


class Quest:
    paused = None  # Optional predicate(game) that suspends objective checks.

    def __init__(self, id, title, convo, desc="", goal="", steps=(),
                 mods=(), on_start=None, on_finish=None, next=None):
        """convo: tui.Conversation played when the quest starts.
        desc: what it's about (shown in the journal).
        goal: what to do right now (free text until objectives exist).
        on_start / on_finish: optional fn(game) hooks."""
        self.id = id
        self.title = title
        self.convo = convo
        self.desc = desc
        self.goal = goal
        self.on_start = on_start
        self.on_finish = on_finish
        self.steps = list(steps)
        self.mods = list(mods)
        self.next = next            # quest id that starts when this one ends
        self.step = 0               # index of the step being worked on
        self.state = "locked"
        self.game = None            # set when it starts (for live goals)

    def completion_message(self, skipped=False):
        """The completion toast includes the final step's turn-in rewards."""
        import lotus
        lines = [f"Quest done: {self.title}"]
        if self.steps:
            step = self.steps[-1]
            if step.reward_copper:
                lines.append(f"+{lotus.money(step.reward_copper)}")
            lines.extend(f"+{n} {item}" for item, n in step.reward_items.items() if n > 0)
        return "\n".join(lines)

    @property
    def current(self):
        return self.steps[self.step] if self.step < len(self.steps) else None

    @property
    def now(self):
        """What to do right now."""
        s = self.current
        goal = s.goal if s else self.goal
        return goal(self.game) if callable(goal) else goal


class QuestLog:
    def __init__(self, quests):
        # own copies: progress, conversations and mod switches belong to
        # this game, not to the module that defines the quests
        self.quests = {q.id: q for q in copy.deepcopy(list(quests))}
        self.talks = []          # (title, convo) in the order they were seen

    def __getitem__(self, id):
        return self.quests[id]

    def start(self, id, game=None):
        q = self.quests[id]
        if q.state == "locked":
            q.state = "active"
            q.game = game
            if game is not None:
                self._mods_on(game, q, q.mods)
                if q.current:
                    self._mods_on(game, q, q.current.mods)
                    if q.current.on_start:
                        q.current.on_start(game)
                if q.on_start:
                    q.on_start(game)
        return q

    @staticmethod
    def _source(q, m):
        return f"quest:{q.id}:{m.name}"

    def _mods_on(self, game, q, mods):
        for m in mods:
            game.mods.add(m.key, m.add, m.mul, m.fn,
                          source=self._source(q, m))
            m.on = True

    def _mods_off(self, game, q, mods):
        for m in mods:
            if m.on:
                game.mods.remove_source(self._source(q, m))
                m.on = False

    def _all_mods(self, q):
        return q.mods + [m for s in q.steps for m in s.mods]

    def event(self, game, kind, data):
        """Something happened: switch off quest mods that end on it.
        Returns the names of the mods that ended."""
        ended = []
        for q in self.quests.values():
            for m in self._all_mods(q):
                if m.on and m.ends(kind, data):
                    game.mods.remove_source(self._source(q, m))
                    m.on = False
                    ended.append(m.name)
        return ended

    def finish(self, id, game=None):
        q = self.quests[id]
        if q.state != "done":
            q.state = "done"
            if game is not None:
                self._mods_off(game, q, self._all_mods(q))
                if q.on_finish:
                    q.on_finish(game)
        return q

    def skip(self, id, game):
        """Finish a quest as if the player had played it: each step left
        does its skip(game), then ends the normal way (its lines, mods,
        on_done, the next step's on_start), then the quest finishes.
        Returns the quest."""
        q = self.quests[id]
        if q.state != "active":
            return q
        while q.current:
            s = q.current
            if s.skip and not s.check(game):
                s.skip(game)
            q.convo.add(s.lines(game) if callable(s.lines) else s.lines)
            self._mods_off(game, q, s.mods)
            if s.on_done:
                s.on_done(game)
            q.step += 1
            if q.current:
                self._mods_on(game, q, q.current.mods)
                if q.current.on_start:
                    q.current.on_start(game)
        q.convo.seen = True
        self.finish(q.id, game)
        return q

    def check(self, game):
        """Advance active quests whose current step is done.
        Returns the quests that moved (their conversations grew)."""
        moved = []
        for q in self.active():
            if q.paused and q.paused(game):
                continue
            grew = False
            while q.current and q.current.check(game):
                s = q.current
                q.convo.add(s.lines(game) if callable(s.lines) else s.lines)
                self._mods_off(game, q, s.mods)
                if s.on_done:
                    s.on_done(game)
                q.step += 1
                if q.current:
                    self._mods_on(game, q, q.current.mods)
                    if q.current.on_start:
                        q.current.on_start(game)
                grew = True
            if grew:
                moved.append(q)
                if q.current is None and q.steps:
                    self.finish(q.id, game)
        return moved

    def heard(self, title, convo):
        """Remember a conversation for the convo list (once)."""
        if all(c is not convo for _, c in self.talks):
            self.talks.append((title, convo))

    def active(self):
        return [q for q in self.quests.values() if q.state == "active"]

    def done(self):
        return [q for q in self.quests.values() if q.state == "done"]
