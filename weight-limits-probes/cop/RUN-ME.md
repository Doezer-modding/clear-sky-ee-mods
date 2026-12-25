# Call of Prypiat EE: weight probe

1. Close the game. Open `CoP-EE-Weight-Probe.zip` and copy its `gamedata`
   folder into the CoP EE install root (next to `xrEngine.exe`). It adds only
   `gamedata\scripts\cop_ee_weight_probe.script`. Do not overwrite a file or use
   Vortex. Disable any mods that change inventory or weight for this test.
2. Load a disposable save. Open inventory (`I` by default) and note the
   **current** weight, not the maximum. Close inventory.
3. In PowerShell opened in that game's install root, replace `42.3` with the
   weight you saw (use a decimal point), then run:

   ```powershell
   $kg = '42.3'
   'run_string cop_ee_weight_probe.run("{0}", {1})' -f (Get-FileHash .\xrEngine.exe -Algorithm SHA256).Hash, $kg
   ```

4. In-game, press the console key (`~`/backtick by default), paste or type the
   printed command, and press Enter. Optionally repeat with an outfit and a
   weight-boosting artifact equipped. Do not save; quit first if the log reports
   `restore=FAILED`.
5. Send all `[ee-weight-probe CoP]` lines from `xray.log`, from `BEGIN`
   through `END`, including any `ERROR` or `SET` lines. GOG normally uses
   `%USERPROFILE%\Saved Games\stalker call of prypiat - ee\GOG\logs`;
   otherwise use the game's `$logs$` location. If no probe lines appear, send the
   console error and the SHA-256 from step 3.
6. With the game closed, delete only `gamedata\scripts\cop_ee_weight_probe.script`.

If Lua has no live total getter, the probe records the inventory UI value you
entered. A nonmatching SHA-256 disables setter calls. The probe never writes
native memory or config; it only calls candidate Lua setters that have a callable
getter and a numeric baseline, and immediately attempts to restore the baseline.
