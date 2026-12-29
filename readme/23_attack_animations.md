# Making attack animations

What to think about when making or changing one of Clest's attacks. It comes from
the attacks that are already in the game, and from what was tried and thrown out
on the way.

**(rule)** marks a decision of the owner. The rest is what worked so far, and can
be broken for a good reason.

The code is in `window/attacks.py` (poses, slashes, timing, impacts),
`window/debris.py` (dust and chunks) and `realtime.py` (the real-time prototype,
with the sword's directions and its third slash).


## The short version

**Snappy animation means keyframes only. (rule)** Use as few distinct frames
as possible. Cut straight to the next pose. A short arc shows the distance
the weapon covered in that cut. Hold a key pose longer to build anticipation.
Do not fill that time with intermediate angles. This applies to GIFs and gameplay.

For Swordfall, snap directly from ready to point-down with a single arc.
Cut to the raised, point-down windup and pulse the hilt and blade there.
Cut to the planted pose on the first falling strike. No spin or gradual rotation.

1. Three held poses: prepare, hit, recover. Only the slash moves on every frame.
2. The two squishes carry the weight: lean back low, land in a crouch.
3. The slash starts where the blade was and ends where the blade is.
4. The swing goes *through* the enemy, never just up to them.
5. Load slowly, hit almost at once, hold the hit pose for a moment.
6. Heavy weapons get a longer windup, a freeze and a shake. Light ones don't.
7. The last hit of a combo is the biggest one.
8. The motion has to fit the weapon. A sword is controlled, not careless.


## 1. Poses

- **Prepare, hit, recover, one held pose each. (rule)** The fewer frames the better.
- **A pose must be a real pose. (rule)** The same picture moved by a pixel is not one.
  Each should read as a still, without the slash.
- **The squishes carry it. (rule)** Use both in every attack:
  - `low`: she leans back and loads. For the prepare.
  - `dip`: she crouches and lands. For the recovery.
  - Both are drawn by hand. Never overwrite them.
- For the hit she leans *into* it: her body tilts and moves about 5 pixels forward.
- **Don't lean backwards to recover. (rule)** It looks weird.
- **Hands float, there are no arms, and the hand is always visible. (rule)** If a
  hand would land on her face or behind her hair, move it to the side.
- **At rest, a weapon on our right is behind her, one on our left is in front. (rule)**
- **While she attacks, her weapon and slash are drawn in front of enemies. (rule)**
- Prepare and hit should be far apart. The bigger the way between the two poses,
  the stronger the swing feels, because the eye fills in the rest.


## 2. The slash

- **Skill arcs follow the basic attacks across weapons.** Use `attacks.trail`
  or `attacks.swath` at native resolution. Keep the same two flat colors for
  the edge and inside, swapping the inside color for skills with a custom hue.
- **A fat crescent, pointed at both ends. (rule)** Never just a line. It is fattest
  near its front, with a white edge and pale blue on the inside.
- **It follows the blade. (rule)** It starts at the point of the blade in the pose
  before and ends at its point in the hit pose. Remember to add how far the hit
  pose has moved her forward, or it ends about 5 pixels short.
- **It goes through the enemy.** The first try at the sword's middle slash stopped
  at the enemy and felt stuck. It worked once the blade ended on the other side.
- Think of the path in depth. A slash that comes around her far side passes
  *behind* her body, and one on our side passes in front. One that does both is
  drawn in two halves.
- Keep it above the ground. A swing from low behind her is flattened.
- **Effects stay plain. (rule)** White flashes are short. No big shockwaves for
  small weapons.
- Two slashes in one combo must have different shapes. If two look alike, change
  the height or the side they come from.


## 3. Timing

The seconds in the code are at normal speed. **Fights play them 1.5 times as
fast. (rule)** Cutscenes play them as written.

| Part | Seconds in the code | What it does |
| --- | --- | --- |
| Prepare | .16 to .38 | The longer, the heavier |
| Until it lands | .02 to .08 | Has to feel instant |
| The whole hit pose | .18 to .32 | Held, so the eye can read it |
| Recover | .14 to .18 | Short, she settles |
| The slash | .14 to .28 | Gone about when the pose is |

- Slow, then sudden, then still. If the windup and the swing take equally long,
  the hit feels soft.
- The damage, sound, white flash and dust all start at the moment it lands, not
  when the pose appears.
- An effect is already a little under way when its pose appears (.02 seconds), so
  there is never a hit pose with nothing around it.
- If it feels slow, shorten the recovery first. The windup is what gives weight.


## 4. Weight

Weight comes from several small things together. From light to heavy:

| Weapon | Prepare alone | Freeze | Shake (across, down) | What it does to them |
| --- | --- | --- | --- | --- |
| Dual Blades | on the hop over | none | none | knock |
| Sword | .20 | none | none | knock |
| Bare hands | .24 | none | none | knock |
| Spear | .26 | none | none | knock |
| Bow | .26 | .07 | 1.2, .3 | knock |
| Axe | .26 | .12 | 1.8, 1.8 | hop |
| Greatsword | .30 | .14 | 1.2, 2.6 | knock |
| Hammer | .34 | .17 | .8, 3.6 | squash |

- **Freeze:** everything about the hit stands still for a moment. **It belongs to
  heavy hits, together with a shake of the whole screen. (rule)** The Bow has a small one, so
  that the arrow is felt.
- **Shake follows the swing.** A slam shakes down, a sideways swing shakes across.
- **The enemy's reaction** says what kind of hit it was: `knock` for a push, `hop`
  for a cut from below, `squash` for something from above.
- **The long drag (rule):** before a big hit in a combo she slides about 9 to 12
  pixels back, with the weapon stretched out behind her. Axe, Greatsword and
  Hammer do it on both hits, the others only on the final one. An attack on its
  own has no long drag.
- If every hit is heavy, none is. Keep the first ones light.
- The real-time prototype has no knockback **(rule)**, but for what the owner asked for:
  the lunge, and the Spear, which guides whoever it hits onto the line of its thrust and,
  if they are too close, out to its point. She doesn't step back with it (`Fight.shove`).


## 5. Impact

What the hit leaves behind. The numbers are in `IMPACTS`, one line per hit pose.

- **A cut mark** across the enemy, at the same angle as the swing.
- **Sparks and dirt** fly the way the blade was going.
- **Cracks in the ground** are for heavy hits and the last hit of a combo. When she
  misses, the crack lands where the swing went, in that direction.
- **Dust** also comes from her own feet, where she stands.
- **Dust and chunks are a layer of their own (rule):** they bounce, settle and fade,
  and the next hit kicks them again.
- **Whatever lies further up than her feet is drawn behind her. (rule)**
- **Less is more. (rule)** The first version was cut to a quarter. A normal hit
  throws half of what a critical one does.
- **Critical hits:** all of the dirt, a freeze and shake 1.5 times as strong, and
  the bigger number.


## 6. Combos

- **The weapon's own attack is always the final hit. (rule)** New hits go in front of
  it, unless the owner says otherwise. So far there is one exception: the sword
  going up and down, where the last two are swapped.
- The last hit does the most damage and gets the crack. The ones in between sit
  in between.
- Each hit begins where the last one ended. A blade that ended low comes up next.
  If it has to get somewhere else, the windup takes it there.
- Leave out the recovery between hits. There is one, at the end. The Hammer is
  the exception, because it has to feel heavy and clearly slower than the sword
  **(rule)**: on the way back from each swing there is one more held frame, in
  which only the weapon moves and her body is already in the next pose. It comes
  in the recovery, never as a longer damage frame.
- Change the direction from hit to hit: up, around, down.
- In real time, a press during a hit counts for the next one, and the combo
  doesn't repeat a slash if she turns in the middle of it.


## 7. Directions (real time)

The Sword, the Dual Blades and the Hammer have these so far. The other weapons
still swing left and right.

- **Six: left and right, and 60 degrees up and down on each side. (rule)**
- **She doesn't line up with the enemy. (rule)** She only closes the distance.
- **Going up we see her from behind, still turned left or right. (rule)** Going down
  we see her front.
- The poses are the level ones, turned around her middle. Up and down everything
  is a little closer together, because we look at the ground at an angle.
- Turning is only the start. Check every direction by eye: hands that end up on
  her head, blades that point somewhere odd, slashes that cross her face.
- What is overhead stays overhead. A hammer lifted for a smash points up in every
  direction, so its poses are set by hand instead of turned.
- The Hammer's jump smash is in 3D going up and down, and flat going left and
  right. **(rule)** The slash is a wide band that arcs over her head, and the
  hammer is a solid block with a top and two sides in that one frame.
- Everything turns with it: cut mark, dirt, crack, and where the number appears.


## 8. Character of each weapon

| Weapon | How it moves |
| --- | --- |
| Sword | One hand, controlled, clean arcs. A full spin was too careless for it. |
| Dual Blades | Quick, two separate cuts, down and then up. |
| Greatsword | Heavy. She has to heave it, and it carries her around. |
| Axe | Dragged behind her, then ripped up from the ground. |
| Spear | Straight lines: a hook from below, then a level lunge. |
| Hammer | The slowest. Up, across, up again so far that it lifts her, then she jumps and smashes it down. |
| Bow | Leans back to aim. The second arrow is faster than the first. |
| Bare hands | An uppercut, then a straight punch. Small and close. |

A held blade that points straight ahead reads as a stab, so a slash needs an
angle.


## 9. Sound

- The swish plays when the hit pose starts, the hit sound when it lands.
- Every kind of weapon has its own hit sound. A critical hit adds one on top.
- She only shouts now and then, on the first hit.


## 10. Before it goes in

Record the real game display for every GIF, including proposals. See
"Recording combat previews" in `AGENTS.md`.

1. Look at the poses as stills. Can you tell what happens without the slash?
2. Look at single frames around the hit. Does the slash meet the blade?
3. Watch it at real speed as a GIF, on its own and in the whole combo.
4. Check it to the left, to the right, and in every direction it can go.
5. Check a miss, a critical hit, and an enemy standing right in front of her.
6. **The owner sees it as a GIF before it goes into the game. (rule)**

**Enemy attacks stay as they are. (rule)** There will be far too many enemies to give
each one all of this.


## When something feels off

| It feels... | Try |
| --- | --- |
| weak | a longer windup, a bigger way between the poses, a short freeze |
| slow | a shorter recovery, landing sooner |
| stuck | let the blade end past the enemy |
| stiff | use the two squishes, lean into the hit |
| careless | a smaller arc, and she keeps facing the enemy |
| messy | fewer chunks, shorter white flashes |
| disconnected | start the slash at the blade's old point, end it at the new one |
| the same as the last hit | another height or side, or a flatter arc |

## Parries (real time)

- **A parry does nothing but block. (rule)** No damage to her, none to them, no stun.
- **What follows it is a separate part. (rule)** By default that is the final hit of the
  weapon's combo with next to no windup, and that hit stuns. See `Parry` and `Answer`
  in `realtime.py`; `answer=None` leaves only the parry.
- One held pose: the blade across the way the blow comes from, body in `low`.
- **Everything freezes and the ground goes dark. (rule)** Only a small star on the
  blade and a few sparks go on meanwhile. No shockwave, it was too much.
- The star is drawn behind her, so her face and the blade stay clear.
- A weapon that parries needs its pose level, up and down, a line in `PARRIES`
  and its chance in `PARRY`.

## Weapon skills (real time)

- They are in `window/weapon_skills.py`, one `WeaponSkill` each. Most of what a skill
  does is a field there: `lunge`, `knock`, `stun`, `pin`, `pull`, `bleed`, `boon`.
- **Little blood. (rule)** A few small drops and a short reddish moment, never an open wound.
- **A weapon that goes through somebody goes through the middle of their body. (rule)**
  They snap onto it as it hits. Up and down the half on our side is drawn in front of
  them and the other half behind (`SKEWER`, `skewered()`). The weapon keeps its normal
  size, no perspective, and there is no hole.
- **Impale takes everybody in line. (rule)** They all snap onto the spear, and the
  damage rises toward its end: the first takes the least, the last the most (`pierces`, `more`).
- **A pinning hit never kills. (rule)** Whoever would die of it keeps 1 HP until the weapon
  is pulled out, and that kills. After a miss she skips the pull (`Fight.let_go`).
- **Deadeye stops time. (rule)** The world is dimmed and frozen from the button until
  the arrow leaves the bow (`stops_time`), and the hit is always critical. The hand is
  at the quiver for a tenth of a second only, with no arc on its way there; then the
  arrow spins, is nocked and pulled. The poses are those of her self-cast.
- **Reel In pulls her to the enemy, not the enemy to her. (rule)** She holds the throwing
  pose with the axe already in them and the arc it flew; then she is there at once, both
  hands on the handle; then she rips it out, which makes them bleed. Three hits, and only
  the rip kills. Poses, times and damage are in `window/reel_in.py`; the stuck axe is
  drawn by itself (`draw()`), over the enemy, so the poses of the first two hits have none.
- **Ground Slam is for the Greatsword, the Axe and the Hammer. (rule)** Same times, wave and
  stun; the Axe and the Hammer have their own hands and angles (`HANDS`) and come down a
  little nearer to her (`CENTER`), all in `window/ground_slam.py`.
  Up and down the Hammer ends as the solid block of its last combo hit
  (`wield.crushing()`); sideways it keeps its own flat, slanted pose.
- **Aftermath: nothing happens until time goes on. (rule)** The world stands still while the
  point of the spear goes once around her through the ground (`SPIN` puts a spin over her
  head before that): one picture halfway, the arc shows the rest, and only a scratch stays. Then everybody in the
  circle is hit at the same moment, and the dust and dirt race around it (`RACE`). The same
  poses in every direction. All of it is in `window/aftermath.py`.
- **Harpoon pulls the enemy to her, with no rope. (rule)** The spear flies nearly straight, she
  jerks an arm back and they fly to her hands, she grabs the shaft while it is still in them
  (the end of the same step) and rips it out. Three hits, and only the rip kills. Whoever
  cannot be hooked (`Mud.HOOKS`, `Mud.hookable()`) stays where they are: the pull tears the
  spear out of them, which is the second and last hit, and it comes back alone. It has the
  Bow's range, also for finding a target (`Clest.reach()`). Poses, times and damage are in
  `window/harpoon.py`; the spear is drawn by itself (`Cast.draw()`).
- **Hoist: only the overhead lift stops time. (rule)** The stab is in normal time; the world
  stands still while she has them overhead on the spear (`Fight.lifted()`), and goes on as
  they hit the ground on her other side. That hurts them and whoever is there (`CROWD`).
  She turns around for it, so `LANDED` is for the way she looks then. The stab never kills.
  Whoever cannot be lifted (`Mud.LIFTS`, `Mud.liftable()`) stays, time does not stop, and
  the spear is ripped out for the same damage. All of it is in `window/hoist.py`.

- **Home Run** uses Hammer's sideways swing in all six facings. Drop the
  target even on a miss. After the slide, a fresh attack starts pursuit. Freeze on
  contact and dim everyone except Clest and the grounded target. No trail
  during the slide. On resume, hit the whole line together and kick up
  dirt and dust. The wide skid breaks up in scattered opaque patches over
  .9 seconds after a .48 second hold. See `window/home_run.py`.
- **Blood Price** sends a crimson wave from each of the next three empowered
  Greatsword basics. Aim at the target on release, freely across the ground
  plane, while Clest keeps her six facings. Ten frames in .20 seconds.
  The sweep travels flat. The lift and slam cut into the ground, throwing
  dust and leaving skids that clear in scattered patches. Each wave deals
  60% of the empowered swing to enemies the blade missed, once per enemy.
  Each swing that connects with the blade or wave restores 5% of HP at cast
  time, once regardless of target count. Three hits refund the full 15% cost.
  See `window/blood_wave.py` and `Fight.wave_hits`.
- **Fault Line** uses Ground Slam's Hammer poses. For both up and down,
  draw the solid `wield.crushing` head over the contact flash. Keep the
  sideways head flat. From impact the fissure advances at the free aim
  angle in uneven bursts for two seconds, with rumble and shake. Clest
  can act independently. At the endpoint the entire line erupts at once
  with its own rock burst. Check enemy positions then. See `window/fault_line.py`.
- **Seismic Heart** heats the Hammer for eight seconds. A basic hit leaves
  one skid at the main target's feet. After .45s the ground hits enemies
  still in that area for half the swing damage. The fourth swing uses a
  wider five-block cluster. The glow stays on the metal, without cracks.
- **Hammer eruptions** share `window/fault_line.py`'s Rock. Stagger the
  blocks in depth. Keep broad tops, chipped corners and shaded sides.
  Reveal the rigid shapes through uneven lips of soil with loose clods.
  Never scale the height or draw a flat cutoff across the bases.
- **Ricochet** uses the second Bow draw and its 30 ms flight. The arrow
  travels independently after release. No time stop. Six hits including
  the first, with pauses starting at 200 ms and dropping by 20 ms per
  bounce down to 80 ms. Search within 120 ground pixels of each impact.
  Favor untouched targets, never the previous one.
  Alternate Sword rise and cut contacts under the gold trail and star.
  Pitch the regular Bow impact up 50 cents per bounce, with no chime.
  See `window/ricochet.py` and `Fight.update_ricochet`.
- **Hunter's Mark** draws for one live second. Reuse Deadeye's poses
  without the arrow spin. A borderless 16 by 1 pixel bar fills above
  Clest. One key press starts it and only
  damage cancels the draw. At full charge
  fire automatically with Deadeye's contact effects and normal crit odds.
  A hit marks the enemy for six seconds, bypassing accuracy rolls while
  keeping range and contact checks. See `window/hunters_mark.py`.
- **Arrow Rain** freezes combat for the upward draw only. Brace low, sweep
  overhead, then lean back with the tips flexed and the string pulled
  to her cheek. Snap the draw hand down on release. Release one
  arrow, then let Clest act freely. Four arrows fall at 0.5, 1, 1.5
  and 2 seconds. Vary the descent 6 to 12 degrees from vertical. Use
  Deadeye's flight and impact weight with independent critical rolls.
  Pick a live enemy in Bow range for each drop, favoring Hunter's Mark.
  Skip empty drops. See `window/arrow_rain.py` and `Fight.rain_hits`.
