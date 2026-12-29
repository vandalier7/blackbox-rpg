# Clest & Pine

## The animation pipeline

The owner designed this, one verdict at a time, over every weapon, skill and
effect in the game. It is the taste behind the work. For the how-to (numbers,
code, per-weapon rules) read `readme/23_attack_animations.md` before making any
combat preview, GIF or gameplay animation, and keep that guide up to date.

Quotes are the owner's own words. **(inferred)** marks a principle nobody said
out loud: it was read from what they kept and what they threw out. When the owner
contradicts anything here, the owner is right, and this section gets changed.

### The heart of it

**Snappy animation. Keyframes only. Few frames. Show big motions with arcs.**

An animation is a few strong pictures, not a movement. Load it slowly, let it
land at once, hold it so it can be read. The squish gives it weight, the arc
shows the way it went, and the player's eye draws the rest.

### Motion

1. **The fewest frames that still read.** "the lower frame count the better".
   Cut directly between held poses: no in-between weapon angles, no body
   interpolation. When something feels slow, take a frame out before touching
   anything else. A full circle needs one picture halfway.
2. **Every frame has a job.** "the two squish frames are carrying / its all
   fricking purpose". A pose must read as a still. The same picture moved by a
   pixel is not a pose.
3. **The squish carries the weight.** Lean back low to load, crouch to land. It
   replaces frames: "fewest frames possible. let the squish carry". Use the
   owner's own drawings for it as they are.
4. **The body is still, the arc moves.** The arc is what connects two poses: a fat
   crescent, pointed at both ends, from where the weapon's tip was to where it is
   now. "the arc is just a line / its kinda weird". If it doesn't meet the
   weapon, it is wrong. A swing goes through the enemy and never stops at them.
5. **Arrive, don't travel.** "she basically does a pose and the axe is already on
   the enemy, with a rendered arc to show how it got there". Throws, lunges and
   rams are a pose, a cut and an arc.
6. **Slow is for the load, never for the strike.** Extra time goes into the
   windup, the draw, the drag back and the recovery. Heavy means "an extra frame or
   two / an overshoot on point and some effort in recovery". The hit itself is
   instant, and its frame is never made longer to add weight.
7. **A pause is a beat, not a wait.** "keep the pause but dont hang in that pose
   too long". Leave out motion that only leads up to the interesting part.

### Impact

8. **Stillness makes the hit.** Heavy hits freeze and shake the whole screen, light
   ones don't. If everything is heavy, nothing is.
9. **Stopped time is for the showpiece.** The world stops for the part worth
   staring at and goes on at the moment of the hit. Set it up in silence, then
   let everything land together: "on time resume, it deals damage and only then
   does the trail of clouds and debris happen". Ordinary parts of the same skill
   stay in normal time.
10. **Cause before result.** The effect and its sound come first. Only then the
    status, the icon and the message.
11. **The finisher is earned.** Hits build up, the last one is the biggest. A
    weapon's own attack stays the final hit and new hits go in front of it. If an
    early hit would kill, "dont actually kill / let the pull kill".
12. **Flashes are short, dust stays.** White flashes vanish at once. Dust and
    chunks live on their own layer: they get kicked around, settle, then fade.

### Restraint

13. **Flashy in the pose, quiet in the effect. (inferred)** When asked for more, make
    the pose, the timing or the freeze stronger before adding light or particles.
    "that's too flashy", "too much a shockwave" and "half it again" were all about
    effects. The poses were told to go further: "a bit more crouch", "pull it back
    further".
14. **One clear shape, not scattered bits.** Effects follow the outline of the
    character they play on, keep the face clear, and use a color that fits.
15. **Take away first. (inferred)** Most corrections removed something: an arc, a hole,
    a rope, a spin, a frame, a sound. If a part can go and the move still reads,
    it goes.
16. **Few sounds, and the game's own.** "too chimey", "too soundy". One sound at the
    moment that matters beats a sound for every step. Heavy things sound blunt.

### Body and weapon

17. **Each weapon has a character.** The motion has to suit it. A full spin
    "doesnt fit the sword. its too careless", the Hammer is noticeably slower than
    the Sword, the Greatsword is a load to be lifted, the Spear gets the show.
