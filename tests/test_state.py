"""Readings -> game state: phases, level changes, and the short events (a dragon freed…)."""

import unittest

import helpers

from spyro_rpc import data
from spyro_rpc.reader import Snapshot
from spyro_rpc.state import EVENT_SECONDS

S = data.GAME_STATES


class Phases(unittest.TestCase):
    def test_starting_until_the_engine_is_found(self):
        t = helpers.tracker()
        t.update(Snapshot(at=1000.0), 1000.0)
        self.assertEqual(t.state.phase, "starting")
        t.update(None, 1001.0)
        self.assertEqual(t.state.phase, "starting")

    def test_each_game_state(self):
        t = helpers.tracker()
        expected = {S["MainMenu"]: ("menu", False, False, False), S["LevelLoadingDirect"]: ("loading", False, False, False),
                    S["LevelLoadingPortal"]: ("loading", False, False, False),
                    S["LevelUnloading"]: ("loading", False, False, False), S["InPlay"]: ("play", False, False, False),
                    S["PausedMenu"]: ("play", True, False, False), S["InCutscene"]: ("play", False, True, False),
                    S["Respawning"]: ("play", False, False, True)}
        for value, (phase, paused, cutscene, respawning) in expected.items():
            t.update(helpers.snap(game_state=value), 1000.0)
            s = t.state
            self.assertEqual((s.phase, s.paused, s.cutscene, s.respawning), (phase, paused, cutscene, respawning),
                             value)

    def test_unknown_game_state_reads_as_menu_only_when_missing(self):
        t = helpers.tracker()
        t.update(helpers.snap(game_state=None), 1000.0)
        self.assertEqual(t.state.phase, "menu")
        t.update(helpers.snap(game_state=42), 1001.0)  # a state the game may add one day: still playing
        self.assertEqual(t.state.phase, "play")

    def test_closed_game_ignores_readings(self):
        t = helpers.tracker()
        t.game_closed()
        t.update(helpers.snap(), 1000.0)
        self.assertEqual(t.state.phase, "closed")

    def test_level_change_restarts_the_level_timer_and_game(self):
        t = helpers.tracker(start=900.0)
        t.update(helpers.snap(), 1000.0)
        self.assertEqual((t.state.level, t.state.level_start, t.state.game, t.state.session_start),
                         ("/LS102_StoneHill/Maps/", 1000.0, 1, 900.0))
        t.update(helpers.snap(level="/LS202_Glimmer/Maps/"), 1100.0)
        self.assertEqual((t.state.level_start, t.state.game), (1100.0, 2))

    def test_last_values_stay_while_unreadable(self):
        t = helpers.tracker()
        t.update(helpers.snap(), 1000.0)
        t.update(helpers.snap(game_state=S["LevelLoadingPortal"], lives=None, game_gems=None), 1001.0)
        self.assertEqual((t.state.lives, t.state.game_gems), (26, 4473))


class Events(unittest.TestCase):
    def play(self, t, at, **changes):
        t.update(helpers.snap(**changes), at)
        return t.state.event

    def test_dragon_freed_with_its_name(self):
        t = helpers.tracker()
        self.assertIsNone(self.play(t, 1000.0))
        event = self.play(t, 1001.0, level_found={"dragons": 4, "eggs": 0},
                          dragon_names=("Astor", "Gavin", "Gildas", "Lindar"))
        self.assertEqual((event.kind, event.values), ("dragon", {"name": "Lindar"}))
        # stays for EVENT_SECONDS, then goes
        self.assertIsNotNone(self.play(t, 1000.0 + EVENT_SECONDS, level_found={"dragons": 4, "eggs": 0},
                                       dragon_names=("Astor", "Gavin", "Gildas", "Lindar")))
        self.assertIsNone(self.play(t, 1001.0 + EVENT_SECONDS, level_found={"dragons": 4, "eggs": 0},
                                    dragon_names=("Astor", "Gavin", "Gildas", "Lindar")))

    def test_egg_orb_talisman_skill_point_and_all_gems(self):
        cases = [({"level_found": {"dragons": 3, "eggs": 1}}, "egg"),
                 ({"skill_points": 4}, "skill_point"),
                 ({"level_gems": 200}, "all_gems")]
        for changes, kind in cases:
            t = helpers.tracker()
            self.play(t, 1000.0)
            self.assertEqual(self.play(t, 1001.0, **changes).kind, kind, changes)
        t = helpers.tracker()
        self.play(t, 1000.0, level="/LS202_Glimmer/Maps/", level_found={"orbs": 1}, dragon_names=())
        self.assertEqual(self.play(t, 1001.0, level="/LS202_Glimmer/Maps/", level_found={"orbs": 2},
                                   dragon_names=()).kind, "orb")
        self.assertEqual(self.play(t, 1002.0, level="/LS202_Glimmer/Maps/",
                                   level_found={"orbs": 2, "talismans": 1}, dragon_names=()).kind, "talisman")

    def test_no_event_when_entering_a_level_or_loading_a_save(self):
        t = helpers.tracker()
        self.play(t, 1000.0, level="/LS107_PeacekeeperHome/Maps/", level_found={}, dragon_names=())
        # another level with everything found: not an event, just a new place
        self.assertIsNone(self.play(t, 1001.0))
        # a save loaded in place: everything jumps at once
        self.assertIsNone(self.play(t, 1002.0, skill_points=12, level_found={"dragons": 3, "eggs": 0},
                                    dragon_names=("Astor", "Gavin", "Gildas")))

    def test_no_event_in_the_menu_and_it_is_cleared_there(self):
        t = helpers.tracker()
        self.play(t, 1000.0)
        self.play(t, 1001.0, level_found={"dragons": 3, "eggs": 1})
        self.assertIsNotNone(t.state.event)
        t.update(helpers.snap(game_state=S["MainMenu"]), 1002.0)
        self.assertIsNone(t.state.event)


if __name__ == "__main__":
    unittest.main()
