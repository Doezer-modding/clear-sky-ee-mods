# S.T.A.L.K.E.R. Enhanced Edition mods

## Clear Sky EE
- **Faster Crouching**: crouch movement factor 0.30 -> 0.60.
- **No Exclusive Upgrades**: both options of every either/or upgrade can be bought.
- **Faster Bolt Throw**: bolt throw animation at 4x speed.
- **Faster Pistol Draw**: main weapons are put away and pistols drawn at 3x speed.
- **Camp Names**: a marker on the PDA map for every named camp, with the name on hover. Built by `node build-camp-names.js`; check: `python -I tests/test_camp_names.py`.
- **Teleport**: F7 opens a map of the area, a click moves you there, with 10 seconds of protection. A list beside the map takes you to other areas you have visited (the others are greyed out). Built by `node build-teleport.js`; check: `python -I tests/test_teleport.py`.
- **Unload All Weapons**: an inventory button (and the U key) that unloads every weapon you have not equipped. Built by `node build-unload-all.js`; check: `python -I tests/test_unload_all.py`.
- **Artifact Loadouts**: three artifact loadout slots in the inventory (LOADOUTS button or F10): save the belt, preview the stat changes, then equip. Clear Sky EE GOG 1.10.3+68-42 only. Built by `node build-artifact-loadouts.js`; check: `python -I tests/test_artifact_loadouts.py`.
- **Forgiving Falls**: makes smaller drops safer and medium falls less punishing. It replaces `actor.ltx`; enable the Clear Sky EE extension's optional `.ltx` merging to combine it with Faster Crouching or other mods that change different settings in that file.

- **Runtime Weight Limits**: A "Set limit" button under the inventory weight (or F11) sets a carry limit, with a 20 kg walking allowance. Clear Sky EE GOG 1.10.3+68-42 only. Build locally with `node build-runtime-weight-limits.js ["path to the game folder"]`; check with `python -I tests/test_runtime_weight_limits.py`. The build reads the base scripts from your game; the generated ZIP is not checked in.

## Shadow of Chornobyl EE
- **CoP-Inspired Inventory**: an inventory-only reskin with a right-hand backpack and regrouped equipment. See the [build and install guide](pages/ee-ports/soc-inventory-ui.md).
- **Wait Anywhere**: F6 opens a window to let 1 to 12 hours pass (fade to black, fast clock, full stamina), refused near enemies, while bleeding or irradiated. Adds one line to `bind_stalker.script`. Build locally with `node build-wait-anywhere.js ["path to the game folder"]`; check with `python -I tests/test_wait_anywhere.py`.

## Last Save Main Menu (Clear Sky, Shadow of Chornobyl, Call of Prypiat EE)

One mod per game, plus two variants for players of a menu-layout mod.

- `Last Save Main Menu (Clear Sky EE)`, `... (Shadow of Chornobyl EE)`, `... (Call of Prypiat EE)`
- `... (Clear Sky EE) - Centered UI patch`: for "ClearSky Enhanced Centered UI".
- `... (Call of Prypiat EE) - Unofficial Patch version`: for "Unofficial Call of Prypiat Enhanced Edition Patch" 2.0.4.

What it does:
- At game startup the main menu shows the "Last save" button, which the game normally hides until you have loaded or saved something in the session.
- On the main page, pressing Enter loads your most recent save whatever button is highlighted. Enter is unchanged in sub-menus, dialogs or in-game.
- No saves yet: the menu is unchanged.

