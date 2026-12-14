# FINDINGS — Spyro Reignited Trilogy

Reconnaissance du 2026-12-14 (nuit), jeu lancé par Claude puis laissé réduit dans la barre des tâches : il a repris
la partie de Sam (Spyro 1, monde des Pacifiques). Tout ce qui est marqué **vérifié** a été lu sur ce PC ; le reste vient
d'une source citée et reste **non vérifié** tant qu'on ne l'a pas mesuré en jeu.

Sondes : `tools/ue_probe.py` (réflexion Unreal en lecture seule), `tools/save_probe.py` (sauvegarde gardée en
mémoire), `tools/pak_list.py` + `tools/locres_dump.py` (archives `.pak` du jeu).

## Installation — vérifié

- **Xbox app / Game Pass (PC)**, pas Steam. Dossier `C:\XboxGames\Spyro- Reignited Trilogy\Content\`.
  `MicrosoftGame.config` : Identity `38985CA0.SpyroReignitedTrilogyGamePC` **v1.0.1.0**, StoreId `9NLD3ZRWF8DT`,
  TitleId `035BCBF7`, exécutable `Falcon\Binaries\Win64\Spyro-Win64-Shipping.exe` (92 040 688 octets, installé le
  2026-12-13). Lanceur : `gamelaunchhelper.exe` (AUMID
  `38985CA0.SpyroReignitedTrilogyGamePC_5bkah9njm3e9g!Falcon.Binaries.Win64.Spyro.Win64.Shipping`).
- L'exécutable est **illisible sur le disque** (« Permission denied », protection des jeux Xbox) mais **sa mémoire se
  lit** une fois lancé (`OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION)` accepté, sans
  administrateur).
- En mémoire : SizeOfImage `0x5AC1000`, horodatage PE `0x660B1035` (2024-04-01). Sections `.text .rdata .data .pdata
  .xbld .rsrc .reloc`. Pas de Denuvo visible (non vérifié au-delà des noms de sections).
- **Unreal Engine 4.19** : la sauvegarde commence par `GVAS … ++UE4+Release-4.19` ; archives `.pak` en version 4.
  Projet interne « Falcon », modules `/Script/Falcon` et `/Script/Phasmid` (Toys for Bob).
- **Anti-triche : aucun** (aucun fichier EasyAntiCheat / BattlEye dans `Content`). Jeu solo, sans multijoueur.
- Archives : `Falcon\Content\Paks\pakchunk{0,1,2}-WindowsNoEditor.pak` (9,5 + 22,5 + 6,9 Go), **index non chiffré**,
  entrées compressées zlib, lisibles par l'utilisateur.
- Réglages : `%LOCALAPPDATA%\Falcon\Saved\Config\WindowsNoEditor\GameUserSettings.ini` (aucune langue dedans).
- Sauvegarde : `%LOCALAPPDATA%\Falcon\Saved\SaveGames\FalconSave.106.sav` (593 970 o, GVAS) et sa copie Xbox
  `%LOCALAPPDATA%\Packages\38985CA0.SpyroReignitedTrilogyGamePC_5bkah9njm3e9g\SystemAppData\xgs\…\UE4DefaultSaveGameContainer\FalconSave.106`.
  Réécrite par le jeu (vue à 03:06, une minute après le lancement) ; rythme d'écriture non mesuré.
- Aucun journal du jeu (`Saved\Logs` absent).

## Discord — vérifié

- Liste de détection (`https://discord.com/api/v9/applications/detectable`) : « Spyro Reignited Trilogy », ID
  **1124351995663368222**, exécutable `win64/spyro-win64-shipping.exe`, SKU Steam 996580 et Xbox `9NLD3ZRWF8DT`
  (= celui de Sam). Discord détecte donc le jeu et affiche « Joue à Spyro™ Reignited Trilogy » tout seul.
- Le jeu n'a **pas** de Rich Presence Discord. Il a une présence **Xbox** (table `RichPresence` du jeu :
  « Décide à quel jeu Spyro jouer », « Joue à Spyro The Dragon » / « Ripto's Rage! » / « Year of the Dragon »).
