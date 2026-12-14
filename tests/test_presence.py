"""Game state -> card: every situation of the README, Discord's limits, the settings that change the card."""

import unittest
from dataclasses import replace

import helpers

from spyro_rpc import data
from spyro_rpc.presence import MAX_TEXT, PAD, build_activity, truncate
from spyro_rpc.state import Event, GameState

NNBSP = chr(0x202F)
PLAY = dict(phase="play", game=1, level="/LS102_StoneHill/Maps/", character="spyro", health=4.0, health_max=4.0,
            lives=26, skill_points=3, time_played=7237.7, level_gems=182, level_found={"dragons": 3, "eggs": 0},
            game_gems=4473, game_found={"dragons": 38, "eggs": 7}, session_start=900.0, level_start=950.0)


def state(**changes) -> GameState:
    return replace(GameState(**PLAY), **changes)


def card(s: GameState, now: float = 1000.0, lang: str = "fr", idle: float = 0.0, **cfg):
    activity, key = build_activity(s, helpers.config(**cfg), lang, now, idle)
    return activity, key


class Situations(unittest.TestCase):
    def test_closed_game_has_no_card(self):
        self.assertEqual(card(GameState()), (None, None))

    def test_starting(self):
        a, key = card(GameState(phase="starting", session_start=900.0))
        self.assertEqual((a["details"], key), ("Lancement du jeu", ("starting",)))
        self.assertNotIn("state", a)
        self.assertEqual(a["timestamps"], {"start": 900})

    def test_main_menu_uses_the_games_own_words(self):
        a, _ = card(GameState(phase="menu", session_start=900.0))
        self.assertEqual((a["details"], a["state"]), ("Menu principal", "Décide à quel jeu Spyro jouer"))
        self.assertEqual(a["assets"]["large_text"], "Spyro Reignited Trilogy")
        self.assertNotIn("small_image", a["assets"])

    def test_loading(self):
        a, key = card(state(phase="loading"))
        self.assertEqual((a["details"], a["state"]), ("📍 Collines de pierre · Monde des Artisans", "⏳ Chargement…"))
        self.assertEqual(key, ("loading", "/LS102_StoneHill/Maps/", "loading"))

    def test_level_rotation_level_then_game(self):
        lines = {card(state(), now=t)[0]["state"] for t in (1000.0, 1020.0)}
        self.assertEqual(lines, {"💎 182/200 · 🐉 3/4 · 🥚 0/1",
                                 f"🏆 Total : 💎 4{NNBSP}473/14{NNBSP}000 · 🐉 38/80 · 🥚 7/12"})

    def test_homeworld_shows_the_world_only(self):
        a, _ = card(state(level="/LS107_PeacekeeperHome/Maps/", level_gems=200,
                          level_found={"dragons": 3, "eggs": 1}), now=1000.0)
        self.assertEqual(a["details"], "📍 Monde des Pacifiques")
        self.assertEqual(a["state"], "💎 200/200 · 🐉 3/3 · 🥚 1/1")

    def test_images_and_tooltips(self):
        a, _ = card(state())
        assets = a["assets"]
        # Sam's choice: the official app's cover, no small image; the vitals go to the cover's tooltip
        self.assertEqual(assets["large_image"], data.COVER_IMAGE)
        self.assertEqual(assets["large_text"], "Spyro The Dragon · ❤️ 26 vies · ✨ Sparx doré · "
                                               "⭐ 3 points de compétence · ⌛ 2 h 00 de jeu")
        self.assertNotIn("small_image", assets)
        self.assertEqual(a["name"], "Spyro™ Reignited Trilogy")  # the official app's name, on Sam's application

    def test_small_character_image_when_asked(self):
        a, _ = card(state(), character_images=True)
        assets = a["assets"]
        self.assertEqual(assets["large_text"], "Spyro The Dragon · ⭐ 3 points de compétence · ⌛ 2 h 00 de jeu")
        self.assertEqual(assets["small_text"], "Spyro · ❤️ 26 vies · ✨ Sparx doré")
        self.assertTrue(assets["small_image"].endswith("/1f432.png"))

    def test_strong_states_win_over_the_rotation(self):
        cases = [(dict(cutscene=True), "🎬 Cinématique"), (dict(paused=True), "⏸️ En pause"),
                 (dict(respawning=True, lives=25), "💀 Réapparition… (25 vies)"),
                 (dict(event=Event("dragon", {"name": "Lindar"}, 2000.0)), "🐉 Dragon libéré : Lindar !"),
                 (dict(event=Event("egg", {}, 2000.0)), "🥚 Œuf récupéré !"),
                 (dict(event=Event("all_gems", {}, 2000.0)), "💎 Toutes les gemmes du niveau !")]
        for changes, expected in cases:
            self.assertEqual(card(state(**changes))[0]["state"], expected, changes)

    def test_idle_counts_only_while_paused(self):
        self.assertEqual(card(state(paused=True), idle=700)[0]["state"], "💤 Inactif")
        self.assertNotEqual(card(state(), idle=700)[0]["state"], "💤 Inactif")  # a controller player isn't idle

    def test_boss_arena(self):
        a, key = card(state(game=2, level="/LS227_RiptosArena/Maps/", level_gems=0, level_found={}))
        self.assertEqual((a["details"], a["state"]), ("📍 Arène de Ripto · Monde de la Toundra hivernale",
                                                      "⚔️ Combat contre Ripto"))
        self.assertEqual(key[2], "fight")

    def test_flight_level_and_speedway(self):
        a, _ = card(state(level="/LS105_Sunnyflight/Maps/", level_gems=180, level_found={"flight_rewards": 3},
                          flight_best=104.2), now=1000.0)
        self.assertEqual(a["state"], "✈️ Défis 3/5 · ⏱️ record 1:44")
        a, _ = card(state(game=3, level="/LS334_HarborSpeedway/Maps/", level_gems=240,
                          level_found={"flight_rewards": 3, "eggs": 1}, flight_best=87.1), now=1000.0)
        self.assertEqual(a["state"], "🏁 Défis 3/5 · ⏱️ record 1:27 · 🥚 1/3")

    def test_spyro_2_and_3_counters(self):
        a, _ = card(state(game=2, level="/LS202_Glimmer/Maps/", level_gems=312,
                          level_found={"orbs": 2, "talismans": 1}), now=1000.0)
        self.assertEqual(a["state"], "💎 312/400 · 🟢 2/3 · 🏺 1/1")
        a, _ = card(state(game=3, level="/LS306_SheilasAlp/Maps/", character="sheila", level_gems=300,
                          level_found={"eggs": 2}), now=1000.0)
        self.assertEqual(a["details"], "📍 Alpe de Sheila · Monde de l'Aube printanière")
        self.assertEqual(a["state"], "💎 300/400 · 🥚 2/3")
        self.assertEqual(a["assets"]["large_text"], "Spyro: Year of the Dragon · Sheila · ❤️ 26 vies · "
                                                    "⭐ 3 points de compétence · ⌛ 2 h 00 de jeu")  # Sparx: Spyro only

    def test_unknown_level_falls_back_to_the_game(self):
        a, _ = card(state(level="/LS999_Unknown/Maps/", game=1))
        self.assertEqual(a["details"], "Spyro The Dragon")


