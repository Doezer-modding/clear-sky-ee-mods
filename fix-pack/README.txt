Doezer's CS Zone Kit (was Clear Sky EE Fix Pack) for S.T.A.L.K.E.R. Clear Sky Enhanced Edition
Many fixes and tweaks inspired by the Sky Reclamation Project (SRP) by Decane and its contributors, used with permission. Report problems on this mod's page, not to the SRP team.

THE MOD
- "Clear Sky EE Fix Pack.zip": fixes and optional tweaks, chosen in the installer.
The other zips are the pieces the installer is built from (build_fomod.py).
You do not need to install them.

HOW TO USE
1. In Vortex, turn on ".ltx merging" on the Mod conflicts page, then restart Vortex.
2. Drag the zip onto the Mods page and pick your options, enable it, deploy.
   The options on the Fixes page are ticked at the start, except dragging mutant corpses.
   The Interface page also offers a "Last Save button" (none, standard or Centered UI patch)
   and the Extras page offers Faster Crouching, Faster Pistol Draw, Faster Bolt Throw, Unload All Weapons and the
   Sleeping bag; all are off at the start.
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
- Artefacts come back after the respawn delay counted in game time (4 real hours at the default speed), so sleeping or waiting counts. Each anomaly zone saves only its own artefacts (from SRP), a per-frame debug loop is removed, and the save format is unchanged.
- English armor descriptions state how many artefacts each suit holds and can be upgraded to.
- Cordon, Agroprom, Limansk and Army Warehouses task transitions no longer strand the
  storyline, fail a valid rescue, or repeat an overdue task; lever positions survive reloads.
- Random faction tasks select their faction-specific rewards, and the Cordon bus-stop
  squad no longer starts its scripted fight early.
- Wounded-NPC rewards use the correct speaker, robbery NPCs are usable again after a
  hold-up, Yar accepts the bloodsucker PDA while it is in inventory, and player-filled
  stash boxes do not increase the stashes-found counter.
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
- Sleeping bag (Extras page): ADDS A NEW ITEM TO YOUR SAVE. After you have played with it, keep
  it installed, or saves made with it will likely not load. You get the bag as soon as you load;
  use it from the inventory.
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