- Application de Sam : **1581824617524240386**, nom « Spyro Reignited Trilogy », icône `a8b87a3055ac7ef9a34c8d377bdc59d1`,
  **aucun Art Asset** (`/oauth2/applications/…/assets` = `[]`).
- Discord **Canary** ouvert, tube `\\.\pipe\discord-ipc-0`. Poignée de main (sans rien afficher) **acceptée** pour
  l'ID de Sam et pour l'ID officiel.
- Aucun projet Rich Presence existant pour ce jeu trouvé sur GitHub (recherche du 2026-12-14).
- Images : `https://cdn.cloudflare.steamstatic.com/steam/apps/996580/header.jpg` répond 200 image/jpeg ;
  Twemoji `https://cdn.jsdelivr.net/gh/jdecked/twemoji@15.1.0/assets/72x72/1f48e.png` répond 200 image/png.

## Mémoire : la réflexion Unreal marche — vérifié

`tools/ue_probe.py info` (2026-12-14, PID 5384) :

- **GNames** (ancien format `TNameEntryArray`, chunks de 16 384) : pointeur dans `.data` à `base+0x549F430`.
  Entrées 0.. : `None, ByteProperty, IntProperty, BoolProperty…`
- **GObjects** (`FUObjectArray`, tableau fixe, éléments de `0x18`) : `base+0x55F8960`, ~195 000 à 224 000 objets.
- Trouvés **par leur forme** (scan de `.data` en 0,4 s, ~30 000 lectures), donc sans adresse codée en dur. Premier essai
  raté juste après le lancement (jeu encore en démarrage) : réessayer plus tard suffit.
- Disposition UE 4.19 confirmée sur `Vector` (X, Y, Z à 0, 4, 8) : `UStruct.Children` à `0x38`,
  `UProperty.Offset_Internal` à `0x44`, `UField.Next` à `0x28`, `UStruct.SuperStruct` à `0x30`,
  `UStruct.PropertiesSize` à `0x40`, `UEnum.Names` à `0x40`.
- `TMap`/`TSet` : quand le tableau de bits d'allocation dépasse 4 mots, tous les bits sont dans `SecondaryData`
  (corrigé dans `read_tmap`).

Chemin vers le monde : `GameEngine → GameViewport (FalconGameViewportClient) → World`. Monde persistant
`/GameplayCommon/LevelMechanics/LevelStreaming/GlobalPersistentLevel` ; les niveaux y sont chargés en streaming.

## Ce que la mémoire donne — vérifié (une lecture, partie en cours)

| Info | Où (par nom de propriété) | Valeur lue |
|---|---|---|
| État du jeu | `World.GameState.theCurrentGameState` (`EFalconGameState`) | `3` = InPlay (précédent `7` = LevelUnloading) |
| Niveau en cours | `World.GameState."current level"` (FName) | `/LS107_PeacekeeperHome/Maps/` |
| Jeu (1/2/3) | préfixe `LS1xx/LS2xx/LS3xx` ; aussi `AuthorityGameMode` = `BP_GameMode_Spyro1_C`, `globalFloatMap["game.index"]` = 0 | Spyro 1 |
| Trésor au début du niveau | `World.GameState.levelStartingTreasure` | `4300` (sens exact à confirmer, voir plus bas) |
| Personnage joué | `…PlayerController.CurrentControlledPawn` | `BP_CPS1999_Playable_C` (= Spyro) |
| Écran de chargement | `World.GameState."loading screen"`, `activeloadscreens` | objet `LoadingScreen_C`, liste vide |
| Points de compétence | `World.GameState.SkillPointComponent`, table `SkillPointsTable` | — |

`EFalconGameState` : 0 MainMenu, 1 LevelLoadingDirect, 2 LevelLoadingPortal, 3 InPlay, 4 PausedMenu, 5 InCutscene,
6 Respawning, 7 LevelUnloading.

