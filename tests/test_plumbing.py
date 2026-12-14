"""Config, the Discord client (on a fake Discord, never the real one), the send pacing, the main loop on the
recorded game."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import helpers
from fake_discord import FakeDiscord

from spyro_rpc import app as app_mod
from spyro_rpc import config, discord_ipc, system
from spyro_rpc.app import FAST_UPDATE_SECONDS, SLOW_UPDATE_SECONDS, App, DryRunClient, Sender
from spyro_rpc.memory import Replay


class Config(unittest.TestCase):
    def test_defaults(self):
        cfg, problems = config.validate({})
        self.assertEqual(problems, [])
        self.assertEqual(cfg["client_id"], "1581824617524240386")  # Sam's Discord application (his choice)
        self.assertEqual((cfg["title"], cfg["character_images"]), ("official", False))
        self.assertEqual((cfg["language"], cfg["state_rotation"]), ("fr", ["level", "game"]))

    def test_bad_values_fall_back_with_a_message(self):
        cfg, problems = config.validate({
            "language": "de", "timer": "forever", "rotate_seconds": 1, "emoji": "yes", "title": "both",
            "buttons": [{"label": "x" * 40, "url": "http://a"}], "state_rotation": ["vitals", "nope"],
            "game_images": {"4": "https://a.png"}, "cover_image": "http://insecure.png", "mystery": 1,
            "client_id": 123, "_comment": "ok"})
        self.assertEqual((cfg["language"], cfg["timer"], cfg["rotate_seconds"], cfg["emoji"], cfg["title"]),
                         ("fr", "session", 5, True, "official"))
        self.assertEqual((cfg["buttons"], cfg["game_images"], cfg["cover_image"]), ([], {}, ""))
        self.assertEqual(cfg["client_id"], config.SAM_CLIENT_ID)
        self.assertEqual(len(problems), 10)  # rotate_seconds 1 is valid, only raised to 5
        self.assertTrue(any('"mystery"' in p for p in problems))

    def test_example_file_is_valid_and_complete(self):
        raw = json.loads(config.EXAMPLE_PATH.read_text(encoding="utf-8"))
        cfg, problems = config.validate(raw)
        self.assertEqual(problems, [])
        self.assertEqual({k for k in raw if not k.startswith("_")}, set(config.DEFAULTS))
        self.assertEqual({k: v for k, v in raw.items() if not k.startswith("_")}, config.DEFAULTS)

    def test_first_run_creates_a_small_file_and_broken_json_is_survived(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            cfg, problems = config.load(path)
            self.assertTrue(path.exists())
            self.assertEqual(problems, [])
            path.write_text("{ not json", encoding="utf-8")
            cfg, problems = config.load(path)
            self.assertEqual(cfg["language"], "fr")
            self.assertIn("JSON", problems[0])


class DiscordOnFakePipe(unittest.TestCase):
    def setUp(self):
        self.fake = FakeDiscord()
        self.client = discord_ipc.DiscordClient(config.OFFICIAL_CLIENT_ID, pipe_prefix=self.fake.prefix, pid=1234)

    def tearDown(self):
        self.client.stop()
        self.fake.stop()

    def wait(self, condition, timeout=8):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if condition():
                return True
            time.sleep(0.05)
        return False

    def test_send_then_clear(self):
        card = {"type": 0, "details": "📍 Collines de pierre · Monde des Artisans", "state": "⏸️ En pause"}
        self.client.show(card)
        self.assertTrue(self.wait(lambda: self.fake.last == card))
        self.assertEqual(self.fake.client_id, config.OFFICIAL_CLIENT_ID)
        self.client.show(None)  # closing the pipe removes the card
        self.assertTrue(self.wait(lambda: self.fake.disconnected.is_set()))

    def test_reconnects_after_discord_restart(self):
        self.client.show({"type": 0, "details": "un", "state": "deux"})
        self.assertTrue(self.wait(lambda: self.fake.connections == 1 and self.fake.last is not None))
        self.fake.kick()
        self.assertTrue(self.wait(lambda: self.fake.connections == 2, timeout=15))
        self.assertTrue(self.wait(lambda: len(self.fake.activities) >= 2, timeout=10))


class Pacing(unittest.TestCase):
    class Recorder:
        def __init__(self):
            self.shown = []

        def show(self, activity, pid=None):
            self.shown.append(activity)

    def test_important_fast_minor_slow(self):
        rec = self.Recorder()
        s = Sender(rec)
        a1, a2, a3 = {"state": "1"}, {"state": "2"}, {"state": "3"}
        key = ("play", "/LS102_StoneHill/Maps/", None)
        self.assertTrue(s.offer(a1, key, 0))
        self.assertFalse(s.offer(a1, key, 1))  # unchanged: nothing sent
        self.assertFalse(s.offer(a2, key, FAST_UPDATE_SECONDS))  # minor: waits
        self.assertTrue(s.offer(a2, key, SLOW_UPDATE_SECONDS))
        t = SLOW_UPDATE_SECONDS
        paused = ("play", "/LS102_StoneHill/Maps/", "paused")
        self.assertFalse(s.offer(a3, paused, t + 1))  # important but too soon
        self.assertTrue(s.offer(a3, paused, t + FAST_UPDATE_SECONDS))  # within 5 s
        self.assertTrue(s.offer(None, None, t + FAST_UPDATE_SECONDS + 0.1))  # clearing is immediate
        self.assertEqual(rec.shown, [a1, a2, a3, None])


class MainLoop(unittest.TestCase):
    def recorded_game(self):
        replay = Replay(helpers.DOCTOR_SHEMP)
        _reader, _replay, cache = helpers.replay_reader()
        memory = mock.Mock()
        memory.ok = True
        memory.read.side_effect = replay.read
        memory.image_base.return_value = replay.image_base()
        return memory, cache

    def test_game_read_then_closed(self):
        fake_game = system.GameProcess(pid=4242, start_time=1000.0)
        memory, cache = self.recorded_game()
        with mock.patch.object(app_mod.system, "find_game", return_value=fake_game), \
                mock.patch.object(app_mod, "Memory", return_value=memory), \
                mock.patch.object(app_mod.config_mod, "cache_path", return_value=cache):
            a = App(helpers.config(), client=DryRunClient())
            a.step()
            card = a.client.last
            self.assertEqual(card["details"], "📍 Docteur Shemp · Monde des Pacifiques")
            self.assertIn(card["state"], ("💎 173/300 · 🐉 0/1", f"🏆 Total : 💎 4{chr(0x202F)}473/14{chr(0x202F)}000"
                                                                f" · 🐉 38/80 · 🥚 7/12"))
            self.assertEqual(card["timestamps"], {"start": 1000})
            self.assertIn("❤️ 26 vies · ✨ Sparx bleu", card["assets"]["large_text"])
            with mock.patch.object(app_mod.system, "find_game", return_value=None):
                a._next_game_check = 0
                a.step()
            self.assertIsNone(a.client.last)  # game closed: card cleared

    def test_saved_config_applies_without_a_restart(self):
        fake_game = system.GameProcess(pid=4242, start_time=1000.0)
        memory, cache = self.recorded_game()
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(app_mod.system, "find_game", return_value=fake_game), \
                mock.patch.object(app_mod, "Memory", return_value=memory), \
                mock.patch.object(app_mod.config_mod, "cache_path", return_value=cache), \
                self.assertLogs("spyrorpc", "INFO") as logs:
            path = Path(d) / "config.json"
            path.write_text("{}", encoding="utf-8")
            a = App(config.load(path)[0], client=DryRunClient(), config_path=path)
            a.step()
            self.assertEqual(a.client.last["details"], "📍 Docteur Shemp · Monde des Pacifiques")
            path.write_text('{"language": "en", "client_id": "123"}', encoding="utf-8")
            a._next_config_check = a.sender.sent_at = 0  # don't wait: the next check, the next card
            a.step()
            self.assertEqual(a.client.last["details"], "📍 Doctor Shemp · Peace Keepers World")
            self.assertEqual(a.cfg["client_id"], config.SAM_CLIENT_ID)  # only at the next start
            path.write_text('{"language": "f', encoding="utf-8")  # half saved
            a._next_config_check = 0
            a.step()
            self.assertEqual(a.cfg["language"], "en")  # the settings in use stay
        self.assertTrue(any("nouveaux réglages" in line for line in logs.output))
        self.assertTrue(any("réglages inchangés" in line for line in logs.output))

    def test_unreadable_game_shows_a_starting_card(self):
        fake_game = system.GameProcess(pid=4242, start_time=1000.0)
        with mock.patch.object(app_mod.system, "find_game", return_value=fake_game), \
                mock.patch.object(app_mod, "Memory") as memory_cls:
            memory_cls.return_value.ok = False
            memory_cls.return_value.error = 5
            a = App(helpers.config(), client=DryRunClient())
            a.step()
            self.assertEqual(a.client.last["details"], "Lancement du jeu")


class Install(unittest.TestCase):
    def test_never_terminates_a_non_python_process(self):
        self.assertFalse(system.terminate_python(4))  # "System": a stale PID file must never stop it


if __name__ == "__main__":
    unittest.main()
