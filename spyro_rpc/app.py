"""The main loop: wait for the game, read its memory, rebuild the state, keep the Discord card up to date.
Sender, DryRunClient and ConsoleCloseGuard come from Dead Rising 2 OTR Better Presence (dr2otr_rpc/app.py, MIT, same
author), itself from L4D2 Better Presence."""

from __future__ import annotations

import ctypes
import json
import logging
import os
import time

from . import config as config_mod
from . import system
from .config import log_dir
from .discord_ipc import DiscordClient
from .i18n import windows_language
from .memory import Memory
from .presence import build_activity, place
from .reader import Reader
from .state import Tracker

log = logging.getLogger("spyrorpc")

FAST_UPDATE_SECONDS = 5   # an important change (place, pause, event, fight) reaches Discord within this
SLOW_UPDATE_SECONDS = 15  # rotation, counters: at most this often
GAME_CHECK_SECONDS = 2
CONFIG_CHECK_SECONDS = 2  # a saved config.json is used within this, no restart needed
LOCATE_RETRY_SECONDS = 5  # while the game starts, the engine is looked for again this often
GENERIC_CARD = {"type": 0, "details": "Spyro Reignited Trilogy"}


class DryRunClient:
    """Same interface as DiscordClient; prints the card instead of sending it."""

    status = "dry-run"
    error = ""
    user = ""

    def __init__(self, *args, **kwargs):
        self.last = "unset"
        self.sent_count = 0

    def show(self, activity, pid=None):
        if activity != self.last:
            self.last = activity
            self.sent_count += 1
            if activity is None:
                log.info("Carte effacée (essai à blanc).")
            else:
                log.info("Carte (essai à blanc) : %s", json.dumps(activity, ensure_ascii=False))

    def stop(self, timeout=0):
        pass


class Sender:
    """Decides when a new card goes to Discord: important changes quickly, the rest at a slower pace, and only
    when the card actually changed. The last wanted card always wins."""

    def __init__(self, client):
        self.client = client
        self.sent = None
        self.sent_key = None
        self.sent_at = -1e9

    def offer(self, activity, key, now: float, pid: int | None = None) -> bool:
        if activity is None:
            if self.sent is not None:
                self.client.show(None)
                self.sent, self.sent_key, self.sent_at = None, None, now
                return True
            return False
        if activity == self.sent:
            return False
        wait = FAST_UPDATE_SECONDS if key != self.sent_key else SLOW_UPDATE_SECONDS
        if now - self.sent_at < wait:
            return False
        self.client.show(activity, pid=pid)
        self.sent, self.sent_key, self.sent_at = activity, key, now
        return True


class ConsoleCloseGuard:
    """Ctrl+C, Ctrl+Break and closing the console window all ask the loop to stop, so the card is removed."""

    def __init__(self):
        self.stop = False
        self._handler = None
        try:
            handler_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)

            def handler(event):
                self.stop = True
                if event == 2:  # CTRL_CLOSE_EVENT: Windows waits for us only a few seconds
                    time.sleep(1.5)
                return 1

            self._handler = handler_type(handler)
            ctypes.windll.kernel32.SetConsoleCtrlHandler(self._handler, True)
        except Exception:  # pythonw: no console, nothing to guard
            self._handler = None


def card_language(cfg: dict) -> str:
    return windows_language() if cfg["language"] == "auto" else cfg["language"]