`EInventoryType` (51 valeurs) : Treasure, BlueGem, RedGem, GreenGem, YellowGem, PurpleGem, S2RedGem, S2GreenGem,
S2PurpleGem, S2YellowGem, S2MagentaGem, S1FlightReward, S2FlightReward, Egg, Dragon, Orb, Life, LifeOrb, Health,
S2GreenOrb, S2SpiritParticle, Talisman, S3Egg, SkillPoint, Butterfly, Difficulty, LastLevelPlayed, TimePlayed,
S1Boss, S2Boss, S3Boss, S3BonusEgg, SparxPower_* …

### Sauvegarde vivante : `World.GameState.FalconGameSaveComponent._falconSaveGame` (FalconModuleSaveGame)

- `_saveSlotName` = `FalconSave.106` (même nom que le fichier). `saveDataMapArray` : 9 sections, **seule la [0] est
  remplie** (16 entrées : `Global` + 15 niveaux de Spyro 1 visités). Rôle des 8 autres : non vérifié (Spyro 2 et 3 pas
  encore joués dans ce profil).
- Chaque niveau : `objectDataMap` (TMap<FString, PhasmidObjectSaveDataList>) + `gemCollectionMap`
  (TMap<EInventoryType, GemHashArray>) + `gemHashTypeMap`.
- `Global` → objet `FalconGameState_C_0` : **Life count 26** (vies), **Health count 4** (Sparx), **LifeOrb count 9**,
  **TimePlayed 5761,47 s** (1 h 36), SkillPoint (1, 4, 8), LastLevelPlayed `/LS107_PeacekeeperHome/Maps/`,
  LevelVisit (15 niveaux), Butterfly 3.
- Collines de pierre (`/LS102_StoneHill/Maps/`) : dragons **Gavin, Lindar, Astor, Gildas** (nom dans les paramètres),
  œuf (voleur `BP_CES1011_ThiefBlue…`), sortie, gemmes {rouges 49, vertes 38, bleues 15}.

### Totaux de chaque niveau : `PhasmidGameInventoryMonitor_1.gameMap` (monde persistant)

TMap<"LS1xx_ART_MASTER", TMap<EInventoryType, int>> pour **les 101 niveaux des 3 jeux**. Exemples :

