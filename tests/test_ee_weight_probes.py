"""Run after building: python -I tests/test_ee_weight_probes.py [GOG games root]."""

import ctypes as C
from hashlib import file_digest
from pathlib import Path
import sys
from zipfile import ZipFile

DIST = Path(__file__).resolve().parents[1] / "dist"
GAMES = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Games\GOG Galaxy\Games")
CASES = """
local calls, value, behavior, reports, news, fail_write = {}, 50, nil, {}, {}, false
package.loaded.ffi = {
    cdef = function() end,
    cast = function(_, value) return value end,
    new = function() return { [0] = 0 } end,
    load = function(name)
        assert(name == "kernel32")
        return {
            CreateFileA = function(path, access, share, security, disposition, flags, template)
                assert(path == string.lower(TARGET) .. "_ee_weight_probe.txt"
                    and access == 4 and disposition == 4)
                return 123
            end,
            WriteFile = function(file, text, size, written)
                assert(file == 123 and #text == size)
                if fail_write then return 0 end
                reports[#reports + 1] = text
                written[0] = size
                return 1
            end,
            CloseHandle = function(file) assert(file == 123) return 1 end,
        }
    end,
}
function getFS()
    return { update_path = function(_, alias, name)
        assert(alias == "$logs$")
        return name
    end }
end
local outfit = newproxy(true)
getmetatable(outfit).__index = { section = function() return "probe_outfit" end }
getmetatable(outfit).__tostring = function() error("No such operator defined") end
local artifact = { section = function() return "probe_artifact" end }
db = { actor = {
    give_game_news = function(_, title, text)
        news[#news + 1] = { title, text }
    end,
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
assert(#calls == 0 and reports[1]:find("skipped=unrecognized-build", 1, true))
assert(reports[1]:find("current_kg=32.7 source=inventory-ui-transcribed", 1, true))
assert(reports[1]:find("[actor_condition] max_walk_weight=60", 1, true))
assert(reports[1]:find("GET actor.get_current_outfit value=<userdata>", 1, true))
assert(reports[1]:find("GET outfit[probe_outfit].get_additional_inventory_weight missing", 1, true))
assert(reports[1]:find("GET belt#1[probe_artifact].get_additional_weight missing", 1, true))
assert(reports[1]:find("END status=complete", 1, true))
assert(news[1][1] == "Weight probe"
    and news[1][2] == "Report saved: " .. string.lower(TARGET) .. "_ee_weight_probe.txt")

reports, news = {}, {}
db.actor.get_current_weight = function() return 32.73 end
run(ACTUAL_SHA256, 32.7)
assert(#calls == 2 and calls[1] == 51 and calls[2] == 50 and value == 50)
assert(reports[1]:find("current_kg=32.73 source=lua-getter hud_kg=32.7", 1, true))
assert(reports[1]:find("after=51 final=50 round-trip=matched restore=verified", 1, true))
assert(reports[1]:find("END status=complete", 1, true))
assert(news[1][2] == "Report saved: " .. string.lower(TARGET) .. "_ee_weight_probe.txt")

reports, behavior = {}, "write-error"
run(ACTUAL_SHA256, 32.7)
assert(value == 50 and reports[1]:find("write-error=", 1, true) and reports[1]:find("restore=verified", 1, true))
assert(reports[1]:find("round-trip=not-matched", 1, true))

reports, behavior = {}, "failed-restore"
run(ACTUAL_SHA256, 32.7)
assert(reports[1]:find("restore=FAILED", 1, true) and reports[1]:find("END status=aborted", 1, true))
assert(not reports[1]:find("GET actor.get_max_weight", 1, true))

reports, news, fail_write = {}, {}, true
local saved, report_error = pcall(run, ACTUAL_SHA256, 32.7)
assert(not saved and tostring(report_error):find("could not write complete report file", 1, true))
assert(news[1][2]:find("Report write FAILED:", 1, true))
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
        prefix = f'local ACTUAL_SHA256 = "{digest}"\nlocal TARGET = "{label}"\n'
        for code in (source, (prefix + CASES).encode("ascii")):
            if lua.luaL_loadbuffer(state, code, len(code), b"weight_probe") or lua.lua_pcall(state, 0, 0, 0):
                raise AssertionError(lua.lua_tolstring(state, -1, None).decode())
    finally:
        lua.lua_close(state)
    print(f"{label}: ZIP, analyzed fingerprint, LuaJIT and diagnostic cases passed")


check("SoC", "Shadow of Chornobyl")
check("CoP", "Call of Prypiat")