class App:
    def __init__(self, cfg: dict, dry_run: bool = False, verbose: bool = False, client=None, config_path=None):
        self.cfg = cfg
        self.lang = card_language(cfg)
        self.config_path = config_path  # watched: its changes apply while running
        self._config_stamp = config_mod.stamp(config_path) if config_path else None
        self._next_config_check = 0.0
        self.dry_run = dry_run
        self.verbose = verbose
        self.client = client or (DryRunClient() if dry_run else DiscordClient(cfg["client_id"]))
        self.sender = Sender(self.client)
        self.tracker = Tracker()
        self.game: system.GameProcess | None = None
        self.memory: Memory | None = None
        self.reader: Reader | None = None
        self._next_game_check = 0.0
        self._next_read = 0.0
        self._warned: set[str] = set()
        self._last_dump: dict | None = None
        self._last_phase = None
        self._last_level = None

    def _warn_once(self, key: str, message: str, *args) -> None:
        if key not in self._warned:
            self._warned.add(key)
            log.warning(message, *args)

    # ------------------------------------------------------------------ settings
    def _check_config(self, mono: float) -> None:
        """config.json saved (Notepad...): its settings apply now, so the program never needs a restart for them."""
        if self.config_path is None or mono < self._next_config_check:
            return
        self._next_config_check = mono + CONFIG_CHECK_SECONDS
        stamp = config_mod.stamp(self.config_path)
        if stamp == self._config_stamp:
            return
        self._config_stamp = stamp
        if stamp is None:  # file removed: the settings in use stay
            return
        cfg, problems = config_mod.reload(self.config_path)
        for p in problems:
            log.warning(p)
        if cfg is None:
            return
        if cfg["client_id"] != self.cfg["client_id"]:
            log.warning("Nouveau client_id : il sera utilisé au prochain démarrage du programme.")
            cfg["client_id"] = self.cfg["client_id"]
        self.cfg, self.lang = cfg, card_language(cfg)
        log.info("%s relu : nouveaux réglages appliqués.", self.config_path.name)

    # ------------------------------------------------------------------ game process
    def _check_game(self, mono: float) -> None:
        if mono < self._next_game_check:
            return
        self._next_game_check = mono + GAME_CHECK_SECONDS
        game = system.find_game()
        if game and (self.game is None or game.pid != self.game.pid):
            if self.game is not None:
                self._game_closed()
            self._attach(game)
        elif not game and self.game is not None:
            self._game_closed()

    def _attach(self, game: system.GameProcess) -> None:
        self.game = game
        self.tracker.game_started(game.start_time)
        self.memory = Memory(game.pid)
        log.info("Jeu détecté (PID %d).", game.pid)
        if not self.memory.ok:
            self._warn_once("open", "Impossible de lire le jeu (erreur Windows %d) : est-il lancé en administrateur ? "
                                    "Seule une carte générique sera affichée.", self.memory.error)
            self.reader = None
            return
        self.reader = Reader(self.memory, config_mod.cache_path())

    def _game_closed(self) -> None:
        log.info("Jeu fermé : la carte est effacée.")
        self.game = None
        if self.memory:
            self.memory.close()
        self.memory = self.reader = None
        self.tracker.game_closed()
        self._last_phase = self._last_level = None

    # ------------------------------------------------------------------ loop
    def _read(self, mono: float, now: float) -> None:
        if self.game is None or mono < self._next_read:
            return
        self._next_read = mono + self.cfg["poll_seconds"]
        snap = None
        if self.reader is not None:
            snap = self.reader.snapshot(now)
            if not snap.ready:
                self._next_read = mono + LOCATE_RETRY_SECONDS  # the engine isn't up yet: don't scan every second
        if self.verbose and snap is not None:
            values = {k: v for k, v in snap.as_dict().items() if k != "at"}
            changed = {k: v for k, v in values.items() if not self._last_dump or self._last_dump.get(k) != v}
            if changed:
                log.debug("Lu : %s", json.dumps(changed, ensure_ascii=False, default=str))
            self._last_dump = values
        self.tracker.update(snap, now)
        s = self.tracker.state
        if s.phase != self._last_phase or (s.phase == "play" and s.level != self._last_level):
            self._last_phase, self._last_level = s.phase, s.level
            where = place(s, self.cfg, self.lang) or s.level or "?"
            log.info({"starting": "Le jeu démarre.", "menu": "Menu principal.", "loading": "Chargement…",
                      "play": "En jeu : %s." % where}.get(s.phase, s.phase))

    def step(self) -> None:
        mono = time.monotonic()
        now = time.time()
        self._check_config(mono)
        self._check_game(mono)
        self._read(mono, now)
        try:
            activity, key = build_activity(self.tracker.state, self.cfg, self.lang, now, system.idle_seconds())
        except Exception:
            self._warn_once("build", "Impossible de construire la carte pour cet état ; carte générique affichée.")
            log.debug("état : %r", self.tracker.state, exc_info=True)
            activity, key = (GENERIC_CARD if self.game else None), ("generic",)
        if not self.game:
            activity, key = None, None
        # "companion": the card belongs to this program (cleared when it stops); "game": to the game's process
        pid = self.game.pid if (self.game and self.cfg["card_owner"] == "game") else os.getpid()
        self.sender.offer(activity, key, mono, pid=pid)

    def run(self) -> int:
        guard = ConsoleCloseGuard()
        pid_file = log_dir() / "companion.pid"  # lets Desinstaller.bat stop this program
        if not self.dry_run:
            try:
                pid_file.write_text(str(os.getpid()))
            except OSError:
                pid_file = None
        log.info("Spyro Better Presence démarré%s. Journal : %s", " (essai à blanc)" if self.dry_run else "",
                 log_dir())
        log.info("En attente de Spyro Reignited Trilogy…")
        try:
            while not guard.stop:
                try:
                    self.step()
                except Exception:
                    log.exception("Erreur inattendue ; on continue avec une carte générique.")
                    time.sleep(1)
                time.sleep(0.25)
        except KeyboardInterrupt:
            pass
        log.info("Arrêt : la carte est effacée.")
        self.sender.offer(None, None, time.monotonic())
        self.client.stop()
        if self.memory:
            self.memory.close()
        if not self.dry_run and pid_file is not None:
            try:
                pid_file.unlink()
            except OSError:
                pass
        return 0
