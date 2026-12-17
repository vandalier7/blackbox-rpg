"""Demo of tui.py - run: python demo.py
w/s or arrows to move, enter or space to select, esc or q to go back."""

import random
import time

import game
import sound
import tui
import worldmap

tui.game_clock.speed = 60   # 1 real second = 1 game minute (for the demo)
sound.init()        # does nothing if pygame isn't installed
sound.attach(tui)   # UI sounds: menu moves, typing, shakes...

with tui.Terminal() as scr:
    # bottom layer: full-screen background that follows the window size
    bg = tui.Panel(scr, 0, 0, 1, 1, title="Clest & Pine",
                   border="double", border_color="yellow",
                   layout=lambda cols, rows: (0, 0, cols, rows),
                   on_draw=lambda p: p.write(
                       p.ih - 1, "w/s: move   enter: select   esc: back",
                       fg="gray", align="center"))

    # description panel that the menus write into
    desc = tui.Panel(scr, 30, 2, 34, 6, title="Info", border="round",
                     border_color="gray")

    def hunt():
        tui.notify(scr, "Clest hunted a Grass Sprite.\nGained 25 EXP!",
                   title="Hunt", border_color="green")

    def bag():
        items = tui.Menu(scr, 6, 4, 22, 7, title="Bag", border_color="cyan",
                         desc_panel=desc, options=[
            tui.Option("Toasted Radish x3", desc="Tastes like radishes, so let's call it that."),
            tui.Option("Wood x12", desc="A chunky portion of a felled tree."),
            tui.Option("Muddle Residue x2", desc="A thick brown sludge. It smells kinda sweet?"),
            tui.Option("Grass Essence x1", desc="A blade of grass. Faintly glows in the dark."),
            tui.Option("Apprentice Sword", desc="Reluctantly does its job."),
            tui.Option("Back", lambda: -1, desc="Close the bag."),
        ])
        items.run()

    def rename():
        name = tui.text_input(scr, "New name for the Seeker:", max_len=10)
        if name is not None:
            tui.notify(scr, f"The Seeker is now called {name}.")

    def stack():
        # three overlapping panels, each removed by a keypress
        colors = ["red", "green", "magenta"]
        panels = []
        for i, c in enumerate(colors):
            p = tui.Panel(scr, 10 + i * 6, 6 + i * 2, 26, 7,
                          title=f"Layer {i + 1}", border_color=c)
            p.write(1, f"I'm layer {i + 1}.", fg=c, align="center")
            p.write(3, "press a key", fg="gray", align="center")
            panels.append(p)
        for p in reversed(panels):
            scr.render()
            while tui.read_key() == "resize":
                scr.render()
            p.close()
        scr.render()

    def show_image(mode, path="images/heart.png", name="Heart", scale=2):
        # loads the PNG and fits a panel around it, same background as the UI
        # files named name-N.png are N-frame animations and play by themselves
        p = tui.image_panel(scr, path, title=f"{name} ({mode})",
                            scale=scale, mode=mode, padding=1, border="round",
                            border_color="red")
        scr.render()
        while tui.read_key() == "resize":
            scr.render()
        p.close()
        scr.render()

    def sprite():
        tui.Menu(scr, 6, 9, 20, 7, title="Mode", border_color="red",
                 desc_panel=desc, options=[
            tui.Option("Greyscale", lambda: show_image("grey"),
                       desc="Black, grey and white. The default."),
            tui.Option("Black & white", lambda: show_image("bw"),
                       desc="Only black and white."),
            tui.Option("Full color", lambda: show_image("color"),
                       desc="The image's real colors."),
            tui.Option("Animated", lambda: show_image(
                "grey", "images/test-4.png", "test-4", 2),
                desc="test-4.png: 4 frames side by side, 100 ms each."),
            tui.Option("Back", lambda: -1, desc="Close."),
        ]).run()

    def bars():
        stats = tui.Panel(scr, 30, 9, 40, 7, title="Clest", border="round",
                          border_color="yellow")
        hp = stats.bar(0, 100, 100, label="HP", fg="green")
        sp = stats.bar(2, 70, 100, label="SP", fg="yellow")
        mp = stats.bar(4, 30, 50, label="MP", fg="cyan", style="blocks")

        def hit():
            hp.set(hp.value - random.randint(8, 25))
            stats.shake()

        def heal():
            hp.set(hp.value + 30)
            sp.set(sp.value - 10)

        tui.Menu(scr, 6, 9, 20, 6, title="Bars & shake",
                 border_color="green", desc_panel=desc, options=[
            tui.Option("Take a hit", hit, desc="HP drops, the lost chunk lingers, the panel shakes."),
            tui.Option("Heal", heal, desc="Eat a toasted radish. Costs SP."),
            tui.Option("Mana", lambda: mp.set(mp.value + 7 if mp.value < 50 else 0),
                       desc="Blocks style bar."),
            tui.Option("Back", lambda: -1, desc="Close."),
        ]).run()
        stats.close()
        scr.render()

    def sounds():
        opts = [tui.Option(name, (lambda n=name: sound.play(n)),
                           desc=f"Built-in sound '{name}'.")
                for name in sound.PRESETS]
        opts.append(tui.Option("Mute / unmute",
                               lambda: tui.notify(scr, "Muted." if sound.toggle_mute()
                                                  else "Sound on."),
                               desc="Toggle all sound."))
        opts.append(tui.Option("Back", lambda: -1, desc="Close."))
        if not sound.available():
            tui.notify(scr, "No audio. Install pygame:\npip install pygame",
                       title="Sound")
            return
        tui.Menu(scr, 6, 6, 20, 15, title="Sounds", border_color="magenta",
                 desc_panel=desc, options=opts).run()

    def tabs():
        def say(text):
            return lambda: tui.notify(scr, text)

        bag = tui.TabbedMenu(scr, 22, 8, 44, 11, title="Pine's Bag",
                             border_color="cyan", desc_panel=desc, tabs=[
            tui.Tab("Items", [
                tui.ItemOption("Toasted Radish", "Food", 3,
                               say("Clest eats a radish. Monster food."),
                               rarity="Trash",
                               desc="Tastes like radishes, so let's call it that."),
                tui.ItemOption("Mud Cake", "Food", 1, say("Surprisingly sweet."),
                               rarity="Common", desc="Restores 10 HP and 30 SP."),
                tui.ItemOption("Health Potion", "Potion", 2, say("+40 HP"),
                               rarity="Uncommon",
                               desc="A vial of revitalizing liquid."),
            ]),
            tui.Tab("Gear", [
                tui.ItemOption("Apprentice Sword", "Weapon", None, say("Equipped."),
                               rarity="Common", desc="Reluctantly does its job."),
                tui.ItemOption("Sandals", "Legs", None, say("Equipped."),
                               rarity="Rare", desc="A pair of sandals."),
                tui.ItemOption("Old Crown", "Head", None, say("Heavy."),
                               rarity="Legendary", desc="Whose was this?"),
                tui.ItemOption("Boots", "Legs", None, desc="A pair of boots.",
                               rarity="Common", enabled=False),
            ]),
            tui.Tab("Loot", [
                tui.ItemOption("Grass Essence", "Material", 4, rarity="Trash",
                               desc="Faintly glows in the dark."),
                tui.ItemOption("Flower Petal", "Material", 2, rarity="Trash",
                               desc="Pulsates with pink light."),
                tui.ItemOption("Muddle Residue", "Material", 5, rarity="Common",
                               desc="It smells kinda sweet?"),
                tui.ItemOption("Wood", "Material", 12, rarity="Common",
                               desc="A chunky portion of a felled tree."),
                tui.ItemOption("Glowing Bulb", "Key Item", 1, rarity="Epic",
                               desc="Rarity shows only as color."),
                tui.Option("Back", lambda: -1, desc="Close the bag."),
            ]),
        ])
        bag.run()

    def actions():
        bar = tui.HMenu(scr, 8, 15, 60, 3, title="Battle", border_color="red",
                        desc_panel=desc, options=[
            tui.Option("Attack", lambda: tui.notify(scr, "Clest slashed!"),
                       desc="Swing the Apprentice Sword."),
            tui.Option("Skill", desc="Not learned yet.", enabled=False),
            tui.Option("Item", desc="Use something from the bag."),
            tui.Option("Pine", desc="Ask Pine for help."),
            tui.Option("Run", lambda: -1, desc="Leave the fight."),
        ])
        bar.run()

    def waits():
        tui.wait(scr, "building", seconds=2.0)
        tui.wait(scr, "cooking", seconds=1.5, title="Pine", done_text="done!",
                 fill_fg="cyan", slots=4)
        # resume: a 4 second job that's already 70% done takes 1.2 seconds
        tui.wait(scr, "resuming", seconds=4.0, start=0.7, title="70% done")

    def fusion():
        def fuse():
            if tui.find_job("fuse"):
                tui.notify(scr, "The table is already busy.")
                return

            def finished(job):
                # runs on its own, whatever menu is open at the time
                tui.toast(scr, "Fusion done!\nGot: Mud Cake", title="Table")

            tui.start_job("fuse", 5 * 60, on_done=finished)   # 5 game minutes
            tui.toast(scr, "Fusing started. Go do stuff.",
                      border_color="yellow")

        def check():
            job = tui.find_job("fuse")
            if job is None:
                tui.notify(scr, "Nothing on the table.")
                return
            w, h = 40, 8
            view = tui.Panel(scr, 0, 0, w, h, title="Fusion table",
                             border_color="yellow",
                             layout=lambda c, r: ((c - w) // 2, (r - h) // 2, w, h))
            view.wait_bar(0, "fusing", job=job)      # follows the job
            shown = {"text": None}

            def time_left(now):
                text = "done!" if job.done else \
                    f"{tui.format_time(job.remaining)} left (game time)"
                if text == shown["text"]:
                    return False
                shown["text"] = text
                view.write(4, " " * view.iw)
                view.write(4, text, align="center")
                return True

            view.add_ticker(time_left)
            view.write(5, "any key: step away", fg="gray", align="center")
            while tui.read_key() == "resize":
                pass
            view.close()        # the job keeps going without the panel
            scr.render()

        tui.Menu(scr, 6, 12, 22, 5, title="Fusion table", border_color="yellow",
                 desc_panel=desc, options=[
            tui.Option("Fuse items", fuse, desc="Takes 5 game minutes. Do other things meanwhile."),
            tui.Option("Check table", check, desc="Watch the progress. Leave whenever."),
            tui.Option("Back", lambda: -1, desc="Close. Fusing continues."),
        ]).run()

    def busy():
        # the game "freezes" for 3 seconds (no read_key, just sleeping),
        # but the background thread keeps the animation and toast going
        p = tui.image_panel(scr, "images/grass_bounce-4.png", mode="color",
                            title="busy for 3s", border="round",
                            border_color="magenta")
        tui.toast(scr, "Game code is sleeping.\nStill animating!", seconds=2)
        time.sleep(3)
        p.close()
        scr.render()

    world = game.new_world()     # kept between visits, so discovery is remembered

    def world_map():
        worldmap.MapPanel(scr, world).run()

    pine = tui.Speaker("Pine", side="left", color="cyan")      # Keeper
    clest = tui.Speaker("Clest", side="right", color="yellow")  # Seeker
    opening = tui.Conversation([
        "An adventurer pair walks down the city streets, the sunset casting "
        "a warm orange on everything.",
        (pine, "Shithead, I'm saying, we don't have money!"),
        "This is Pine, an extremely rare male Keeper.",
        (clest, "We DO have money! I saw it! You still have a few coins in there!"),
        "And this is Clest, another extremely rare creature: a female Seeker.",
        (pine, "That's the last few coins we have! We need to buy you a weapon "
               "because you lost your previous dagger!"),
        (clest, "And that's MY fault? You're supposed to be keeping it! "
                "You're the KEEPER here!"),
        (pine, "Good point.¥"),
        (pine, "And since I'm the keeper, I get to choose what I do with our money."),
        (clest, "NOOOOO I WANNA EAT FOOD¥"),
        (pine, "Let's get you a weapon, hunt some grass sprites, and I'll make "
               "some toasted radishes for you."),
        (clest, "That's not even real food, that's monster food...¥"),
    ])

    def talk():
        cols, rows = scr.size()
        w, h = min(60, cols - 4), min(20, rows - 2)
        tui.ConversationPanel(scr, opening, (cols - w) // 2, (rows - h) // 2,
                              w, h, title="Sunset", border_color="gray").run()

    def quit_game():
        return -1 if tui.confirm(scr, "Leave the game?") else None

    main = tui.Menu(scr, 3, 2, 24, 19, title="Menu", border_color="yellow",
                    desc_panel=desc, escape_returns=None, options=[
        tui.Option("Hunt", hunt, desc="Look for something to fight."),
        tui.Option("Bag", bag, desc="Check what Pine is carrying."),
        tui.Option("Rename", rename, desc="Typed input test."),
        tui.Separator(),
        tui.Option("Stack layers", stack, desc="Layering test: three panels on top of each other."),
        tui.Option("Pixel art", sprite, desc="A real PNG drawn in the terminal."),
        tui.Option("Bars & shake", bars, desc="Colored bars and a shaking panel."),
        tui.Option("Sounds", sounds, desc="Hear the built-in sounds."),
        tui.Option("Tabs", tabs, desc="Tabbed menu: left/right for tabs, up/down inside."),
        tui.Option("Side menu", actions, desc="Left/right options in a row."),
        tui.Option("Wait bars", waits, desc="Symbols fill one at a time around a word."),
        tui.Option("Conversation", talk, desc="First time plays out; after that it's a scrollable log."),
        tui.Option("World map", world_map, desc="The patch map component from game.py."),
        tui.Option("Busy test", busy, desc="Game code blocks for 3 s; the UI keeps animating."),
        tui.Option("Fusion table", fusion, desc="A background job: start it, go do other things, come back."),
        tui.Option("Camp", desc="Not built yet.", enabled=False),
        tui.Option("Quit", quit_game, desc="Leave."),
    ])
    main.run()
