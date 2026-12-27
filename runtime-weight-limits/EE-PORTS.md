# Runtime Weight Limits for SoC EE and CoP EE

These ports support the analyzed 64-bit GOG `1.10.3+68-42` builds. They
change the current actor's two live base limits without editing game config.
Both games persist your preference. Both open the dialog from a button in the
inventory and support F11 as a shortcut.

Build both downloads with `python -I runtime-weight-limits\build-ee.py`.
The build does not need either game installed.

- **SoC:** Install `Runtime-Weight-Limits-SoC-EE-0.2.4.zip` normally in
  Vortex with the [SoC EE extension](https://www.nexusmods.com/site/mods/2797)
  version **1.1.3 or newer**. Fully restart Vortex after updating the
  extension. It adds one hook to the stock actor binder from your
  `resources\configs.db` while staging the mod. Disable older versions and
  weight probes, and enable script merging if another mod changes that script. Do not use `run_string`
  on the tested GOG setup: it crashed even with no mods installed. A private
  `actor_binder:update` test on the same setup applied 3/8 kg from 250/300 kg
  while carrying 13 kg: walking stopped, then resumed after the original
  limits were restored.
- **CoP:** Install `Runtime-Weight-Limits-CoP-EE-0.2.5.zip` normally in
  Vortex with the [CoP EE extension](https://www.nexusmods.com/site/mods/2798)
  version **1.1.3 or newer**. It reads the two stock scripts from your
  `resources\configs.db` and applies the hooks while staging the mod. No
  command-line tools or manual assembly are needed. Remove older CoP
  versions before deploying, and enable script merging if another mod
  changes the inventory menu or actor binder.

## SoC controls

Open the inventory and click **Weight limits** at the bottom right, next to
**Exit** (keyboard and mouse), or press **F11** with no menu open.
**Apply**, **Reset**, **Cancel** and **Esc** work as in CoP. Closing the
dialog returns you to the inventory. The button is drawn over the stock and
CoP-style inventory layouts and needs the supported GOG build; on other builds
it stays hidden and F11 still works. If the button is missing, send
`GOG\logs\soc_weight_limits_ui.txt`: it records which check hid the button.

## CoP inventory controls

CoP 0.2.2 fixes the crash when opening the dialog. It waits for the inventory
to close without calling the unavailable `level.main_input_receiver` binding.
It includes the 0.2.1 fix for the inventory button's `SetText` error.

Open the inventory and click **Set limit (F11)** below the weight row or press
**F11** (keyboard and mouse). **Apply** accepts a whole carry limit from 1 to
10,000 kg and sets the base walk limit to carry plus 20 kg. The preference
is reapplied after loading a save or restarting. **Reset** restores the
original limits and removes the saved preference. **Cancel** and **Esc**
do not change either limit.

The CoP console setter passed an in-game smoke test in 0.1.0. To verify
the new UI, use a disposable save, apply 25 kg through the button, check
that a 46–59 kg load now prevents walking, reload, and confirm the limit
was reapplied. Use **Reset** and confirm you can walk again. Reopen the
dialog with F11 and confirm **Cancel** leaves the value unchanged.

## CoP console smoke test

1. Disable other weight mods. Load a disposable save without a weight-boosting
   outfit or artifacts. Carry between 46 and 59 kg and confirm you can walk.
2. Open the console and enter `run_string ee_runtime_weight_limits.current()`.
   Close the console and record the displayed starting limits.
3. Enter `run_string ee_runtime_weight_limits.set(25)`. Close the console.
   The confirmation should show base carry **25 kg** and base walk **45 kg**.
   Check the inventory capacity, then confirm the same load prevents walking.
   This distinguishes a live gameplay change from a readback alone.
4. Enter `run_string ee_runtime_weight_limits.reset()`. Confirm that the
   original limits return and you can walk again. Quit without saving during
   this test.

If the script reports that the build, actor, or limits could not be
verified, do not try a different build's ZIP. If rollback fails, reload
without saving.

## Native layout evidence

See [probe findings](../weight-limits-probes/README.md) for references for
the carry and walk fields. The `get_current_outfit` registrations independently
lead to the wrapped game-object dereference at `+0x48` in SoC
(`0x1407be266` -> `0x1404d5189`) and CoP (`0x140823584`). The actor vtables
come from the zero-offset MSVC `CActor` RTTI locators, at `0x140c3da98`
(SoC) and `0x140cfcde8` (CoP). The movement checks read back to the actor from
the condition at `+0x118` (SoC `0x14040eca9`) and `+0x168`
(CoP `0x140440041`). The script checks the PE build fields, actor vtable,
condition backlink, and writable pages before changing either limit. It does
not patch engine code.

`python -I tests\test_ee_runtime_weight_limits.py` verifies the CoP ZIP's
patches against the local stock scripts. It exercises both ports using
the games' LuaJIT DLLs and isolated Windows memory to verify build guards,
live-field round trip, rollback and CoP preference restore.
`python -I tests\test_runtime_weight_limits.py --cop-ui` also exercises the
packaged CoP dialog's click and keyboard behavior with mocked engine UI APIs.
