# Spyro Reignited Trilogy · Discord Rich Presence détaillée

Montre sur ton profil Discord où tu en es dans **Spyro Reignited Trilogy**, en direct : le jeu (Spyro 1, 2 ou 3), le
monde et le niveau avec leurs **noms officiels en français**, les **gemmes, dragons, œufs, orbes et talismans** du
niveau et de tout le jeu, tes **vies** et la couleur de **Sparx**, le personnage joué (Sheila, Sergent Byrd…), la
pause, les cinématiques, les chargements, les combats de boss, les niveaux de vol et les petits événements (dragon
libéré, œuf récupéré, toutes les gemmes du niveau…).

Le jeu est lu **en lecture seule** : aucun mod, rien d'installé dans le dossier du jeu, rien d'écrit dans le jeu ou
ses sauvegardes, rien qui part sur Internet à part les images (jaquette et emojis, chargés par Discord).

```
Joue à Spyro™ Reignited Trilogy                          [jaquette]  [🐲]
📍 Collines de pierre · Monde des Artisans               ← details : où
💎 182/200 · 🐉 3/4 · 🥚 0/1                              ← state : change toutes les 20 s
12:34 écoulées
```

La carte remplace le « Joue à Spyro™ Reignited Trilogy » que Discord affiche tout seul : elle utilise l'application
Discord officielle du jeu, donc une seule activité sur ton profil. « Joue à » est écrit par Discord, dans la langue de
chaque personne qui regarde ton profil.

| Situation | Ligne 1 (`details`) | Ligne 2 (`state`) |
|---|---|---|
| Jeu en cours de lancement | Lancement du jeu | — |
| Menu principal | Menu principal | Décide à quel jeu Spyro jouer *(le texte du jeu)* |
| Chargement | 📍 Collines de pierre · Monde des Artisans | ⏳ Chargement… |
| Dans un niveau | 📍 Collines de pierre · Monde des Artisans | change toutes les 20 s : 💎 182/200 · 🐉 3/4 · 🥚 0/1 / 🏆 Total : 💎 4 473/14 000 · 🐉 38/80 · 🥚 7/12 |
| Dans un monde | 📍 Monde des Pacifiques | pareil |
| Spyro 2 | 📍 Lueur · Monde de la Forêt d'été | 💎 312/400 · 🟢 2/3 · 🏺 1/1 / 🏆 Total : 💎 1 250/10 000 · 🟢 7/64 · 🏺 2/14 |
| Spyro 3 | 📍 Alpe de Sheila · Monde de l'Aube printanière | 💎 300/400 · 🥚 2/3 / 🏆 Total : 💎 5 200/20 000 · 🥚 31/150 |
| Niveau de vol (Spyro 1) | 📍 Vol de jour · Monde des Artisans | ✈️ Défis 3/5 · ⏱️ record 1:44 |
| Circuit (Spyro 2 et 3) | 📍 Circuit du port · Monde de la Montagne de minuit | 🏁 Défis 3/5 · ⏱️ record 1:27 · 🥚 1/3 |
| Arène de boss | 📍 Arène de Ripto · Monde de la Toundra hivernale | ⚔️ Combat contre Ripto |
| Dragon libéré, œuf, orbe, talisman, point de compétence, toutes les gemmes du niveau, défi de vol | pareil | 🐉 Dragon libéré : Lindar ! (20 s) |
| Menu pause | pareil | ⏸️ En pause |
| Cinématique | pareil | 🎬 Cinématique |
| Spyro perd une vie | pareil | 💀 Réapparition… (25 vies) |
| En pause, sans toucher clavier ni souris depuis 10 min | pareil | 💤 Inactif |
| Jeu fermé | la carte disparaît | |

Au survol :
- **grande image** (la jaquette) : le jeu, tes points de compétence et ton temps de jeu, par exemple « Spyro The
  Dragon · ⭐ 3 points de compétence · ⌛ 2 h 03 de jeu » ;
- **petite image** (le personnage joué) : « Spyro · ❤️ 26 vies · ✨ Sparx doré ».

## Installation (5 minutes)

### Ce qu'il te faut

- **Windows 10 ou 11** et **Spyro Reignited Trilogy** sur PC : version de l'**app Xbox / Game Pass** (vérifiée), ou
  Steam (même jeu, même moteur : devrait marcher, non vérifié).
- **Discord**, l'application de bureau (Stable, PTB ou Canary), ouverte sur le même PC. Discord dans un navigateur ne
  peut pas afficher de jeu.
