"""Spyro Reignited Trilogy Better Presence: a detailed Discord Rich Presence read from the game's memory.

    python -m spyro_rpc                 run (waits for the game, updates the card, clears it when the game closes)
    python -m spyro_rpc --dry-run       same, but prints the card instead of sending it
    python -m spyro_rpc --simulate      a fake game through every situation (add --dry-run to only print)
    python -m spyro_rpc --dump          raw values read from the running game, the state, the card, then exit
    python -m spyro_rpc -v              log every value that changes
    python -m spyro_rpc doctor          check Python, Discord, the game and every value read
    python -m spyro_rpc install         Installer.bat: start with Windows, start now
    python -m spyro_rpc uninstall       Desinstaller.bat: stop, remove the start with Windows, clean up
    python -m spyro_rpc startup on|off  start (or not) silently with Windows
    python -m spyro_rpc stop            stop the copy running in the background (the installer uses it)
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from dataclasses import asdict
from logging.handlers import RotatingFileHandler

from . import config as config_mod
from . import data, install, system
from .app import App, DryRunClient, Sender, card_language
from .discord_ipc import DiscordClient, discord_running, handshake_test
from .memory import Memory
from .presence import build_activity, place
from .reader import Reader
from .simulate import scenario, snapshot_at
from .state import Tracker

log = logging.getLogger("spyrorpc")


def setup_logging(verbose: bool, console: bool = True) -> None:
    folder = config_mod.log_dir()
    folder.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
    file_handler = RotatingFileHandler(folder / "spyrorpc.log", maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(file_handler)
    if console and sys.stdout is not None:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
        log.addHandler(handler)


def print_card(title: str, activity: dict | None, now: float) -> None:
    print(f"\n[{title}]")
    if activity is None:
        print("  (pas de carte : effacée)")
        return
    a = activity.get("assets", {})
    start = activity.get("timestamps", {}).get("start")
    elapsed = f"{int(now - start) // 60}:{int(now - start) % 60:02d} écoulées" if start else "-"
    if activity.get("name"):
        print(f"  titre   : {activity['name']}")
    print(f"  details : {activity.get('details', '-')}")
    print(f"  state   : {activity.get('state', '-')}")
    print(f"  chrono  : {elapsed}")
    print(f"  grande  : {a.get('large_text', '-')}  <{(a.get('large_image') or '-')[:70]}>")
    if a.get("small_image"):
        print(f"  petite  : {a.get('small_text', '-')}  <{a['small_image'][:70]}>")


# ------------------------------------------------------------------------------------------------ simulate
def run_simulation(cfg: dict, dry_run: bool) -> int:
    lang = card_language(cfg)
    tracker = Tracker()
    client = DryRunClient() if dry_run else DiscordClient(cfg["client_id"])
    sender = Sender(client)
    start = time.time()
    tracker.game_started(start - 300)
    if not dry_run:
        log.info("Simulation sur ton vrai profil Discord : chaque situation reste ~10-45 s. Ctrl+C pour arrêter.")
    now = start
    try:
        for step in scenario():
            if step.closed:
                tracker.game_closed()
            if dry_run:
                # Simulated time, one reading per second; every new line 2 is printed as it comes
                shown = set()
                for second in range(int(step.seconds)):
                    tracker.update(snapshot_at(step, now), now)
                    activity, _key = build_activity(tracker.state, cfg, lang, now, step.idle)
                    mark = activity.get("state") if activity else None  # one card per line 2 (rotation)
                    if second >= 1 and mark not in shown:
                        shown.add(mark)
                        print_card(step.title, activity, now)
                    now += 1
                continue
            log.info("Situation : %s", step.title)
            end = time.monotonic() + step.seconds
            while time.monotonic() < end:
                now = time.time()
                tracker.update(snapshot_at(step, now), now)
                activity, key = build_activity(tracker.state, cfg, lang, now, step.idle)
                sender.offer(activity, key, time.monotonic())
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        sender.offer(None, None, time.monotonic())
        client.stop()
    return 0


# ------------------------------------------------------------------------------------------------ dump
def run_dump(cfg: dict) -> int:
    game = system.find_game()
    if not game:
        print("Le jeu n'est pas lancé : lance Spyro Reignited Trilogy, charge ta partie, puis recommence.")
        return 1
    memory = Memory(game.pid)
    if not memory.ok:
        print(f"Impossible de lire le jeu (erreur Windows {memory.error}).")
        return 1
    reader, tracker = Reader(memory, config_mod.cache_path()), Tracker()
    tracker.game_started(game.start_time)
    snap = None
    for _ in range(3):
        snap = reader.snapshot()
        tracker.update(snap, time.time())
        if not snap.ready:
            print("Moteur du jeu pas encore trouvé (le jeu démarre ?) : nouvel essai dans 5 s.")
            time.sleep(5)
            continue
        time.sleep(1)
    memory.close()
    print("---- valeurs lues dans la mémoire du jeu ----")
    print(json.dumps(snap.as_dict(), indent=1, ensure_ascii=False))
    print("---- état ----")
    print(json.dumps(asdict(tracker.state), indent=1, ensure_ascii=False, default=str))
    activity, _ = build_activity(tracker.state, cfg, card_language(cfg), time.time(), system.idle_seconds())
    print_card("Carte qui serait affichée", activity, time.time())
    return 0


# ------------------------------------------------------------------------------------------------ doctor
def run_doctor(cfg: dict, problems: list[str]) -> int:
    ok_all = True

    def check(ok: bool, good: str, bad: str, fatal: bool = True) -> None:
        nonlocal ok_all
        print(("  OK      " if ok else ("  ÉCHEC   " if fatal else "  ATTENTION ")) + (good if ok else bad))
        if not ok and fatal:
            ok_all = False

    print("Spyro Better Presence - doctor\n")
    check(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}",
          f"Python {sys.version.split()[0]} est trop ancien : installe Python 3.10 ou plus récent.")
    check(not problems, "config.json valide" if config_mod.CONFIG_PATH.exists() else "Pas encore de config.json "
                                                                                     "(réglages par défaut)",
          " / ".join(problems), fatal=False)
    running = discord_running()
    check(running, "L'application Discord de bureau est ouverte",
          "Application Discord de bureau introuvable (Discord dans un navigateur ne peut pas afficher de jeu).",
          fatal=False)
    if running:
        accepted, user, error = handshake_test(cfg["client_id"])
        official = " (application officielle du jeu)" if cfg["client_id"] == config_mod.OFFICIAL_CLIENT_ID else ""
        check(accepted, f"Discord accepte l'application {cfg['client_id']}{official}",
              f"Discord refuse l'application {cfg['client_id']} : {error}")
    folder = system.find_install()
    check(folder is not None, f"Jeu installé : {folder}",
          "Jeu introuvable dans XboxGames ou Steam (pas grave : il est reconnu quand il tourne).", fatal=False)
    lang = card_language(cfg)
    print(f"  INFO    Langue de la carte : {lang} ; {len(data.LEVELS)} niveaux connus")
    game = system.find_game()
    check(game is not None, f"Jeu lancé (PID {game.pid if game else ''})",
          "Jeu non lancé : lance-le et charge ta partie pour tester la lecture.", fatal=False)
    if game:
        memory = Memory(game.pid)
        check(memory.ok, "Mémoire du jeu lisible (lecture seule)",
              f"Impossible de lire le jeu (erreur Windows {memory.error}) : est-il lancé en administrateur ?")
        if memory.ok:
            reader = Reader(memory, config_mod.cache_path())
            started = time.perf_counter()
            snap = reader.snapshot()
            took = time.perf_counter() - started
            check(snap.ready, f"Moteur Unreal trouvé ({took:.1f} s ; version {reader.ue.image.build})" if snap.ready
                  else "", "Moteur Unreal introuvable : le jeu démarre peut-être encore, relance doctor dans "
                           "une minute.")
            if snap.ready:
                tracker = Tracker()
                tracker.game_started(game.start_time)
                tracker.update(snap, time.time())
                state_names = {v: k for k, v in data.GAME_STATES.items()}
                for label, value in (
                        ("état du jeu", state_names.get(snap.game_state, snap.game_state)),
                        ("niveau", snap.level and f"{snap.level} ({place(tracker.state, cfg, lang)})"),
                        ("personnage", snap.character),
                        ("Sparx (santé)", snap.health is not None and f"{snap.health:g}/{snap.health_max:g}"),
                        ("vies", snap.lives), ("gemmes du niveau", snap.level_gems),
                        ("gemmes du jeu", snap.game_gems),
                        ("gemmes au début du niveau (compteur du jeu)", snap.start_treasure),
                        ("objets trouvés dans le jeu", snap.game_found),
                        ("points de compétence", snap.skill_points)):
                    check(value is not None and value is not False, f"{label} : {value}",
                          f"{label} : illisible (normal au menu principal ou pendant un chargement)", fatal=False)
            memory.close()
    print("\n" + ("Tout ce qu'il faut est en place." if ok_all else "Corrige les lignes ÉCHEC ci-dessus, puis relance "
                                                                    "doctor."))
    print(f"Journal : {config_mod.log_dir() / 'spyrorpc.log'}")
    return 0 if ok_all else 1


def run_startup(action: str) -> int:
    if action == "off":
        print("Démarrage avec Windows retiré." if install.remove_startup_link() else "Il ne démarrait pas avec Windows.")
        return 0
    error = install.create_startup_link()
    print(f"Impossible de créer le raccourci : {error}" if error
          else "Il démarrera sans fenêtre avec Windows et attendra le jeu.")
    return 1 if error else 0


# ------------------------------------------------------------------------------------------------ main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="spyro_rpc", description="Rich Presence Discord pour Spyro Reignited Trilogy")
    ap.add_argument("command", nargs="?", choices=["run", "install", "uninstall", "doctor", "startup", "stop"],
                    default="run")
    ap.add_argument("action", nargs="?", choices=["on", "off"])
    ap.add_argument("--dry-run", action="store_true", help="calcule la carte sans l'envoyer")
    ap.add_argument("--simulate", action="store_true", help="fausse partie qui passe par toutes les situations")
    ap.add_argument("--dump", action="store_true", help="affiche les valeurs lues dans le jeu")
    ap.add_argument("-v", "--verbose", action="store_true", help="journalise chaque valeur qui change")
    ap.add_argument("--config", type=config_mod.Path, help="un autre config.json")
    args = ap.parse_args(argv)
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.command == "install":
        return install.run_install()
    if args.command == "uninstall":
        return install.run_uninstall()
    if args.command == "startup":
        return run_startup(args.action or "on")
    if args.command == "stop":
        print("Programme arrêté." if install.stop_running() else "Le programme ne tournait pas.")
        return 0

    console = sys.stdout is not None
    setup_logging(args.verbose, console=console and not (args.simulate and args.dry_run))
    cfg, problems = config_mod.load(args.config, create=not (args.simulate or args.dump or args.command == "doctor"))
    if args.command == "doctor":
        return run_doctor(cfg, problems)
    for p in problems:
        log.warning(p)
    if args.dump:
        return run_dump(cfg)
    if args.simulate:
        return run_simulation(cfg, args.dry_run)

    lock = system.SingleInstance()
    if lock.already_running and not args.dry_run:
        log.info("Spyro Better Presence tourne déjà ; cette copie s'arrête.")
        return 3
    try:
        return App(cfg, dry_run=args.dry_run, verbose=args.verbose,
                   config_path=args.config or config_mod.CONFIG_PATH).run()
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
