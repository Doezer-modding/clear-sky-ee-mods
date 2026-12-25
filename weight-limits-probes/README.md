# Enhanced Edition weight-limit probes

Build with `python weight-limits-probes/build.py`. This produces one script-only
ZIP per game in `dist/`. See [SoC run instructions](soc/RUN-ME.md) and
[CoP run instructions](cop/RUN-ME.md). The console triggers the probe directly;
no vanilla script or input binding is replaced. Reports append to the game's
`$logs$` folder, and an in-game message confirms the report filename.

## Offline findings

The local GOG `xrEngine.exe` files both report `1.10.3+68-42` but have distinct
SHA-256 fingerprints (recorded in the builder). Addresses below are preferred
PE virtual addresses, not live addresses. Neither probe uses these offsets.

| Evidence | Shadow of Chornobyl EE | Call of Prypiat EE |
| --- | --- | --- |
| Actor to inventory | `actor + 0x4b8` (`0x14040ecb0`) | `actor + 0x528` (`0x14044004c`) |
| Inventory fields | `+0x94` base max (`0x140451d61`, `0x14043d776`), `+0x98` cached total (`0x140452060`) | `+0x94` base max (`0x14047892f`, `0x140466fb6`), `+0x98` cached total (`0x140478c90`) |
| Actor to condition | `actor + 0xd48` (`0x1403c0842`) | `actor + 0xda0` (`0x1403e4e24`) |
| Walk threshold | `condition + 0x160` (`0x14040e457`): movement compares total weight against this plus the outfit's `additional_inventory_weight` (`0x14040ec8b`–`0x14040ecbc`). | `condition + 0x1e0` (`0x14043ec74`): movement compares total weight against this plus the outfit's and equipped artifacts' `additional_inventory_weight` (`0x1403e4e20`, `0x1403e4e60`, `0x14054b852`, `0x140440036`). |
| Other capacity paths | Outfit `additional_inventory_weight2` is added to base max in a separate calculation (`0x14043df70`). No belt bonus in the traced walk check. | A separate capacity calculation adds outfit `additional_inventory_weight2` (`0x1404677f0`); another adds the first outfit bonus and belt artifact bonuses to base max (`0x1403e4d70`). Do not treat all capacity calculations as interchangeable. |

Both vanilla archives configure `[inventory] max_weight = 50` and
`[actor_condition] max_walk_weight = 60`. `inv_max_weight` is an optional
inventory-owner config override, not evidence of a Lua setter. CoP also has
internal update paths that adjust both live fields (`0x14043f9fc`–`0x14043fa14`
and `0x14043fcf4`–`0x14043fd0c`), separate from the config defaults.

Both engines register `get_current_outfit`, `iterate_belt`, `run_string` and
`CPPLog`. The `set_weight` registrations are on `action_base`
(`0x1406b96b0` SoC, `0x1406bfc13` CoP); the targets store a 16-bit action value,
not kilograms. No actor/inventory carry or walk getter/setter or equipment-bonus
setter was verified. CoP's `xr_effects` loot budget is unrelated. A native load,
read or internal update does not establish a Lua binding.

The probes check the remaining candidate names at runtime. A matching,
reversible setter readback would confirm a writable Lua value, not a gameplay
effect. Movement and save/load behavior would still need a separate test before
porting. Neither game was launched during offline validation.