class Settings(unittest.TestCase):
    def test_english(self):
        a, _ = card(state(paused=True), lang="en")
        self.assertEqual((a["details"], a["state"]), ("📍 Stone Hill · Artisans World", "⏸️ Paused"))

    def test_no_emoji_no_world(self):
        a, _ = card(state(), emoji=False, show_world=False)
        self.assertEqual(a["details"], "Collines de pierre")
        self.assertFalse(any(ch in a["state"] for ch in "💎🐉🥚🏆"))

    def test_hidden_counters(self):
        a, _ = card(state(), show_dragons=False, show_eggs=False, state_rotation=["level"])
        self.assertEqual(a["state"], "💎 182/200")

    def test_vitals_in_the_rotation_leave_the_tooltip(self):
        a, _ = card(state(), state_rotation=["vitals"])
        self.assertEqual(a["state"], "❤️ 26 vies · ✨ Sparx doré")
        self.assertEqual(a["assets"]["large_text"], "Spyro The Dragon · ⭐ 3 points de compétence · ⌛ 2 h 00 de jeu")

    def test_timer_choices(self):
        self.assertEqual(card(state(), timer="level")[0]["timestamps"], {"start": 950})
        self.assertNotIn("timestamps", card(state(), timer="none")[0])

    def test_title_per_game_and_status_display(self):
        a, _ = card(state(), title="game", status_display="details")
        self.assertEqual((a["name"], a["status_display_type"]), ("Spyro The Dragon", 2))
        self.assertNotIn("name", card(state(), title="app")[0])  # the Discord application's own name

    def test_custom_images_and_buttons(self):
        a, _ = card(state(), game_images={"1": "https://example.com/s1.png"}, character_images=False,
                    buttons=[{"label": "Le jeu", "url": "https://example.com"}])
        self.assertEqual(a["assets"]["large_image"], "https://example.com/s1.png")
        self.assertNotIn("small_image", a["assets"])
        self.assertEqual(a["buttons"], [{"label": "Le jeu", "url": "https://example.com"}])

    def test_no_images(self):
        self.assertNotIn("assets", card(state(), images=False)[0])


class Limits(unittest.TestCase):
    def test_truncate(self):
        self.assertIsNone(truncate(None))
        self.assertIsNone(truncate("  \n "))
        self.assertEqual(truncate("a"), "a" + PAD)
        self.assertEqual(truncate("ligne 1\nligne 2"), "ligne 1 | ligne 2")
        long = truncate("💎" * 100)
        self.assertTrue(long.endswith("…"))
        self.assertLessEqual(len(long.encode("utf-16-le")) // 2, MAX_TEXT)

    def test_every_card_fits_discords_limits(self):
        from spyro_rpc.simulate import BASE, scenario, snapshot_at
        t = helpers.tracker()
        now = 1000.0
        for step in scenario():
            for lang in ("fr", "en"):
                t.update(snapshot_at(step, now), now)
                a, _ = build_activity(t.state, helpers.config(), lang, now, step.idle)
                for k in ("details", "state"):
                    if a and k in a:
                        self.assertTrue(2 <= len(a[k].encode("utf-16-le")) // 2 <= 128, (step.title, a[k]))
                for k in ("large_text", "small_text"):
                    if a and k in a.get("assets", {}):
                        self.assertLessEqual(len(a["assets"][k].encode("utf-16-le")) // 2, 128)
                for k in ("large_image", "small_image"):
                    if a and k in a.get("assets", {}):
                        self.assertLessEqual(len(a["assets"][k]), 256)
            now += 30
        self.assertIsNotNone(BASE)


if __name__ == "__main__":
    unittest.main()
