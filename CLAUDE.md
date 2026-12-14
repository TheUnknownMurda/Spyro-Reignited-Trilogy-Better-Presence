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

- 2026-12-14 : application Discord de Sam **1581824617524240386** (« Spyro Reignited Trilogy », icône, aucun Art Asset).
  Discord détecte aussi le jeu (app officielle 1124351995663368222) : choix à confirmer (voir État actuel).

## Stack et architecture (prévues, étape 2 en attente d'OK)

Python 3.10+ (3.13 installé), bibliothèque standard seulement, comme `../Dead Rising 2 Off The Record Better Presence`.

- Source principale : **mémoire du jeu en lecture seule** via la réflexion Unreal (GNames / GObjects trouvés par leur
  forme, propriétés trouvées par leur nom). Rien d'installé dans le dossier du jeu, aucune adresse codée en dur.
- Données : noms FR/EN tirés des `.locres` du jeu, tables de niveaux, totaux par niveau (générés par `tools/`).
- Repris (MIT, même auteur) : `discord_ipc.py` de Dead Rising 2 OTR, lecture mémoire 64 bits de Crash N. Sane Trilogy.

## Outils de reconnaissance (`tools/`)

- `ue_probe.py` : `info`, `names`, `classes`, `props`, `objects`, `dump <0xADR | World.Chemin.Vers[0].Objet>`, `world`,
  `enum`, `floatmap`, `itemmap`, `table`, `watch`. Cache des adresses : `%LOCALAPPDATA%\SpyroRPC\ue_probe_cache.json`.
- `save_probe.py summary | level <regex>` : sauvegarde gardée en mémoire, par niveau.
- `pak_list.py <pak> [filtre]`, `locres_dump.py <pak> <fichier> <sortie.jsonl>` : archives du jeu.

## État actuel (2026-12-14)

- Étape 1 (reconnaissance) faite, résultats dans `FINDINGS.md`. Étape 2 présentée à Sam : **en attente de son OK**.
- Questions ouvertes pour Sam : ID Discord (le sien = deux activités tant que Discord détecte aussi le jeu, ou
  l'officiel = une seule carte) ; images (jaquette Steam par défaut).
- Rien n'est encore construit ni testé (pas de code de production).
