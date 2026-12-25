"""Run after building: python -I tests/test_ee_weight_probes.py [GOG games root]."""

import ctypes as C
from hashlib import file_digest
from pathlib import Path
import sys
from zipfile import ZipFile

DIST = Path(__file__).resolve().parents[1] / "dist"
GAMES = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Games\GOG Galaxy\Games")
CASES = """
local calls, lines, value, behavior = {}, {}, 50
function CPPLog(line) lines[#lines + 1] = line end
local function logged(text)
    return table.concat(lines, "\\n"):find(text, 1, true) ~= nil
end
local outfit = { section = function() return "probe_outfit" end }
local artifact = { section = function() return "probe_artifact" end }
db = { actor = {
    get_current_outfit = function() return outfit end,
    iterate_belt = function(_, visit, context) visit(context, artifact) end,
    get_actor_max_weight = function() return value end,
    set_actor_max_weight = function(_, weight)
        calls[#calls + 1] = weight
        if weight == 50 and behavior == "failed-restore" then error("restore rejected") end
        value = weight
        if weight == 51 and behavior == "write-error" then error("failed after mutation") end
    end,
} }
function system_ini()
    return {
        section_exist = function() return true end,
        line_exist = function(_, _, key) return key == "max_walk_weight" end,
        r_float = function() return 60 end,
    }
end

run(string.rep("a", 64), 32.7)
assert(#calls == 0 and logged("skipped=unrecognized-build"))
assert(logged("current_kg=32.7 source=inventory-ui-transcribed"))
assert(logged("[actor_condition] max_walk_weight=60"))
assert(logged("GET outfit[probe_outfit].get_additional_inventory_weight missing"))
assert(logged("GET belt#1[probe_artifact].get_additional_weight missing"))

lines = {}
db.actor.get_current_weight = function() return 32.73 end
run(ACTUAL_SHA256, 32.7)
assert(#calls == 2 and calls[1] == 51 and calls[2] == 50 and value == 50)
assert(logged("current_kg=32.73 source=lua-getter hud_kg=32.7"))
assert(logged("after=51 final=50 round-trip=matched restore=verified"))
assert(logged("END status=complete"))

lines, behavior = {}, "write-error"
run(ACTUAL_SHA256, 32.7)
assert(value == 50 and logged("write-error=") and logged("restore=verified"))
assert(logged("round-trip=not-matched"))

lines, behavior = {}, "failed-restore"
run(ACTUAL_SHA256, 32.7)
assert(logged("restore=FAILED") and logged("END status=aborted"))
assert(not logged("GET actor.get_max_weight"))
"""


def check(label, game_name):
    game = GAMES / f"STALKER {game_name} - EE"
    with (game / "xrEngine.exe").open("rb") as engine:
        digest = file_digest(engine, "sha256").hexdigest().upper()
    script = f"gamedata/scripts/{label.lower()}_ee_weight_probe.script"
    with ZipFile(DIST / f"{label}-EE-Weight-Probe.zip") as archive:
        assert archive.namelist() == [script]
        source = archive.read(script)

    lua = C.CDLL(str(game / "lua51.dll"))
    lua.luaL_newstate.restype = C.c_void_p
    lua.luaL_openlibs.argtypes = [C.c_void_p]
    lua.luaL_loadbuffer.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t, C.c_char_p]
    lua.lua_pcall.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int]
    lua.lua_tolstring.argtypes = [C.c_void_p, C.c_int, C.c_void_p]
    lua.lua_tolstring.restype = C.c_char_p
    lua.lua_close.argtypes = [C.c_void_p]
    state = lua.luaL_newstate()
    assert state
    try:
        lua.luaL_openlibs(state)
        for code in (source, (f'local ACTUAL_SHA256 = "{digest}"\n' + CASES).encode("ascii")):
            if lua.luaL_loadbuffer(state, code, len(code), b"weight_probe") or lua.lua_pcall(state, 0, 0, 0):
                raise AssertionError(lua.lua_tolstring(state, -1, None).decode())
    finally:
        lua.lua_close(state)
    print(f"{label}: ZIP, analyzed fingerprint, LuaJIT and diagnostic cases passed")


check("SoC", "Shadow of Chornobyl")
check("CoP", "Call of Prypiat")
