# Clear Sky Enhanced Edition mods

- **Faster Crouching**: crouch movement factor 0.30 -> 0.60.
- **No Exclusive Upgrades**: both options of every either/or upgrade can be bought.

## Build

Needs Node.js, Windows and your own copy of the game.

    node build.js ["path to the game folder"]

The zips land in `dist/`. Built files contain game data, so they are not committed. Rerun after a game update.

`lib/xrdb.js` (reads `configs.db`) comes from the
[Clear Sky Vortex extension](https://github.com/Doezer-modding/CSEE-Vortex-Extension).

## Publishing

One Nexus page per mod, under the Enhanced Edition. Texts are in `pages/`, banners in `art/`
(redraw with `art\banners.ps1`). Test each mod in game before uploading.

Game files and artwork belong to GSC Game World.
