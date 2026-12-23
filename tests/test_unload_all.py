"""Runs mods/Unload-All-Weapons in the game's own Lua, with stand-ins for the game and the mouse.
python -I tests/test_unload_all.py ["path to the game folder"]"""
import ctypes as C, pathlib, sys

GAME = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE')
MOD = pathlib.Path(__file__).parent.parent / 'mods/Unload-All-Weapons/gamedata/scripts'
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
package.loaded.ffi = nil
local real = assert(package.loadlib("lua51.dll", "luaopen_ffi"))()
keys, mouse, client, front, dialogs, calls = {}, {0, 0}, {1920, 1080}, true, 0, {}
local fake = {
  GetAsyncKeyState = function(k) return keys[k] and -32768 or 0 end,
  GetCursorPos = function(p) p[0], p[1] = mouse[1], mouse[2] return 1 end,
  ScreenToClient = function() return 1 end,
  GetClientRect = function(_, r) r[2], r[3] = client[1], client[2] return 1 end,
  GetForegroundWindow = function() return nil end,
  GetWindowThreadProcessId = function(_, p) p[0] = front and 7 or 8 return 1 end,
  GetCurrentProcessId = function() return 7 end,
}
package.loaded.ffi = { cdef = real.cdef, new = real.new, load = function(n) real.load(n).GetCursorPos = nil return fake end }
package.loaded.ffi.load = function(n) return fake end

CUIScriptWnd = {}
function class(name)
  local c = {} c.__index = c
  setmetatable(c, { __call = function(_, ...) local o = setmetatable({}, c) c.__init(o, ...) return o end })
  _G[name] = c
  return function() end
end
function super() end
local function static() return { SetWndPos = function(s, p) s.pos = p end, SetWndSize = function(s, p) s.size = p end, Show = function(s, v) s.shown = v end } end
function vector2() return { set = function(_, x, y) return { x, y } end } end
function Frect() return { set = function() end } end
function CScriptXmlInit() return { ParseFile = function() end, InitStatic = function(_, n) statics = statics or {} statics[n] = static() return statics[n] end } end
function printf(f, ...) error("the script failed: " .. string.format(f, ...)) end
clsid = { wpn_knife_s = 1 }
main_menu = { in_controller_mode = function() return pad end }
now = 0
function time_global() now = now + 300 return now end
function system_ini() return { line_exist = function(_, s) return s:find("^wpn_") ~= nil end } end
level = {
  add_call = function(c, a) calls[#calls + 1] = { c, a } end,
  add_dialog_to_render = function() dialogs = dialogs + 1 end,
  remove_dialog_to_render = function() dialogs = dialogs - 1 end,
}
local function item(id, section, ammo, class)
  return { ammo = ammo, id = function() return id end, section = function() return section end, clsid = function() return class or 2 end,
    get_ammo_in_magazine = function(s) return assert(s.ammo, section .. " has no magazine") end, unload_magazine = function(s) s.ammo = 0 unloads = unloads + 1 end }
end
function refill()
  unloads = 0
  bag = { rifle = item(1, "wpn_ak74", 30), pistol = item(2, "wpn_pm", 8), spare = item(3, "wpn_ak74", 12), empty = item(4, "wpn_pm", 0),
    knife = item(5, "wpn_knife", 15, 1), medkit = item(6, "medkit") }
end
db = { actor = {
  item_in_slot = function(_, s) return ({ bag.pistol, bag.rifle })[s] end, active_item = function() return bag.rifle end,
  iterate_inventory = function(_, f, x) for _, i in pairs(bag) do f(x, i) end end,
} }
CUIScriptWnd.SetWndRect = function() end
function frame() local left = {} for _, c in ipairs(calls) do if c[1]() then c[2]() else left[#left + 1] = c end end calls = left end
''', 'stand-ins')
for name in ('unload_all', 'actor_menu'):
    body = (MOD / f'{name}.script').read_text('latin1')
    if name == 'unload_all':  # the stand-in class has no parent, give it the one method it inherits
        body = body.replace('function unload_all_wnd:__init() super()', 'unload_all_wnd.SetWndRect = CUIScriptWnd.SetWndRect\nfunction unload_all_wnd:__init() super()')
    run(f'local env = setmetatable({{}}, {{ __index = _G }}) {name} = env setfenv(1, env) ' + body, name)
run(r'''
printf_real, actor_menu.printf = printf, function() end
local function eq(a, b, what) if a ~= b then error(what .. ": " .. tostring(a) .. " instead of " .. tostring(b), 2) end end
local mode = actor_menu.actor_menu_mode
local U, CLICK = 0x55, 0x01
local function press(k) keys[k] = true frame() frame() keys[k] = nil frame() end
refill()
keys[U] = true mode(1) frame() frame() eq(unloads, 0, "key held before opening") keys[U] = nil frame()
eq(dialogs, 1, "button shown")
press(U) eq(unloads, 1, "key unloads once") eq(bag.spare.ammo, 0, "spare") eq(bag.rifle.ammo, 30, "equipped rifle") eq(bag.pistol.ammo, 8, "equipped pistol") eq(bag.knife.ammo, 15, "knife")
refill() mouse = { 100, 100 } press(CLICK) eq(unloads, 0, "click elsewhere") eq(statics.button_hover.shown, false, "no hover")
mouse = { 850 * 1920 / 1024, 127 * 1080 / 768 } frame() eq(statics.button_hover.shown, true, "hover") press(CLICK) eq(unloads, 1, "click on the button") eq(statics.button_disabled.shown, true, "greyed after unloading")
refill() for _, i in pairs(bag) do if i.ammo then i.ammo = 0 end end frame()
eq(statics.button_disabled.shown, true, "greyed out") eq(statics.button.shown, false, "normal hidden")
press(U) press(CLICK) eq(unloads, 0, "nothing to unload") eq(statics.button_hover.shown, false, "no hover when greyed")
bag.spare.ammo = 5 frame() eq(statics.button.shown, true, "enabled again") eq(statics.button_disabled.shown, false, "grey hidden")
refill() front = false press(U) eq(unloads, 0, "game in the background") front = true
client = { 1024, 768 } mouse = { 990, 127 } press(CLICK) eq(unloads, 1, "4:3 layout") eq(statics.button.pos[1], 800, "4:3 position")
refill() mode(0) mode(1) frame() frame() eq(dialogs, 1, "closed and reopened at once") eq(#calls, 1, "one poll")
mode(0) frame() eq(dialogs, 0, "button removed") eq(#calls, 0, "poll stopped") press(U) eq(unloads, 0, "closed")
mode(2) frame() eq(dialogs, 0, "trade") mode(4) frame() eq(dialogs, 1, "searching a body") mode(10) eq(dialogs, 1, "talk event") mode(0) frame()
pad = true mode(1) frame() eq(dialogs, 0, "gamepad") mode(0) pad = false
db.actor.active_item = function() error("100% broken") end unload_all.printf = function(f, ...) reported = string.format(f, ...) end
mode(1) frame() press(U) assert(reported:find("100%% broken"), reported) mode(0) frame() eq(dialogs, 0, "after an error")
''', 'checks')
print('ok')
