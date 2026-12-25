# Runtime Weight Limits for SoC EE and CoP EE

These console-only ports support the analyzed 64-bit GOG `1.10.3+68-42`
builds. Unlike the Clear Sky release, they have no inventory button and do not
persist your preference. They change the current actor's two live base limits,
not the game configuration, and leave the engine's equipment modifiers intact.

Build with `python -I runtime-weight-limits\build-ee.py`. Install the ZIP for
your game (`Runtime-Weight-Limits-SoC-EE-0.1.0.zip` or
`Runtime-Weight-Limits-CoP-EE-0.1.0.zip`) while the game is closed. Each ZIP
contains one new script and replaces no vanilla files.

## In-game smoke test (still pending)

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

Repeat after a fresh launch to test the other game. If the script reports that
the build, actor, or limits could not be verified, do not try a different
build's ZIP. If rollback fails, reload without saving.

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

`python -I tests\test_ee_runtime_weight_limits.py` exercises the packaged
scripts with the games' LuaJIT DLLs and isolated Windows memory. It verifies
the build guards, live-field round trip, and rollback, but does not establish
that the mod works in a running game.
