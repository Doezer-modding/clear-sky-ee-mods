# Shadow of Chornobyl EE: weight probe

**Do not run the console test below on the tested GOG setup.** Even a trivial
`run_string` command crashed with this probe and Runtime Weight Limits disabled.
Use a non-console test instead.

1. Close the game. In Vortex's Shadow of Chornobyl EE profile, remove the
   previous **SoC-EE-Weight-Probe** mod (keep its downloaded archive), then
   install the updated `SoC-EE-Weight-Probe.zip` from Downloads, enable it, and
   deploy. It adds only `gamedata\scripts\soc_ee_weight_probe.script`; there
   should be no file conflict. Disable any mods that change inventory or weight.
2. Load a disposable save. Open inventory (`I` by default) and note the
   **current** weight, not the maximum. Close inventory.
3. In PowerShell opened in that game's install root, replace `42.3` with the
   weight you saw (use a decimal point), then run:

   ```powershell
   $kg = '42.3'
   'run_string soc_ee_weight_probe.run("{0}", {1})' -f (Get-FileHash .\xrEngine.exe -Algorithm SHA256).Hash, $kg
   ```

4. In-game, press the console key (`~`/backtick by default), paste or type the
   printed command, and press Enter. Optionally repeat with an outfit equipped
   to report its fields. Do not save; quit first if the report contains
   `restore=FAILED`.
5. The probe shows a game-news confirmation and appends the report to
   `%USERPROFILE%\Saved Games\stalker shadow of chornobyl - ee\GOG\logs\soc_ee_weight_probe.txt`.
   Send the newest complete report, including `BEGIN`, `SET`, `ERROR`, and `END`
   lines. If no confirmation appears, check the file and send any console error.
6. With the game closed, delete only `gamedata\scripts\soc_ee_weight_probe.script`.

If Lua has no live total getter, the probe records the inventory UI value you
entered. A nonmatching SHA-256 disables setter calls. The probe never writes
native memory or config; it only calls candidate Lua setters that have a callable
getter and a numeric baseline, and immediately attempts to restore the baseline.
