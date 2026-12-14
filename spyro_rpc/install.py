"""Installer.bat / Desinstaller.bat: start with Windows (a shortcut in the Startup folder), start now, and undo.
Adapted from Dead Rising 2 OTR Better Presence (dr2otr_rpc/install.py, MIT, same author). Nothing is ever written to
the game's folder, to its saves or to the Xbox app.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import config as config_mod
from . import system
from .discord_ipc import discord_running

ROOT = Path(__file__).resolve().parent.parent
STARTUP_LINK_NAME = "Spyro Better Presence.lnk"
PID_FILE = config_mod.log_dir() / "companion.pid"
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def _ok(text: str) -> None:
    print(f"  [OK] {text}")


def _warn(text: str) -> None:
    print(f"  [!]  {text}")


def _ask_yes(question: str, default: bool, ask=input) -> bool:
    hint = "[O/n]" if default else "[o/N]"
    try:
        answer = ask(f"{question} {hint} ").strip().lower()
    except EOFError:
        return default
    return default if not answer else answer in ("o", "oui", "y", "yes")


# ------------------------------------------------------------------------------------------------ startup shortcut
def startup_link() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / \
        STARTUP_LINK_NAME


def pythonw_path() -> Path | None:
    candidate = Path(sys.executable).with_name("pythonw.exe")
    return candidate if candidate.exists() else (Path(shutil.which("pythonw")) if shutil.which("pythonw") else None)


def create_startup_link() -> str | None:
    """Creates the Startup shortcut; returns an error message or None."""
    pythonw = pythonw_path()
    if not pythonw:
        return f"pythonw.exe introuvable à côté de {sys.executable}."
    link = startup_link()

    def q(p) -> str:  # single-quoted PowerShell string (no double quotes: antivirus-friendly one-liner)
        return "'" + str(p).replace("'", "''") + "'"

    command = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({q(link)});"
               f"$s.TargetPath={q(pythonw)};$s.Arguments='-m spyro_rpc';$s.WorkingDirectory={q(ROOT)};"
               f"$s.Description='Spyro Better Presence';$s.Save()")
    result = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True)
    if result.returncode != 0 or not link.exists():
        return result.stderr.strip() or "le raccourci n'a pas été créé"
    return None


def remove_startup_link() -> bool:
    link = startup_link()
    if link.exists():
        link.unlink()
        return True
    return False


# ------------------------------------------------------------------------------------------------ background process
def is_running() -> bool:
    lock = system.SingleInstance()
    running = lock.already_running
    lock.release()
    return running


def start_background() -> str | None:
    pythonw = pythonw_path()
    if not pythonw:
        return "pythonw.exe introuvable"
    subprocess.Popen([str(pythonw), "-m", "spyro_rpc"], cwd=str(ROOT), close_fds=True,
                     creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)
    return None


def stop_running() -> bool:
    try:
        pid = int(PID_FILE.read_text().strip())
    except (OSError, ValueError):
        return False
    stopped = system.terminate_python(pid)
    try:
        PID_FILE.unlink()
    except OSError:
        pass
    return stopped


# ------------------------------------------------------------------------------------------------ install
def run_install(ask=input) -> int:
    print("Spyro Better Presence - installation\n")
    print("1. Vérifications")
    _ok(f"Python {sys.version.split()[0]}")
    if discord_running():
        _ok("L'application Discord de bureau est ouverte")
    else:
        _warn("Application Discord de bureau introuvable : ouvre-la (Discord dans un navigateur ne peut pas "
              "afficher de jeu).")
    game = system.find_install()
    if game:
        _ok(f"Spyro Reignited Trilogy trouvé : {game}")
    else:
        _warn("Spyro Reignited Trilogy introuvable (ni dans XboxGames, ni dans Steam) : ce n'est pas grave, "
              "le programme le reconnaîtra quand il sera lancé.")

    print("\n2. Démarrage avec Windows")
    if _ask_yes("   Démarrer Spyro Better Presence sans fenêtre avec Windows (conseillé) ?", True, ask):
        error = create_startup_link()
        if error:
            _warn(f"Impossible de créer le raccourci de démarrage : {error}")
        else:
            _ok("Il démarrera avec Windows et attendra le jeu (presque aucun processeur en attendant).")
    else:
        remove_startup_link()
        _ok("Pas de démarrage avec Windows : double-clique sur SpyroRPC.bat avant de jouer.")

    print("\n3. Lancement maintenant")
    if is_running():
        _ok("Il tourne déjà")
    else:
        error = start_background()
        if error:
            _warn(f"Impossible de le lancer : {error}. Double-clique plutôt sur SpyroRPC.bat.")
        else:
            _ok("Il tourne en arrière-plan")

    print("\nC'est prêt. Lance Spyro Reignited Trilogy (app Xbox ou Steam) : ton profil Discord montre la carte "
          "en moins d'une minute.")
    print("Dans Discord, laisse Paramètres > Confidentialité des activités > « Partager mon activité » activé.")
    print("Un souci ? Double-clique sur Doctor.bat. Journal : " + str(config_mod.log_dir() / "spyrorpc.log"))
    return 0


# ------------------------------------------------------------------------------------------------ uninstall
def run_uninstall(ask=input) -> int:
    print("Spyro Better Presence - désinstallation\n")
    _ok("Programme arrêté" if stop_running() else "Le programme ne tournait pas")
    _ok("Démarrage avec Windows retiré" if remove_startup_link() else "Il ne démarrait pas avec Windows")
    folder = config_mod.log_dir()
    if folder.exists() and _ask_yes(f"\n   Supprimer aussi le journal ({folder}) ?", False, ask):
        shutil.rmtree(folder, ignore_errors=True)
        _ok("Supprimé")
    print("\nTerminé. Tu peux maintenant supprimer ce dossier. Rien n'a jamais été écrit dans le jeu ni dans ses "
          "sauvegardes.")
    return 0