- LS102 (Collines de pierre) : RedGem 49, GreenGem 38, BlueGem 15, Dragon 4, Egg 1, Orb 1, PortalExit 1.
- LS201 (Forêt d'été) : S2RedGem 60, S2GreenGem 40, S2PurpleGem 27, S2YellowGem 10, S2MagentaGem 1, S2GreenOrb 4.
- LS337 (Super tour bonus) : S2RedGem 386, S2GreenGem 352, S2PurpleGem 222, S2YellowGem 135, S2MagentaGem 58.

Avec rouge 1, vert 2, bleu/violet S2 5, or 10, violet S1/magenta 25 (valeurs **non vérifiées** en jeu), on obtient des
totaux ronds : LS102 = 200, LS201 = 400, LS301 = 400, LS337 = 5000. Les gemmes ramassées de LS102 (49/38/15) = 200.

Écart 3 700 / 4 300 : **réglé** (les 600 viennent des deux niveaux de vol terminés, voir « Lecture en direct »).

### Tables de niveaux : `World.GameState._gameLevelMaps` = `LevelMapTableG1/G2/G3` (LevelMapStruct)

Par niveau : `LevelPath` (= clé du niveau en cours), `homeLevel` (monde), `DisplayName` (clé anglaise),
`bossLevel`, `flightLevel`, `progressionMap` (poids pour le % de complétion, pas des totaux). Ex. LS106 Toasty :
boss ; LS105 Sunny Flight : vol ; LS135 Gnasty's Loot : exclu de la progression.

## Noms officiels FR/EN — vérifié (archives du jeu)

`pakchunk0` → `Falcon/Content/Localization/MenuLocalizations/{en-US,fr}/MenuLocalizations.locres` (locres v1,
2 052 entrées chacune). Tables utiles : `LevelDisplayNameTable` (102), `WorldDisplayNameTable` (13),
`BossDisplayNameTable` (9), `TalismanNameTable` (14), `DragonNameTable` (74), `GreenOrbTable` (64),
`LoadingScreenTitles`, `RichPresence`. Ex. Stone Hill → « Collines de pierre », Peace Keepers → « Pacifiques »,
Peace Keepers World → « Monde des Pacifiques », Sunny Villa → « Villa ensoleillée », Ripto → « Ripto ».
Les clés de `LevelDisplayNameTable` sont les `DisplayName` des tables de niveaux (« Gnasty Loot », « Sgt. Byrd Base »…).

## Personnages jouables — vérifié (noms des dossiers dans les archives)

`Characters/Player/` : `CPS1999_Spyro`, `CPS3339_Sheila`, `CPS3340_Bentley`, `CPS3341_SgtByrd`, `CPS3342_Agent9`,
`CPS3344_Sparx`, `CPS1194_SparxNew`, `CPS2999_Rocketship`, skins `CPS1999B/C/D_SpyroVintage…`. Seul Spyro est chargé
en mémoire pour l'instant ; la classe du pion des autres personnages reste **non vérifiée**.

## Autosplitter LiveSplit (source, pas copié)

`https://raw.githubusercontent.com/SirBorris/SpyroAutoSplit/main/SRT_AutoSplitter.asl` (v1.20, Dinopony, SirBorris,
BoredBanana ; référencé par `LiveSplit.AutoSplitters.xml`). Pointeurs fixes pour la version **Steam** (module de
61 046 784 octets), lisant la même chaîne de niveau (`/LS101_ArtisansHome/Maps/`…), le chargement, le menu, le jeu
choisi, la vie de Ripto et de la Sorcière. Leurs adresses ne valent pas pour la version Xbox (module de 0x5AC1000) ;
la réflexion les remplace.

## Lecture en direct par le programme — vérifié (2026-12-14, 03:30-03:45, Sam joue)

- `spyro_rpc/reader.py` sur le vrai jeu : Pacifiques → **Docteur Shemp** (173 gemmes sur 300, `levelStartingTreasure`
  4 300, total calculé **4 473 = 4 300 + 173**) → retour aux Pacifiques (`levelStartingTreasure` **4 600** = total
  calculé **4 600**, dragons 38 → **39**). Le total des gemmes calculé est donc exactement celui du jeu.
- Valeurs des gemmes lues dans le jeu (`Default__BP_Loot_BASE_C.InventoryLootToValue_Map`) : RedGem 1, GreenGem 2,
  BlueGem 5, YellowGem 10, PurpleGem 25, S2RedGem 1, S2GreenGem 2, S2PurpleGem 5, S2YellowGem 10, S2MagentaGem 25.
- Totaux par jeu (somme de `PhasmidGameInventoryMonitor` + niveaux de vol) : Spyro 1 = **14 000** gemmes, 80 dragons,
  12 œufs ; Spyro 2 = **10 000**, 64 orbes, 14 talismans ; Spyro 3 = **20 000**, 150 œufs (149 + 1 bonus).
- **Niveaux de vol de Spyro 1 = 300 gemmes** : 3 700 (gemmes des 13 niveaux) + 2 vols finis × 300 = 4 300 =
  `levelStartingTreasure`. Circuits de Spyro 2 et 3 = 400 (déduit : (10 000 − 8 400) / 4, non mesuré).
- Les objets `EIT_Treasure` de la sauvegarde sont des orbes de vie et des coffres 1-Up, pas des gemmes.
- Santé de Sparx (`PhasmidHealthSystemAttributeSet.HealthCurrent`, max 4) : **4 → 3 → 2** pendant le jeu de Sam
  (coups reçus, couleurs non vues à l'écran). Vies (`Global`, Life count) : 26, 25, 26. Temps de jeu (`TimePlayed`) :
  5 761 → 7 237 → 7 428 s, mis à jour quand le jeu sauvegarde (pas chaque seconde).
- Niveau de vol (sauvegarde) : 5 récompenses `S1FlightReward` (paramètres 3, 1, 5, 4, 20 = Plane, Barrel, Chest, Arch,
  AllInOne) + `FlightResult` « best time » 104,24 s (Vol de jour) et 87,12 s (Vol périlleux).
- Coût : première recherche du moteur 2,8 s (277 806 lectures, une seule fois par version du jeu : ensuite le cache),
  puis **185 lectures et 1 ms par lecture** ; le programme lancé pour de vrai : **1,20 % d'un cœur** (mesuré sur 30 s).
- Programme lancé pour de vrai (`python -m spyro_rpc -v`, 03:42) : « Connecté à Discord », cartes envoyées toutes les
  15-20 s en alternant « 💎 200/200 · 🐉 3/3 · 🥚 1/1 » et « 🏆 Total : 💎 4 600/14 000 · 🐉 39/80 · 🥚 7/12 ».
  Carte vue sur le profil : **pas encore confirmée par Sam**.
- Enregistrement pour les tests : `tests/fixtures/s1_doctor_shemp_in_play.json.gz` (6 595 blocs lus, 232 Ko ; aucun
  pseudo dedans, vérifié par recherche).

## Carte, installateur — vérifié (2026-12-14, 03:50-04:05)

- Sam voit **une seule carte** sur son profil (application officielle, 03:46). Puis, à sa demande : son application
  `1581824617524240386` + champ `name` « Spyro™ Reignited Trilogy » + grande image = icône de l'app officielle (le
  « S », `…/app-icons/1124351995663368222/d98b536bcf64a5995984cc1c9afb3f25.png?size=256`, 256 × 256 au plus) ; pas
  de petite image. La réponse de Discord à `SET_ACTIVITY` **garde** `"name": "Spyro™ Reignited Trilogy"`,
  `"application_id": "1581824617524240386"` et l'image passée par son proxy (`mp:external/…`). Une ou deux
  activités avec l'application de Sam (Discord détecte aussi le jeu) : **pas encore vu par Sam**.
- L'app officielle a aussi une couverture carrée (tête de Spyro, `7a8c79008368017f180486178d75d734`, 233 × 233) :
  gardée en option.
- Journal du programme : Pacifiques → **Canyon aride** (« ⏳ Chargement… » 03:47:59, en jeu 03:48:30, 400/400,
  4/4 dragons) → retour ; **menu principal** 04:00:18 (carte « Menu principal | Décide à quel jeu Spyro jouer »
  envoyée en 32 ms) ; **jeu fermé** 04:00:25 → « Carte effacée » dans la seconde.
- Défaut trouvé et corrigé : le total du jeu perdait le niveau qu'on vient de quitter pendant 15 s (4 400 au lieu de
  4 600), le niveau courant n'étant pas gardé dans la somme complète.