- **Python 3.10 ou plus récent** (gratuit). Pas sûr ? Les fichiers `.bat` le vérifient et ouvrent la page de
  téléchargement s'il manque. Sur <https://www.python.org/downloads/>, coche **« Add python.exe to PATH »** au début
  de l'installation.

Rien d'autre : pas d'application Discord à créer, pas de mod, pas de compte.

### Étapes

1. **Mets le dossier** du projet là où il peut rester (par exemple dans `Documents`).
   *Vérification :* le dossier contient `SpyroRPC.bat`, `Installer.bat` et `Doctor.bat`.
2. **Lance le jeu** et charge ta partie, puis **double-clique sur `Doctor.bat`**. Il vérifie Python, Discord, le jeu
   et lit chaque valeur.
   *Vérification :* la dernière ligne dit « Tout ce qu'il faut est en place. », et les lignes du jeu montrent ton
   niveau, tes vies, tes gemmes… La toute première fois, « Moteur Unreal trouvé » peut prendre quelques secondes.
3. **Double-clique sur `Installer.bat`** et réponds `O` pour le démarrage avec Windows.
   *Vérification :* il affiche « [OK] Il tourne en arrière-plan ».
4. **Regarde ton profil Discord.**
   *Vérification :* la carte apparaît en moins d'une minute, et change en moins de 5 secondes quand tu mets en pause.

Tu préfères voir ce qui se passe ? Au lieu de l'étape 3, double-clique sur **`SpyroRPC.bat`** avant de jouer : une
console affiche chaque carte envoyée ; Ctrl+C ou la fermeture de la fenêtre efface la carte.

## Ça ne marche pas ?

| Symptôme | Solution |
|---|---|
| Rien sur Discord | Discord doit être l'application de bureau, ouverte. Dans Discord : Paramètres > Confidentialité des activités > « Partager mon activité » activé. Lance `Doctor.bat`. |
| Deux activités Spyro sur le profil | Normalement il n'y en a qu'une (application officielle du jeu). Si tu as mis ton propre `client_id`, Discord affiche aussi le jeu qu'il détecte : Paramètres > Jeux enregistrés, retire Spyro Reignited Trilogy. |
| « Lancement du jeu » ne change pas | Le moteur du jeu n'est pas encore trouvé : attends la fin du lancement. Si ça dure, le jeu est peut-être lancé en administrateur : relance-le normalement. `Doctor.bat` le dit. |
| Une info manque (vies, gemmes…) | Elle était illisible à ce moment (menu, chargement). `Doctor.bat` montre chaque valeur lue. |
| Images absentes | Discord met parfois quelques minutes à charger une image la première fois. |
| L'antivirus se plaint | Le programme lit la mémoire du jeu (lecture seule), ce qui peut intriguer un antivirus. Ajoute une exception pour le dossier du projet. |
| La carte reste après la fermeture du jeu | Elle disparaît en 2 secondes. Sinon, ferme `SpyroRPC.bat` ou lance `Desinstaller.bat`. |

Le journal est dans `%LOCALAPPDATA%\SpyroRPC\spyrorpc.log` (taille limitée).

## Désinstaller

Double-clique sur **`Desinstaller.bat`** : il arrête le programme, retire le démarrage avec Windows et propose de
supprimer le journal. Ensuite tu peux supprimer le dossier. Rien n'a jamais été écrit dans le jeu ni dans ses
sauvegardes.

## Ce qui est affiché

