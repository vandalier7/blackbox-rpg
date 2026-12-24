# Clest & Pine – terminal UI guidelines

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
