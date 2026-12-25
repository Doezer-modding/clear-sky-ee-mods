"""Run after building: python -I tests/test_ee_runtime_weight_limits.py."""

import ctypes as C
from pathlib import Path
import re
import struct
from zipfile import ZipFile


DIST = Path(__file__).resolve().parents[1] / "dist"
GAMES = Path(r"C:\Games\GOG Galaxy\Games")
ENTRY = "gamedata/scripts/ee_runtime_weight_limits.script"
CASES = """
local ffi = require("ffi")
local kernel = ffi.load("kernel32")
local function address(buf) return tonumber(ffi.cast("uint64_t", ffi.cast("void*", buf))) end
local function store(buf, offset, kind, value)
    ffi.cast(kind .. "*", address(buf) + offset)[0] = value
end
local engine, actor, wrap, inventory, condition = ffi.new("char[1024]"),
    ffi.new("char[4096]"), ffi.new("char[128]"), ffi.new("char[1024]"), ffi.new("char[1024]")
local owner = lua_actor
local fix = BUILD
local function h(offset, value) store(engine, offset, "uint32_t", value) end
h(0, 0x5a4d)
h(0x3c, fix.pe)
h(fix.pe, 0x4550)
h(fix.pe + 4, 0x8664)
h(fix.pe + 8, fix.timestamp)
h(fix.pe + 0x50, fix.image_size)
h(fix.pe + 0x58, fix.checksum)
store(owner, fix.wrapper, "uint64_t", address(wrap))
store(wrap, fix.native, "uint64_t", address(actor))
store(actor, 0, "uint64_t", address(engine) + fix.actor_vtable)
store(actor, fix.inventory, "uint64_t", address(inventory))
store(actor, fix.condition, "uint64_t", address(condition))
store(condition, fix.condition_actor, "uint64_t", address(actor))
local function change(carry, walk)
    store(inventory, fix.carry, "float", carry)
    store(condition, fix.walk, "float", walk)
end
change(50, 60)
local writes, refuse, news = 0, false
ffi.load = function(name)
    assert(name == "kernel32")
    return setmetatable({
        GetModuleHandleA = function() return engine end,
        WriteProcessMemory = function(process, at, src, size, count)
            writes = writes + 1
            if refuse and address(at) == address(condition) + fix.walk then return 0 end
            return kernel.WriteProcessMemory(process, at, src, size, count)
        end,
    }, { __index = function(_, key) return kernel[key] end })
end
debug.setmetatable(owner, { __index = { give_game_news = function(_, _, text) news = text end } })
db = { actor = owner }
local function expect(carry, walk)
    local ok, msg = current()
    assert(ok and msg == ("Base carry: %g kg; base walk: %g kg"):format(carry, walk), msg)
    assert(news == msg)
end
"""
CHECKS = """
expect(50, 60)
assert(not set(0) and not set(12.5) and not set(10001) and writes == 0)
h(fix.pe + 0x58, 0)
assert(not set(250) and writes == 0 and news:find("Unsupported build", 1, true))
h(fix.pe + 0x58, fix.checksum)
store(actor, 0, "uint64_t", 0)
assert(not set(250) and writes == 0 and news:find("supported player actor", 1, true))
store(actor, 0, "uint64_t", address(engine) + fix.actor_vtable)
store(condition, fix.condition_actor, "uint64_t", 0)
assert(not set(250) and writes == 0 and news:find("different owner", 1, true))
store(condition, fix.condition_actor, "uint64_t", address(actor))

refuse = true
assert(not set(250) and news:find("new walk limit", 1, true))
expect(50, 60)
refuse = false
assert(set(250))
expect(250, 270)
change(255.5, 275.5)
assert(set(500))
expect(500, 520)
change(502.25, 522.25)
assert(reset())
expect(57.75, 67.75)
assert(not reset())
"""


def check(label, game_name):
    game = GAMES / f"STALKER {game_name} - EE"
    with ZipFile(DIST / f"Runtime-Weight-Limits-{label}-EE-0.1.0.zip") as archive:
        assert archive.namelist() == [ENTRY]
        header, source = archive.read(ENTRY).split(b"\n\n", 1)
    layout = {name.decode(): int(value, 16) for name, value in re.findall(rb"(\w+) = (0x[\da-f]+)", header)}
    with (game / "xrEngine.exe").open("rb") as engine:
        pe = struct.unpack_from("<I", engine.read(64), 60)[0]
        engine.seek(pe)
        header_bytes = engine.read(0x5c)
    assert pe == layout["pe"]
    for field, offset in (("timestamp", 8), ("image_size", 0x50), ("checksum", 0x58)):
        assert struct.unpack_from("<I", header_bytes, offset)[0] == layout[field]

    lua = C.CDLL(str(game / "lua51.dll"))
    lua.luaL_newstate.restype = C.c_void_p
    lua.luaL_openlibs.argtypes = [C.c_void_p]
    lua.lua_newuserdata.argtypes = [C.c_void_p, C.c_size_t]
    lua.lua_newuserdata.restype = C.c_void_p
    lua.lua_setfield.argtypes = [C.c_void_p, C.c_int, C.c_char_p]
    lua.luaL_loadbuffer.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t, C.c_char_p]
    lua.lua_pcall.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int]
    lua.lua_tolstring.argtypes = [C.c_void_p, C.c_int, C.c_void_p]
    lua.lua_tolstring.restype = C.c_char_p
    lua.lua_close.argtypes = [C.c_void_p]
    state = lua.luaL_newstate()
    assert state
    try:
        lua.luaL_openlibs(state)
        assert lua.lua_newuserdata(state, 8)
        lua.lua_setfield(state, -10002, b"lua_actor")
        code = b"\n".join((header, CASES.encode("ascii"), source, CHECKS.encode("ascii")))
        if lua.luaL_loadbuffer(state, code, len(code), b"runtime_weight_limits") or lua.lua_pcall(state, 0, 0, 0):
            raise AssertionError(lua.lua_tolstring(state, -1, None).decode())
    finally:
        lua.lua_close(state)
    print(f"{label}: engine header, ZIP, build and object guards, set/reset, and rollback passed")


check("SoC", "Shadow of Chornobyl")
check("CoP", "Call of Prypiat")
