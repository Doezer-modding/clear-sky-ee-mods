Clear Sky EE Fix Pack for S.T.A.L.K.E.R. Clear Sky Enhanced Edition
Many fixes and tweaks inspired by the Sky Reclamation Project (SRP) by Decane and its contributors, used with permission. Report problems on this mod's page, not to the SRP team.

TWO MODS
- "Clear Sky EE Fix Pack.zip": two sets of fixes plus 20 options, chosen in the installer.
- "Clear Sky EE Fix Pack - Sleeping bag.zip": separate, because it changes your save (see below).
The other zips are the pieces the installer is built from (build_fomod.py).
You do not need to install them.

HOW TO USE
1. In Vortex, turn on ".ltx merging" on the Mod conflicts page, then restart Vortex.
2. Drag the zip onto the Mods page and pick your options, enable it, deploy.
   The options on the Fixes page are ticked at the start, except dragging mutant corpses.
   The Interface page also offers a "Last Save button" (none, standard or Centered UI patch)
   and the Extras page offers Faster Crouching, Faster Pistol Draw and Unload All Weapons; all are off at the start.
3. To change options later: on the Mods page, reinstall the mod, then deploy.
4. Launch and load a save (or start a new game), not only the menu.
5. If it crashes, reinstall and add fewer options at a time.

CORE FIXES
One box with the original game's bugs and rare crashes:
- Small guards on your game's own scripts and one missing backpack model (smart terrain capture, campfire, missing squads, empty load list, and similar).
- NPCs are no longer set up before the player exists, which could corrupt them and the save.
- An NPC no longer goes offline while you talk, trade or upgrade.
- A squad commander can always take a job, so a full camp no longer crashes the game.
- The Garbage basement mugging no longer deletes an object that could corrupt later saves.
- Wolf and Wild Napr dying while far away is now noticed, so their tasks cancel properly.
  This may only take effect in a new game (not checked).
- Mutants behave aggressively in scripted encounters, squads leave the Flea Market to capture,
  the heat pipeline teleport task cancels properly, patrols speak in their faction's voice,
  mercenaries no longer sound like loners.
- Left out: Hog's walkie-talkie fix (this game's sound code is inside the engine), a CNPP
  ambient sound fix (it patches an SRP-only script) and the version number on the main menu.
- Alternative ballistics now also uses ragdoll deaths instead of canned animations.
Not tested in game. The ones that touch every NPC that spawns: if people stand idle or the game
crashes on load, untick Core fixes and tell me. A new game is safest.

OTHER FIXES
- Agroprom base attack fix: the stalker base trader (Thrush) and mechanic (Aydar) and the Duty barman (Kolobok) keep their hands up once enemies take the base.
- Garbage crow shooting record fix: Flayer's record no longer rises by itself.

WHAT DIFFERS FROM SRP
- Only allies on map: shows friendly squads only, neutrals are hidden too (PDA map).
- Less frequent emissions: the chance of an emission no longer climbs after each miss.
- No emissions: random ones only; scripted story emissions should still happen.
- Real weapon names: English and Russian only.
- Less grenade spam: 2 characters SRP changes do not exist in your game.
- Alternative ballistics: SRP's ammo icon pictures are left out, and settings SRP only
  deletes are left as your game has them.
- Alternative ballistics with Restored pistol ironsights: the ironsights option sets the
  pistol aiming position.

BACK UP YOUR SAVES BEFORE THESE
- Sleeping bag: ADDS A NEW ITEM TO YOUR SAVE. After you have played with it, do not remove
  the mod, or saves made with it will likely not load. You get the bag as soon as you load;
  use it from the inventory. Its inventory icon may look wrong.
  In Vortex, load it after the Fix Pack. If you also ticked "No intro videos", choose the
  Fix Pack for ui_movies.xml under "Edit individual files".
- Prefilled stashes: stashes hold their loot before anyone marks them. Works on a game in
  progress; a stash you were already told about may get its loot a second time.
  SRP's "Randomized" variant is not built.
- Alternative ballistics: new damage and ammunition values in 64 files. It overlaps your
  ironsight and field of view mods, stamina and x3: check the choices on the Mod conflicts page.

WHAT TO TEST, riskiest first (none of these has been run in game)
- Sleeping bag: use it, pick the hours, sleep, check you wake up and time has passed.
- Prefilled stashes: open a stash you have not been told about; it should hold something.
- Alternative ballistics: fire a few weapons and fight a few enemies.
- Core fixes: load a save and play a while, do Wolf's rescue tasks.
- Move faster through water and Smaller player icon: walk into water, open the PDA map.
- No weapon sway when strafing: two old animation files. Walk left and right.
- No intro videos: restart the game, you should reach the menu directly.
- No enemy minimap markers: check the minimap near enemies.
- No weapon dropping on death: kill an enemy, look for their weapon.
- Restored pistol ironsights: aim each pistol. It overlaps your ironsight mods; choose values
  on the Mod conflicts page.
- Weaker machine gun nests, crosshair, inventory icons, stealth: look and play.