18. **It is stylized, but it has to make sense.** Hands really hold the handle, two
    of them on a heavy hit. The hand is always visible. What is lower on the
    ground is drawn in front, except that her weapon and slash go over enemies
    while she attacks. A weapon goes through the center of a body.
19. **Move the enemy to fit the pose. (inferred)** They snap to the center of the spear,
    slide onto its line and get pushed out to its point, so that the picture is
    always right. Don't bend her pose to fit the enemy.
20. **Fake depth only where it helps.** The Hammer is solid in one frame, seen from
    an angle. The spear needed no perspective: "it pierces thru the projected
    center".
21. **A direction is a new picture. (inferred)** Turn the poses to start with, then fix
    up and down by eye until they look as deliberate as sideways.
22. **It is pixel art.** Stay on the native pixel grid, at low frame rates. Smooth
    motion looks wrong here: "its too high fps".

### Arcs, scratches and dust

None of these are pictures. Code draws them pixel by pixel, on the art grid, so a
new move costs a few numbers instead of new frames. Use these tools, don't write
new ones. The numbers here are the ones that were approved.

**Arcs** (`window/attacks.py`)

- `trail(tip0, tip1, turn, thick, middle)` is the normal choice. `tip0` is where the
  weapon's tip was in the pose before, `tip1` where it is now, `turn` is 1 for
  clockwise and -1 for the other way, `middle` is what it swings around. Take both
  tips from the poses, never by eye, and count in how far she moved.
- `swath(t, spots, slow, fade, quick)` is for a path that isn't a simple swing: a
  circle on the ground, a band over her head. You give the path, it gives the
  body. Both make the same shape: pointed at both ends, fattest close to the
  blade, white edge, pale blue inside.
- **Thickness is weight.** About 4 to 5 for light weapons, 7 to 8 for heavy ones, 11 to
  13 only for the huge lifts.
- **It opens faster than it closes.** It is already a third drawn when the pose
  appears, reaches the tip in about .05 to .09 seconds, and then its tail
  catches up. All of it is gone in about .2, while she still holds the pose.
- **Wrap it around her.** The far half goes behind her (`under=True`), the near half
  in front. Use `flat` to keep a low swing above the ground.
- One arc per cut between two poses. Leave it out where nothing swings, like a hand
  reaching for the quiver.

**The ground scratch** (`Wake` in `window/aftermath.py`, the owner: "CLEAN")

- It is one dark pixel line with one light earth line right under it. That single
  lit edge makes it look cut into the ground. No glow, no crack, no wide trail.
- It lies on the flattened circle the spear's point really follows, and it grows
  only as far as the point has come. With the arc on top, it proves that the
  point touched the ground.
- **It is the quiet before the hit.** While time stands still there is only the
  scratch: no dust, no damage. It promises what is about to happen.
- When time goes on, the dirt bursts out along it in the order the point went, the
  whole circle in .13 seconds, thrown outward and along with the swing.
- It goes away pixel by pixel, in scattered order, in under a second. It is not
  faded as a whole.
- Use it only when a weapon is really dragged through the ground, never as
  decoration.

**Dust and debris** (`window/debris.py`; `Dirt`, `Chip` and `Puff` in `realtime.py`)

- Fill in one `Impact` per hit pose in `IMPACTS`: `earth` is how many chunks, `slam`
  how hard the ground takes it, `dust` what she kicks up behind her own feet.
  In battle `burst()` throws the chunks along `way` and `spread`. In real time
  `throw()` spreads them over the ground, away from her feet.
- **The dirt tells the direction and the weight.** It flies the way the weapon went.
  2 to 5 chunks for light hits, 6 to 10 for heavy ones. Only a `slam` cracks the
  ground.
- **Half for a normal hit, all of it for a critical one** (`CALM`). That comes after the
  owner halved it twice, so don't creep back up.
- **It outlives the hit.** Chunks bounce, roll, lie there, then fade. Clouds swell,
  slow down and get holes instead of only turning clear. The next hit kicks up
  whatever still lies around, which is what makes the ground feel real.
- Chunks are plain squares of 2 or 3 pixels in three earth colors. Clouds are lit
  from above.