- **Lieu** : le niveau et son monde, avec les noms officiels français du jeu (Collines de pierre, Monde des
  Artisans, Lueur, Villa ensoleillée…). Dans un monde (Artisans, Forêt d'été…), seulement le monde.
- **Compteurs du niveau** : les gemmes trouvées sur le total du niveau, et ce que le niveau contient : dragons et
  œufs (Spyro 1), orbes et talisman (Spyro 2), œufs (Spyro 3). Dans un niveau de vol ou un circuit : les défis réussis
  et ton meilleur temps.
- **Total du jeu** : gemmes sur 14 000, 10 000 ou 20 000, dragons sur 80 et œufs sur 12 (Spyro 1), orbes sur 64 et
  talismans sur 14 (Spyro 2), œufs sur 150 (Spyro 3). Ce total est celui que le jeu affiche lui-même.
- **Vies**, **Sparx** (doré, bleu, vert, absent), **personnage joué**, **points de compétence**, **temps de jeu**
  (tel qu'enregistré dans ta sauvegarde, donc mis à jour quand le jeu sauvegarde).
- **Pause, cinématique, chargement, réapparition**, **inactivité** (en pause depuis 10 minutes), **combats** dans les
  arènes de boss (Crush, Gulp, Ripto, Buzz, Spike, Brasier, la Sorcière).
- **Événements de 20 s** : dragon libéré (avec son nom), œuf récupéré, orbe ou talisman obtenu, point de compétence,
  toutes les gemmes du niveau, défi de vol réussi.

Pas de pseudo, ni le tien ni celui d'un autre : le programme ne lit pas ton gamertag.

## Comment ça marche (et pourquoi pas autrement)

Spyro Reignited Trilogy n'a pas d'API, n'écrit pas de journal, et sa sauvegarde n'est écrite que de temps en temps :
la seule source en direct est sa mémoire. Le programme l'ouvre **en lecture seule** (`PROCESS_VM_READ`), une fois par
seconde (environ 1 % d'un cœur de processeur). Le jeu n'a pas d'anti-triche et il est solo.

Plutôt que des adresses fixes, qui changent avec la version du jeu, le programme utilise ce que le moteur du jeu
(**Unreal Engine 4.19**) sait de lui-même : chaque objet connaît sa classe, et chaque classe la liste de ses
propriétés avec leur nom et leur place. Il retrouve la table des noms et le moteur par leur forme (la première fois,
quelques secondes ; ensuite, depuis `%LOCALAPPDATA%\SpyroRPC\unreal_cache.json`), puis lit tout **par nom** :
`GameState.theCurrentGameState` (en jeu, pause, cinématique…), `GameState."current level"`, la sauvegarde que le jeu
garde en mémoire (`_falconSaveGame`), qui est aussi ce que lit le compteur de gemmes du jeu. Rien n'est injecté, aucun
mod n'est installé : c'est pour ça que ça marche aussi avec la version Xbox, dont les fichiers sont protégés.

Les noms français et anglais viennent des fichiers de texte du jeu (`MenuLocalizations.locres` dans ses archives
`.pak`), et ce que contient chaque niveau vient du jeu lui-même : `tools/build_data.py` les rassemble dans
`spyro_rpc/data/game_data.json`. `FINDINGS.md` donne chaque mesure, sa date et sa preuve.

## Configuration

Au premier lancement, `config.json` est créé presque vide : copies-y seulement les clés que tu veux changer (toutes
les clés sont dans `config.example.json`). Une valeur invalide est signalée et remplacée par la valeur par défaut. Le
programme relit `config.json` dès que tu l'enregistres : pas besoin de le relancer (sauf pour `client_id`).

| Clé | Défaut | Rôle |
|---|---|---|
| `client_id` | `"1124351995663368222"` | Application Discord. Par défaut celle de Discord pour le jeu : la carte remplace « Joue à … ». Ton application `"1581824617524240386"` marche aussi, mais ajoute une deuxième activité (voir « Ça ne marche pas ? »). |
| `language` | `"fr"` | Langue de la carte : `"fr"`, `"en"`, ou `"auto"` (celle de Windows). |
| `title` | `"app"` | `"game"` : « Joue à Spyro The Dragon » (le jeu de la trilogie) au lieu de « Joue à Spyro™ Reignited Trilogy ». |
| `status_display` | `"name"` | Ce que la liste des membres montre à côté de ton nom : `"name"` (le jeu), `"state"` ou `"details"`. |
| `timer` | `"session"` | `"session"` : temps depuis le lancement du jeu ; `"level"` : depuis l'entrée dans le niveau ; `"none"` : pas de chrono. |
| `emoji` | `true` | Les emojis repères (📍 💎 🐉…). |
| `images` | `true` | Les images de la carte. |
| `cover_image` | `""` | Lien `https://` de la grande image ; vide : la jaquette Steam du jeu. |
| `game_images` | `{}` | Une grande image par jeu : `{"1": "https://…", "2": "https://…", "3": "https://…"}`. |
| `character_images` | `true` | La petite image du personnage joué (emojis Twemoji : 🐲 Spyro, 🦘 Sheila, 🐧 Sergent Byrd, 🦍 Bentley, 🐒 Agent 9, ✨ Sparx). |
| `buttons` | `[]` | Jusqu'à 2 boutons : `[{"label": "Le jeu", "url": "https://…"}]`. Tu ne vois pas tes propres boutons, les autres oui. |
| `state_rotation` | `["level", "game"]` | Ce qui alterne en ligne 2 : `"level"` (le niveau), `"game"` (tout le jeu), `"vitals"` (vies et Sparx, qui quittent alors l'info-bulle). |
| `rotate_seconds` | `20` | Secondes entre deux lignes (5 au moins). |
| `idle_minutes` | `10` | Minutes en pause sans clavier ni souris avant « Inactif ». |
| `show_world` | `true` | Le monde après le niveau en ligne 1. |
| `show_gems`, `show_dragons`, `show_eggs`, `show_orbs`, `show_talismans`, `show_flight` | `true` | Une case par compteur (`show_flight` : défis et record des niveaux de vol et circuits). |
| `show_lives`, `show_sparx`, `show_skill_points`, `show_time_played`, `show_character` | `true` | Vies, Sparx, points de compétence, temps de jeu, personnage. |
| `show_events`, `show_pause`, `show_idle` | `true` | Événements de 20 s, pause, inactivité. |
| `card_owner` | `"companion"` | À qui Discord rattache la carte : ce programme, ou `"game"`. |
| `poll_seconds` | `1` | Secondes entre deux lectures du jeu (0,5 à 5). |

## Outils

Dans une console ouverte dans le dossier du projet (ou en ajoutant l'option après `SpyroRPC.bat`) :

| Commande | Rôle |
|---|---|
| `python -m spyro_rpc --dry-run` | Calcule la carte sans l'envoyer (elle s'affiche dans la console). |
| `python -m spyro_rpc --simulate --dry-run` | Une fausse partie qui passe par toutes les situations, sans le jeu. Sans `--dry-run`, sur ton vrai profil. |
| `python -m spyro_rpc --dump` | Les valeurs lues dans le jeu, l'état et la carte, puis s'arrête. |
| `python -m spyro_rpc -v` | Journalise chaque valeur qui change. |
| `python -m spyro_rpc doctor` | Comme `Doctor.bat`. |
| `python -m unittest discover -s tests` | Les tests (un faux Discord, jamais le tien ; la mémoire du vrai jeu, enregistrée). |

Les sondes de la reconnaissance sont dans `tools/` : `ue_probe.py` (classes, propriétés et objets du jeu, en lecture
seule), `save_probe.py` (la sauvegarde en mémoire), `pak_list.py` et `locres_dump.py` (les archives du jeu),
`record_snapshot.py` (enregistre une lecture pour les tests) et `build_data.py` (régénère
`spyro_rpc/data/game_data.json`, jeu lancé).

## Limites

- **Spyro 2 et Spyro 3** : construits avec les données du jeu et testés en simulation, pas encore vus en jeu ; les
  noms de classe de Sheila, Bentley, Sergent Byrd, Agent 9 et Sparx sont déduits des dossiers du jeu.
- **Sparx** : 4 = doré, 3 = bleu, 2 = vert, 1 = absent, d'après la santé lue (4 au maximum) ; correspondance des
  couleurs à confirmer en jeu.
- **Niveaux de vol et circuits** : leurs gemmes viennent des défis (300 par niveau de vol de Spyro 1, mesuré ; 400
  par circuit, déduit des totaux du jeu) ; partagées à parts égales entre les 5 défis tant que le partage exact n'est
  pas mesuré.
- **Temps de jeu** : celui de la sauvegarde, donc en retard jusqu'à la prochaine sauvegarde du jeu.
- **Pourcentage de complétion** : le jeu le calcule dans une fonction que le programme ne peut pas appeler ; pas de %.
- **Version Steam** : même moteur et mêmes classes, donc probablement compatible, mais non vérifié.

## Licences

Code sous licence MIT (`LICENSE`). Projet de fan, **non affilié à Activision ni à Toys for Bob** ; Spyro et ses noms
sont des marques d'Activision. Les noms affichés sont lus dans le jeu installé ; la jaquette vient de Steam ; les
emojis viennent de **Twemoji** (<https://github.com/jdecked/twemoji>, graphismes sous licence CC-BY 4.0).

Repris de mes autres projets (MIT) : le client Discord, la détection du jeu, l'installation, `truncate()` et les tests
de **Dead Rising 2 Off The Record Better Presence** (eux-mêmes issus de L4D2, FL Studio et Dead by Daylight Better
Presence) ; la lecture mémoire 64 bits de **Crash Bandicoot N. Sane Trilogy Better Presence**.

Idées tirées de l'**autosplitter LiveSplit de Spyro Reignited Trilogy** de Dinopony, SirBorris et BoredBanana
(<https://github.com/SirBorris/SpyroAutoSplit>) : le niveau en cours se lit sous la forme `/LS101_ArtisansHome/Maps/`.
Aucun code ni adresse repris (leurs adresses sont celles de la version Steam).
