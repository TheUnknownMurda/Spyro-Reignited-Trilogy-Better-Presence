"""Builds dist/Spyro-Better-Presence-Setup.exe: the program and Python's official embeddable package, packed by Inno
Setup, so that anyone can install it without installing Python.

    python tools/build_installer.py          the installer for a release (dist/)
    python tools/build_installer.py --test   a test build: installs files only, no shortcut, not in Windows'
                                             list of apps (dist/test/)

1. Python's embeddable package (python.org), checked against the SHA-256 python.org publishes for it; kept in
   build/python-embed/ so it is downloaded once.
2. build/stage/: python/ (its python313._pth also lists the program's folder, so "python -m spyro_rpc" works),
   spyro_rpc/, SpyroRPC.bat, Doctor.bat, README.md, LICENSE, config.example.json.
3. ISCC (Inno Setup 6) on installer/setup.iss.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from spyro_rpc import __version__  # noqa: E402

PY_VERSION = "3.13.14"
PY_ZIP = f"python-{PY_VERSION}-embed-amd64.zip"
PY_URL = f"https://www.python.org/ftp/python/{PY_VERSION}/{PY_ZIP}"
# "Windows embeddable package (64-bit)" on https://www.python.org/downloads/release/python-31314/ (2026-12-14)
PY_SHA256 = "90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907"
PTH = "python313._pth"

BUILD = ROOT / "build"
STAGE = BUILD / "stage"
FILES = ["SpyroRPC.bat", "Doctor.bat", "README.md", "LICENSE", "config.example.json"]


def iscc() -> Path:
    candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
                  Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"), Path(r"C:\Program Files\Inno Setup 6\ISCC.exe")]
    for path in candidates:
        if path.exists():
            return path
    found = shutil.which("ISCC")
    if found:
        return Path(found)
    sys.exit("Inno Setup 6 introuvable (ISCC.exe) : installe-le depuis https://jrsoftware.org/isdl.php")


def python_package() -> Path:
    folder = BUILD / "python-embed"
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / PY_ZIP
    if not archive.exists():
        print(f"Téléchargement de {PY_URL}")
        with urllib.request.urlopen(PY_URL, timeout=120) as response:
            archive.write_bytes(response.read())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != PY_SHA256:
        archive.unlink()
        sys.exit(f"Empreinte SHA-256 inattendue pour {PY_ZIP} : {digest} (attendu {PY_SHA256}). Fichier supprimé.")
    print(f"{PY_ZIP} : SHA-256 vérifié ({digest[:16]}…)")
    return archive


def stage(archive: Path) -> None:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    python = STAGE / "python"
    with zipfile.ZipFile(archive) as z:
        z.extractall(python)
    pth = python / PTH
    lines = pth.read_text(encoding="utf-8").splitlines()
    if ".." not in lines:
        lines.insert(lines.index(".") + 1, "..")  # the program's folder, where spyro_rpc/ is
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8")
    shutil.copytree(ROOT / "spyro_rpc", STAGE / "spyro_rpc", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in FILES:
        shutil.copy2(ROOT / name, STAGE / name)
    print(f"Contenu prêt : {STAGE}")


def main() -> int:
    test = "--test" in sys.argv
    archive = python_package()
    stage(archive)
    output = ROOT / "dist" / ("test" if test else "")
    command = [str(iscc()), f"/DAppVersion={__version__}", f"/DStage={STAGE}", f"/DOutputFolder={output}"]
    if test:
        command.append("/DTestBuild=1")
    command.append(str(ROOT / "installer" / "setup.iss"))
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(result.stdout[-3000:], result.stderr[-3000:])
        return result.returncode
    setup = output / "Spyro-Better-Presence-Setup.exe"
    digest = hashlib.sha256(setup.read_bytes()).hexdigest()
    print(f"{setup} : {setup.stat().st_size / 1024 / 1024:.1f} Mo, SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