Each mod replaces `gamedata/scripts/ui_main_menu.script` (a copy of the game's own script with three small additions) and every `ui_mm_main*.xml` menu layout file of the game (Last save moved to the top of the start menu, nothing else changed). Other mods that replace these files will conflict. Menu-layout mods such as "ClearSky Enhanced Centered UI" replace `ui_mm_main_16.xml`: choose which one wins in Vortex; if the layout mod wins, Last save stays in its own position in the menu.

- Centered UI patch: same script plus Centered UI 1.0.1's own `ui_mm_main_16.xml` and `ui_mm_main_c_16.xml` with only Last save moved to the top. Install Centered UI first and make the patch load after it. Do not install both Clear Sky files together.
- Unofficial Patch version: the Unofficial Patch's own `ui_mm_main_16.xml` with only Last save moved to the top, plus the game's other three menu files. Install the Unofficial Patch first and make this one load after it. Do not install both Call of Prypiat files together.

Install: in Vortex, install the zip for your game, then deploy. Manually, copy the `gamedata` folder from the zip into the game folder.
Uninstall: in Vortex, disable or remove the mod, then deploy. Manually, delete `gamedata/scripts/ui_main_menu.script` and the `ui_mm_main*.xml` files of the mod from the game folder.

## Doezer's CS Zone Kit

Bug fixes, crash fixes and optional tweaks for Clear Sky EE, picked in a FOMOD installer. Core fixes include artefact respawn, task/storyline, dialogue, robbery, stash and rare-crash fixes. Inspired by the Sky Reclamation Project (SRP) by Decane, used with permission. Details: `fix-pack/README.txt`; Nexus page text: `pages/clear-sky-ee-fix-pack.txt`.

Build: `python fix-pack/build_fomod.py` assembles `dist/Clear Sky EE Fix Pack.zip` (and a `.fomod` copy) from the zips in `fix-pack/pieces/`. It needs the [Clear Sky Vortex extension](https://github.com/Doezer-modding/CSEE-Vortex-Extension) checked out under `../../extensions/csee_vortex_extension` and your own copy of the game.

## Build

Needs Node.js, Windows and your own copy of the games. Both scripts share `lib/xrdb.js` and write the mod files to `mods/`, which is committed so the publish workflow can zip it; local zips land in `dist/`. Each script only rewrites its own mods.

    node build.js ["path to the Clear Sky EE folder"]
    node build-last-save.js [cs|soc|cop|cs-centered|cop-unofficial [folder or zip of the other mod]]

The two variants read the other mod's menu files from the Vortex staging folder (paths in `build-last-save.js`); when it is missing they are skipped and their committed output is kept.

Checks for Last Save: `node tools/test_build.js`, and `python tools/luacheck.py <game folder> <script>...` compiles the generated scripts with the game's own `lua51.dll`.

`lib/xrdb.js` (reads `configs.db`) comes from the
[Clear Sky Vortex extension](https://github.com/Doezer-modding/CSEE-Vortex-Extension).

## Publishing

One Nexus page per mod, under the Enhanced Edition. Texts are in `pages/`, banners in `art/`
(redraw with `art\banners.ps1` and `art\banners-last-save.ps1`). Test each mod in game before uploading. New versions go up through
the "Publish to Nexus Mods" workflow in the Actions tab; the Last Save mods need their `NEXUS_FILE_ID_LAST_SAVE_*` variables first (see the workflow header).
Runtime Weight Limits is updated manually on [Nexus Mods](https://www.nexusmods.com/stalkerclearskyenhancededition/mods/33):
build its ZIP locally with `node build-runtime-weight-limits.js` and upload it from the mod's Files tab. The Actions runner has no copy of the game.
The SoC EE port ([Nexus](https://www.nexusmods.com/stalkershadowofchornobylenhancededition/mods/56)) goes up through the workflow
(`Runtime-Weight-Limits-SOC-EE`), which builds it from `runtime-weight-limits\build-ee.py` without the game.
The CoP EE port is uploaded manually: build both with `python -I runtime-weight-limits\build-ee.py`; page texts are
`pages/runtime-weight-limits-{shadow-of-chornobyl,call-of-prypiat}-ee.txt` and their banners are `art/runtime-weight-limits-{soc,cop}-banner.jpg`, edits of the Clear Sky artwork.

Game files and artwork belong to GSC Game World. Banners and the Last Save code were made with AI assistance.