- Installateur : Python 3.13.14 embarquable de python.org, SHA-256
  `90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907` = celle publiée sur la page de la version.
  Version de test (`--test` : sans raccourcis ni entrée dans les applications Windows) installée en silencieux dans
  un dossier temporaire : code de sortie 0, `python.exe -m spyro_rpc --simulate --dry-run` et `Doctor.bat` de la
  copie installée marchent avec le Python embarqué (`sys.path` = python313.zip, python, dossier du programme).
  Piège : sous Git Bash, `/VERYSILENT` devient `C:/Program Files/Git/VERYSILENT` (conversion de chemins MSYS) et
  l'assistant s'ouvre : lancer avec `MSYS_NO_PATHCONV=1`.

## Reste à mesurer en jeu

1. Les gemmes ramassées se mettent-elles à jour **tout de suite** dans `gemCollectionMap` ? (173 lus en plein
   niveau : probable, à confirmer en regardant le compteur bouger.)
2. ~~Le total affiché par le jeu~~ : réglé, voir plus haut (4 600 = 4 600).
3. Chaque état : menu principal, choix du jeu, chargement, pause, cinématique, mort/réapparition, vol, boss.
4. Spyro 2 (orbes, talismans) et Spyro 3 (œufs, personnages) : sections de sauvegarde et classes de pion.
5. Coût CPU d'une lecture complète par seconde.