- Whatever lies further up than somebody's feet is drawn behind them. Cracks are
  under everyone.
- It starts at the moment of the hit, after a freeze or stopped time, never before.

### Recording combat previews

**Always record the in-game renderer.** For RTB, stage the encounter in
`realtime.Fight`, trigger the actual skill, run `Fight.update` and `Fight.draw`,
and capture the game's display. Use the actual meadow, actors, hit effects,
damage rolls, damage numbers, timing, camera, shake and draw order. Never
substitute a mock background, hand-set numbers, overlay text or a separate
animation renderer. Headless capture, deterministic inputs, cropping and
nearest-neighbor scaling are fine. For a proposal, use a temporary build of
the game until the move is approved. Check the exported frames against play.

### How we work on one

1. **One move at a time, sideways first, as a GIF at real speed.** Combos are shown
   next to the single attack. The owner judges the motion, so show it, don't
   describe it.
2. **Change only what was named.** Everything else in the move is approved. When
   it isn't clear which part they mean, look at the last GIF before guessing.
3. **If words don't get there, show variants side by side** and let them point.
   After two misses, bring a new idea instead of a third version. **(inferred)**
4. **"lock it", "next" or "push it" is a yes.** Finish up and down, then put it in
   the game on their PC (not GitHub), unless they say to hold it. What is locked
   is not touched again.
5. **"no need to film" means go straight to the game.** They test it by playing, and
   the feel in play can overturn what the GIF showed.
6. **Build from what exists.** Reuse her poses, arcs, sounds and effects, and keep
   every new piece modular, so other moves and cutscenes can use it.
7. **Say which choices were yours**: names, damage, cooldowns, sounds. Then they are
   easy to change.
8. **Enemy attacks stay as they are.** This much work is for Clest.

### Always on

Keep the standard particles and randomized slash or blunt impact on damaging
skill hits, including previews, unless the owner asks to remove them. Layer
skill-specific effects on top of the normal contact effects.

### Before showing it

- Does every pose read as a still, without the slash?
- Which frame could go? Which effect could go?
- Does the arc start and end at the weapon's tip?
- Is the load slow, the hit instant, and the last hit the biggest?
- Would you know the weapon from the motion alone?

## Terminal UI guidelines

When adding or modifying screens, design for the existing character-cell
interface, not a web dashboard.

- Establish a clear reading order. Center screen and section titles; keep
  explanatory text and item names left-aligned, quantities right-aligned.
- Give related elements a common alignment and a small gap. Separate
  unrelated groups with a larger gap or a subtle rule, not gratuitous boxes.
- Cap the readable width of a group (e.g. stat gauges, patch lists); do not
  spread short labels and values across an ultrawide terminal. Center the
  bounded dashboard on large terminals and shrink gracefully on small ones.
- Keep consistent one-cell panel gutters and internal padding where space
  allows. Do not clip names, values, controls or quest instructions.
- Use semantic colors: yellow for navigational emphasis, red for enemies,
  existing rarity colors for items, and existing HP/SP/MP colors for gauges.
  Never reveal an undiscovered item's rarity by coloring a placeholder.
- The main quest stays at the bottom of the Info panel. The map/travel view
  fills the central region while preserving the surrounding navigation.
- Center wait bars, completion reports, and their encounter choices on the
  outermost screen frame (both axes), not on the map, party, or Info columns.
- Big screens come in three sizes, all in screen_sizes.py. Never invent a
  fourth: full (whole window) for skill webs, black narration screens and
  conversations; window (centered, up to 91x26) for cook, craft, crucible,
  enchant, consume, attributes, loadouts and help; frame (centered, up to
  138x44) for everything else.
- Use GameScreen._cols for the main screen, map, battle and action geometry.
  Anchor floating menus to the dashboard, and keep gameplay unchanged.
- Inspect actual composed terminal cells (Screen._compose) at 80×24,
  120×40 and a wide size such as 166×42. Test resizing, long labels, active
  quests, unknown entries, full inventories and buffed characters. Run
  `python -m unittest discover -s tests -v` before committing.

- Keep function-key shortcuts hidden. Never list or teach them in the UI,
  help, tutorials, notifications, or player documentation.
