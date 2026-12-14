# Spyro Reignited Trilogy Better Presence

> Brief du projet, à tenir à jour. « Lis CLAUDE.md et continue » doit suffire pour reprendre.

## Comment travailler avec moi

Suivre `../_Prompt Better Presence.md` (méthode de la série « Better Presence »). En bref : je suis Sam, pas
développeur, explique simplement ; Windows 11 + Bitdefender ; fichiers complets ; README et messages de la console en
français, code et commits en anglais ; ne jamais inventer un chemin, une adresse ou une URL (sinon « non vérifié ») ;
ne jamais dire « testé » sans l'avoir fait ; demander avant d'installer quoi que ce soit dans le dossier du jeu.
N'écris jamais de séquence `\uXXXX` avec les outils d'écriture : utilise `chr(0x…)`.

## But

Une Rich Presence Discord détaillée et en temps réel pour Spyro Reignited Trilogy (**version Xbox / Game Pass PC**,
`Spyro-Win64-Shipping.exe`, Unreal Engine 4.19) : jeu (1/2/3), monde et niveau en français, gemmes / dragons / œufs /
orbes / talismans du niveau et du jeu, vies, Sparx, pause, cinématique, chargement, boss, vols.

## Décisions de Sam

- 2026-12-14 (étape 2) : application officielle du jeu (`1124351995663368222`), puis, le même jour, changement :
  **son application à lui (`1581824617524240386`)**, avec le **nom affiché « Spyro™ Reignited Trilogy »** (champ
  `name`, accepté par Discord : sa réponse le garde) et la **même grande image que l'app officielle : son icône, le
  « S »** (préféré à la tête de Spyro). **Pas de petite image** (vies et Sparx passent dans l'info-bulle de l'image).
- 2026-12-14 : **projet public** sur GitHub, avec un **installateur** que n'importe qui peut lancer (Python embarqué).
- Carte en français, noms officiels du jeu (hypothèse de l'étape 2, pas contestée).

## Stack et architecture

Python 3.10+ (3.13 installé), bibliothèque standard seulement, comme `../Dead Rising 2 Off The Record Better Presence`.

- `spyro_rpc/memory.py` : ouverture en lecture seule (`PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION`, sans
  administrateur, même pour la version Xbox), base de l'image par le PEB, sections PE lues en mémoire ; `Recorder` /
  `Replay` pour enregistrer une lecture réelle et la rejouer dans les tests.
- `spyro_rpc/unreal.py` : réflexion UE 4.19 (GNames, GEngine trouvés par leur forme dans `.data`, cache
  `%LOCALAPPDATA%\SpyroRPC\unreal_cache.json` par version), propriétés par nom, disposition des TMap calculée.
- `spyro_rpc/reader.py` : `Snapshot` (état du jeu, niveau, Sparx, vies, compteurs du niveau et du jeu) en lisant
  `GameState` et la sauvegarde en mémoire (`_falconSaveGame`) ; somme de tout le jeu toutes les 15 s.
- `spyro_rpc/data.py` + `data/game_data.json` (généré par `tools/build_data.py`, jeu lancé) : 101 niveaux, mondes,
  noms FR/EN, totaux, valeurs des gemmes, personnages.
- `spyro_rpc/state.py` : `Tracker` (phases, niveau, événements de 20 s : dragon libéré avec son nom, œuf, orbe,
  talisman, point de compétence, toutes les gemmes, défi de vol).
- `spyro_rpc/presence.py` : fonction pure état → carte ; `truncate()` unique.
- `spyro_rpc/app.py` : boucle (lecture 1/s), `Sender` (important ≤ 5 s, le reste 15 s), relecture de `config.json`.
- Repris (MIT, même auteur) : `discord_ipc.py`, `system.py`, `install.py`, `Sender`, `truncate()`, faux Discord de
  Dead Rising 2 OTR ; lecture 64 bits inspirée de Crash N. Sane Trilogy.
- Lanceurs : `SpyroRPC.bat`, `Doctor.bat`, `Installer.bat`, `Desinstaller.bat`.

## Outils (`tools/`)

- `ue_probe.py` : `info`, `names`, `classes`, `props`, `objects`, `dump <0xADR | World.Chemin.Vers[0].Objet>`, `world`,
  `enum`, `floatmap`, `itemmap`, `table`, `watch`.
- `save_probe.py summary | level <regex>` : sauvegarde gardée en mémoire, par niveau.
- `pak_list.py`, `locres_dump.py` : archives du jeu. `build_data.py` : régénère les données (jeu lancé).
- `record_snapshot.py <fichier.json.gz> "<note>"` : enregistre une lecture réelle pour les tests.

## État actuel (2026-12-14, ~04:05)

- Construit, **56 tests au vert**, `compileall` OK, `--simulate --dry-run` montre chaque situation.
- Vérifié sur le PC de Sam : `doctor` tout OK, total des gemmes = compteur du jeu, 1,2 % d'un cœur ; **une seule
  carte vue par Sam** (app officielle) ; journal : chargement, changement de niveau, menu principal (< 1 s), jeu
  fermé → carte effacée (1 s).
- Changé à sa demande : son App ID, nom « Spyro™ Reignited Trilogy », grande image = le « S », pas de petite image.
  Discord garde le nom (réponse lue). **Pas encore vu par Sam** : ce nouvel affichage, et s'il y a deux activités.
- Installateur Inno Setup (`installer/setup.iss`, `tools/build_installer.py`) avec Python embarqué : version de test
  installée en silencieux et lancée avec succès. **Publié** : dépôt public
  <https://github.com/TheUnknownMurda/Spyro-Reignited-Trilogy-Better-Presence>, release **v1.0.0** avec
  `Spyro-Better-Presence-Setup.exe` (lien direct du README vérifié : 200, 11 045 417 octets). Pour une nouvelle
  version : monter `__version__` (`spyro_rpc/__init__.py`), `python tools/build_installer.py`, puis
  `gh release create vX.Y.Z dist/Spyro-Better-Presence-Setup.exe`. L'assistant de l'installateur (fenêtres, accents)
  n'a pas encore été vu à l'écran.
- Pas encore vérifié en jeu : pause, mort, gemmes qui montent, dragon libéré, vol, boss, Spyro 2 et 3, couleurs de
  Sparx, reconnexion après redémarrage de Discord.
