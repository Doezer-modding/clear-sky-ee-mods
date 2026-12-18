# Clear Sky Enhanced Edition mods

- **Faster Crouching**: crouch movement factor 0.30 -> 0.60.
- **No Exclusive Upgrades**: both options of every either/or upgrade can be bought.

## Build

Needs Node.js, Windows and your own copy of the game.

    node build.js ["path to the game folder"]

The mod files land in `mods/`, which is committed so the publish workflow can zip it; local zips land in `dist/`.

`lib/xrdb.js` (reads `configs.db`) comes from the
[Clear Sky Vortex extension](https://github.com/Doezer-modding/CSEE-Vortex-Extension).

## Publishing

One Nexus page per mod, under the Enhanced Edition. Texts are in `pages/`, banners in `art/`
(redraw with `art\banners.ps1`). Test each mod in game before uploading. New versions go up through
the "Publish to Nexus Mods" workflow in the Actions tab.

Game files and artwork belong to GSC Game World.
