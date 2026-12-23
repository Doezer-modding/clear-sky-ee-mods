"""Runs mods/Camp-Names in the game's own Lua, with stand-ins for the game.
python -I tests/test_camp_names.py ["path to the game folder"]"""
import ctypes as C, pathlib, sys

GAME = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE')
MOD = pathlib.Path(__file__).parent.parent / 'mods/Camp-Names/gamedata/scripts'
lua = C.WinDLL(str(GAME / 'lua51.dll'))
lua.luaL_newstate.restype = C.c_void_p
lua.lua_tolstring.restype = C.c_char_p
L = C.c_void_p(lua.luaL_newstate())
lua.luaL_openlibs(L)

def run(code, name):
    data = code.encode('latin1')
    if lua.luaL_loadbuffer(L, data, C.c_size_t(len(data)), name.encode()) or lua.lua_pcall(L, 0, 0, 0):
        sys.exit(lua.lua_tolstring(L, -1, None).decode('latin1'))

run(r'''
jit.off(true, true)
spots = {}
level = { map_has_object_spot = function(id) return spots[id] and 1 or 0 end,
  map_add_object_spot = function(id, spot, hint) assert(not spots[id], "added twice") spots[id] = hint end }
game = { translate_string = function(k) return "name of " .. k end }
smart_names = { smart_names_table = { escape = { camp = "st_camp" } } }
db = {}
''', 'stand-ins')
run('local env = setmetatable({}, { __index = _G }) camp_names = env setfenv(1, env) ' + (MOD / 'camp_names.script').read_text('latin1'), 'camp_names')
run(r'''
local function smart(id, name) return { id = id, smart_level = "escape", name = function() return name end } end
camp_names.mark(smart(1, "camp")) assert(not spots[1], "not before the player is there")
db.actor = {}
camp_names.mark(smart(1, "camp")) camp_names.mark(smart(1, "camp")) camp_names.mark(smart(2, "unnamed"))
assert(spots[1] == "name of st_camp") assert(not spots[2], "unnamed places get no marker")
''', 'checks')
hooked = (MOD / 'smart_terrain.script').read_text('latin1')
assert hooked.count('camp_names.mark(self) -- Camp Names') == 1
data = hooked.encode('latin1')
assert not lua.luaL_loadbuffer(L, data, C.c_size_t(len(data)), b'smart_terrain'), 'smart_terrain.script does not compile'
print('ok')
