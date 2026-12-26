"""Demo of the tui toolkit and the Lotus - run: python demo_menu.py
w/s or arrows to move, enter or space to select, esc or q to go back."""

import random

import game
import lotus
import attributes
import city
import skillweb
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

    world = game.new_world()     # kept between visits, so discovery is remembered

    def world_map():
        worldmap.MapPanel(scr, world).run()

    skills = skillweb.demo_tree()   # kept between visits; unlimited skill points

    def skill_web():
        with scr.lock:
            web = skillweb.SkillWebView(scr, skills)
        web.run()

    def skill_reset():
        fresh = skillweb.demo_tree()
        skills.learned = fresh.learned
        tui.notify(scr, "Skill web reset: only the four roots learned.")

    # ---- the Lotus, on a throwaway game so no quest is needed
    lab = {}

    def lotus_demo_stub():
        if "game" not in lab:
            # Game() pauses and resets the shared clock; put it back, and
            # give the Lotus game a clock of its own so nothing runs while
            # you sit in a menu (the Fusion table needs the shared one).
            t, paused = tui.game_clock.now(), tui.game_clock.paused
            g = game.Game(seed=1)
            tui.game_clock.set(t)
            tui.game_clock.paused = paused
            g.clock = tui.Clock(start=6 * 3600)
            g.clock.paused = True
            g.copper = lotus.SILVER            # 1 silver, enough to rent
            for item, n in {"Wood": 12, "Grass Essence": 5,
                            "Flower Essence": 2, "Muddle Residue": 3,
                            "Glowing Moss": 2, "Amber Resin": 1}.items():
                g.bag.add(item, n)
            lab["game"] = g

    def lotus_demo():
        lotus_demo_stub()
        lotus.enter(scr, lab["game"])      # no cook: it's greyed out here

    def attributes_demo():
        lotus_demo_stub()
        g = lab["game"]
        if "attrs" not in lab:               # first time: 6 points, a Sword
            lab["attrs"] = True
            g.clest.points += 6
            g.equipment["Clest"]["Weapon"] = "Sword"
        attributes.spend_screen(scr, g)

    def lotus_reset():
        lab.pop("attrs", None)
        lab.pop("game", None)
        tui.notify(scr, "Lotus game reset: 1 silver, fresh bag, Pine Lv 1.")

    def city_demo():
        # a throwaway game; keys: [ skips 1 hour, ] skips 4 hours
        if "city" not in lab:
            lotus_demo_game()
        g = lab["game"]
        def hour(game):
            "[ : +1 hour"
            game.spend(60)
        def four(game):
            "] : +4 hours"
            game.spend(240)
        city.run(scr, g, hotkeys={"[": hour, "]": four})

    def lotus_demo_game():
        lab.pop("city", None)
        lab["city"] = True
        if "game" not in lab:
            lotus_demo_stub()

    def quit_game():
        return -1 if tui.confirm(scr, "Leave the game?") else None

    main = tui.Menu(scr, 3, 2, 24, 16, title="Menu", border_color="yellow",
                    desc_panel=desc, escape_returns=None, options=[
        tui.Option("Lotus", lotus_demo, desc="Rent it (1 silver), consume materials, level Pine."),
        tui.Option("Clest attributes", attributes_demo, desc="Spend Clest's attribute points (6 to start, Sword equipped)."),
        tui.Option("Skill web", skill_web, desc="Pixel skill web: pan, Enter to zoom, Enter again to learn (unlimited points)."),
        tui.Option("Reset skills", skill_reset, desc="Forget every learned skill."),
        tui.Option("City map", city_demo, desc="The always-on city map (experiment)."),
        tui.Option("Reset Lotus", lotus_reset, desc="Start the Lotus test over."),
        tui.Separator(),
        tui.Option("Pixel art", sprite, desc="A real PNG drawn in the terminal."),
        tui.Option("Bars & shake", bars, desc="Colored bars and a shaking panel."),
        tui.Option("Sounds", sounds, desc="Hear the built-in sounds."),
        tui.Option("Wait bars", waits, desc="Symbols fill one at a time around a word."),
        tui.Option("World map", world_map, desc="The patch map component from game.py."),
        tui.Option("Fusion table", fusion, desc="A background job: start it, go do other things, come back."),
        tui.Option("Quit", quit_game, desc="Leave."),
    ])
    main.run()
