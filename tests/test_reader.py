"""The real reader on a recording of the real game (Sam's Spyro 1 save, Doctor Shemp, 2026-12-14)."""

import unittest

import helpers

from spyro_rpc import data
from spyro_rpc.reader import SaveLayout
from spyro_rpc.unreal import Unreal


class RecordedGame(unittest.TestCase):
    def setUp(self):
        self.reader, self.replay, self.cache = helpers.replay_reader()

    def test_reading_gives_what_was_read_in_the_game(self):
        snap = self.reader.snapshot(1000.0)
        got = snap.as_dict()
        got.pop("at")
        expected = dict(self.replay.meta["snapshot"])
        expected["dragon_names"] = tuple(expected["dragon_names"])
        self.assertEqual(got, expected)

    def test_values_that_matter(self):
        snap = self.reader.snapshot(1000.0)
        self.assertTrue(snap.ready)
        self.assertEqual(snap.game_state, data.GAME_STATES["InPlay"])
        self.assertEqual(snap.level, "/LS112_DrShemp/Maps/")
        self.assertEqual(snap.character, "spyro")
        self.assertEqual((snap.health, snap.health_max), (3.0, 4.0))
        self.assertEqual(snap.lives, 26)
        self.assertEqual(snap.skill_points, 3)
        self.assertEqual(snap.level_gems, 173)  # of 300 in Doctor Shemp
        # The game's own counter: 4300 at the start of the level, + the 173 found since
        self.assertEqual(snap.start_treasure, 4300)
        self.assertEqual(snap.game_gems, snap.start_treasure + snap.level_gems)
        self.assertEqual(snap.game_found, {"dragons": 38, "eggs": 7})

    def test_the_game_sum_keeps_the_current_level_for_when_spyro_leaves_it(self):
        snap = self.reader.snapshot(1000.0)
        self.assertIn(snap.level, self.reader._levels)  # else the total drops until the next full sum
        self.assertEqual(sum(d.gems for d in self.reader._levels.values()), snap.game_gems)

    def test_save_layout_comes_from_reflection_and_matches_the_measures(self):
        self.reader.snapshot(1000.0)
        self.assertEqual(self.reader.layout, SaveLayout())  # SaveLayout's defaults are the values measured by hand

    def test_engine_found_from_the_cache_without_a_scan(self):
        self.reader.snapshot(1000.0)
        ue: Unreal = self.reader.ue
        self.assertEqual(ue.class_name(ue.engine), "GameEngine")
        self.assertEqual(ue.obj_name(ue.obj_class(ue.engine)), "GameEngine")

    def test_unreadable_memory_is_not_ready(self):
        class Nothing:
            def read(self, address, size):
                return None

            def image_base(self):
                return 0x7FF600000000

        from spyro_rpc.reader import Reader
        snap = Reader(Nothing(), None).snapshot(5.0)
        self.assertFalse(snap.ready)
        self.assertIsNone(snap.level)


class Data(unittest.TestCase):
    def test_game_totals_are_the_games_100_percent(self):
        totals = {g: data.GAMES[g]["totals"] for g in ("1", "2", "3")}
        self.assertEqual((totals["1"]["gems"], totals["1"]["dragons"], totals["1"]["eggs"]), (14000, 80, 12))
        self.assertEqual((totals["2"]["gems"], totals["2"]["orbs"], totals["2"]["talismans"]), (10000, 64, 14))
        self.assertEqual((totals["3"]["gems"], totals["3"]["eggs"]), (20000, 150))

    def test_every_level_has_names_and_a_world(self):
        self.assertEqual(len(data.LEVELS), 101)
        for path, entry in data.LEVELS.items():
            self.assertTrue(entry["name"]["fr"] and entry["name"]["en"], path)
            self.assertEqual(data.game_of(path), entry["game"])
            self.assertIsNotNone(data.world_of(path), path)

    def test_official_french_names(self):
        self.assertEqual(data.level("/LS102_StoneHill/Maps/")["name"]["fr"], "Collines de pierre")
        self.assertEqual(data.world_of("/LS102_StoneHill/Maps/")["name"]["fr"], "Monde des Artisans")
        self.assertEqual(data.level("/LS227_RiptosArena/Maps/")["boss_name"]["fr"], "Ripto")

    def test_simulation_levels_exist(self):
        from spyro_rpc.simulate import scenario
        for step in scenario():
            level = step.changes.get("level")
            if level:
                self.assertIn(level, data.LEVELS, step.title)

    def test_characters_from_class_names(self):
        self.assertEqual(data.character_of(["BP_CPS1999_Playable_C", "BP_Base_Playable_C", "SpyroCharacter"]),
                         "spyro")
        self.assertEqual(data.character_of(["BP_CPS3339_Sheila_C", "BP_Base_Playable_C"]), "sheila")
        self.assertIsNone(data.character_of([]))


if __name__ == "__main__":
    unittest.main()
