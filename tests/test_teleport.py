"""Runs mods/Teleport in the game's own Lua, with stand-ins for the game and the mouse.
python -I tests/test_teleport.py ["path to the game folder"]"""
import ctypes as C, os, pathlib, sys, threading

# a hang (e.g. a loop that never ends) fails instead of waiting forever
watchdog = threading.Timer(60, lambda: (print('timed out: the script never returned', flush=True), os._exit(1)))
watchdog.daemon = True
watchdog.start()

GAME = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE')
MOD = pathlib.Path(__file__).parent.parent / 'mods/Teleport/gamedata/scripts'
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
jit.off(true, true) -- compiled stand-ins crash this ctypes host now and then; the game's are C++
local real = assert(package.loadlib("lua51.dll", "luaopen_ffi"))()
keys, mouse, client, now = {}, {0, 0}, {1920, 1080}, 1000
local fake = {
  GetAsyncKeyState = function(k) return keys[k] and -32768 or 0 end,
  GetCursorPos = function(p) p[0], p[1] = mouse[1], mouse[2] return 1 end,
  ScreenToClient = function() return 1 end,
  GetClientRect = function(_, r) r[2], r[3] = client[1], client[2] return 1 end,
  GetForegroundWindow = function() return 1 end,
  GetWindowThreadProcessId = function(_, p) p[0] = 7 return 1 end,
  GetCurrentProcessId = function() return 7 end,
}
package.loaded.ffi = { cdef = real.cdef, new = real.new, load = function() return fake end }

CUIScriptWnd = { SetWndRect = function() end, Update = function() end }
function class(name)
  local c = {} c.__index = c
  setmetatable(c, { __call = function(_, ...) local o = setmetatable({}, c) c.__init(o, ...) return o end })
  getfenv(2)[name] = c
  return function(base) for k, v in pairs(base) do c[k] = v end end
end
function super() end
local function static()
  local s = {}
  s.SetWndPos = function(_, p) s.pos = p end s.SetWndSize = function(_, p) s.size = p end
  s.InitTexture = function(_, t) s.texture = t end s.SetStretchTexture = function() end s.Show = function(_, v) s.shown = v end
  s.TextControl = function() return { SetText = function(_, t) s.text = t end } end
  return s
end
function vector() return { set = function(_, x, y, z) return { x = x, y = y, z = z } end } end
function vector2() return { set = function(_, x, y) return { x, y } end } end
function Frect() return { set = function() end } end
function CScriptXmlInit() return { ParseFile = function() end, InitStatic = function(_, n) statics = statics or {} statics[n] = static() return statics[n] end } end
function time_global() return now end
function printf(f, ...) error("the script failed: " .. string.format(f, ...)) end
DIK_keys, ui_events = { DIK_ESCAPE = 1 }, { WINDOW_KEY_PRESSED = 2 }
game = { translate_string = function(id) return id end }
dialog, overlays = nil, 0
local holder = { start_stop_menu = function(_, w) dialog = nil end }
walkable = true
level = {
  name = function() return area end,
  main_input_receiver = function() return dialog or other_window end,
  start_stop_menu = function(w) dialog = w w.IsShown = function() return dialog == w end w.GetHolder = function() return holder end end,
  add_dialog_to_render = function() overlays = overlays + 1 end,
  remove_dialog_to_render = function() overlays = overlays - 1 end,
  -- a vertex every metre, none when not walkable; the id remembers the place
  vertex_id = function(p) if not walkable then return 4294967295 end points = points or {} points[#points + 1] = p return #points end,
  vertex_position = function(id) return points[id] end,
}
area, actor = "escape", { position = function() return { x = 0, y = 5, z = 0 } end, alive = function() return true end,
  set_actor_position = function(_, p) moved = p end }
db = { actor = actor }
smart_names = { smart_names_table = { escape = { esc_a = "st_a", esc_b = "st_b", esc_gone = "st_c" } } }
sim_board = { get_sim_board = function() return { smarts_by_names = { esc_a = { position = { x = 0, z = 100 } }, esc_b = { position = { x = 1, z = 100 } } } } end }
actor.id = function() return 0 end
store, saved = {}, {}
xr_logic = { pstor_store = function(_, k, v) store[k] = v end, pstor_retrieve = function(_, k) return store[k] end }
guiders_table = { cross_level_teleport = { escape = { marsh = "to_mar", garbage = "to_gar", military = "to_mil" }, marsh = { escape = "to_esc" } } }
level.patrol_path_exists = function(n) return true end
function patrol(n) return { point = function() return { patrol = n } end } end
function get_console() return { execute = function(_, c) saved[#saved + 1] = c end } end
''', 'stand-ins')
body = (MOD / 'map_teleport.script').read_text('latin1')
run('local env = setmetatable({}, { __index = _G }) map_teleport = env setfenv(1, env) ' + body, 'map_teleport')
run(r'''
jit.off(true, true) -- compiled stand-ins crash this ctypes host now and then; the game's are C++
local function eq(a, b, what) if a ~= b then error(what .. ": " .. tostring(a) .. " instead of " .. tostring(b), 2) end end
local function near(a, b, what) if math.abs(a - b) > 4 then error(what .. ": " .. a .. " instead of " .. b, 2) end end
local function frame() now = now + 16 map_teleport.update() if dialog then dialog:Update() end end
local function press(k) keys[k] = true frame() keys[k] = nil frame() end
local F7, LEFT, RIGHT = 0x76, 1, 2
frame()
press(F7) eq(statics.camp.shown, true, "camp named") assert(dialog, "F7 opens")
eq(dialog.names[1].text, "st_a", "first camp") eq(dialog.names[2].text, "st_b", "second camp") eq(#dialog.names, 2, "only camps that exist")
assert(dialog.names[2].pos[2] - dialog.names[1].pos[2] >= 12, "names do not overlap")
press(F7)
-- many camps on one spot: pushing names down must end even when rounding makes a gap of 12 look like 11.99
local stack, positions = {}, {}
for c = 0, 6 do for i = 1, 40 do
  local name = "esc_s" .. c .. "_" .. i
  stack[name], positions[name] = "st", { position = { x = -335 + (c + 0.5) * 750 / 7, z = 870 - (c + 1) * 0.0137 * 1500 - i * 1e-3 } }
end end
local camps, board = smart_names.smart_names_table.escape, sim_board.get_sim_board
smart_names.smart_names_table.escape = stack
sim_board.get_sim_board = function() return { smarts_by_names = positions } end
press(F7) assert(dialog, "F7 opens with stacked camps")
for i = 2, #dialog.names do
  for j = 1, i - 1 do
    local a, b = dialog.names[i].pos, dialog.names[j].pos
    assert(math.abs(a[1] - b[1]) >= 100 or math.abs(a[2] - b[2]) > 11, "stacked names do not overlap")
  end
end
press(F7) smart_names.smart_names_table.escape, sim_board.get_sim_board = camps, board
press(F7)
assert(dialog, "F7 opens") eq(statics.map.texture, "map\\map_escape", "picture")
press(F7) eq(dialog, nil, "F7 closes")
press(F7) press(RIGHT) eq(dialog, nil, "right click closes")
press(F7) dialog:OnKeyboard(1, 2) eq(dialog, nil, "Esc closes") frame()
-- proportions on screen equal the world's, on wide and 4:3 screens
for _, size in ipairs({ { 1920, 1080 }, { 1024, 768 }, { 3440, 1440 } }) do
  client = size press(F7)
  local s = statics.map.size
  near((s[1] * size[1] / 1024) / (s[2] * size[2] / 768) * 100, 750 / 1500 * 100, "shape " .. size[1])
  press(F7)
end
client = { 1920, 1080 }
press(F7)
local at, s = statics.map.pos, statics.map.size
local function screen(u, v) mouse = { (at[1] + u * s[1]) * 1920 / 1024, (at[2] + v * s[2]) * 1080 / 768 } end
screen(1.5, 0.5) press(LEFT) assert(dialog, "a click outside the map does nothing") eq(moved, nil, "not moved")
screen(0.25, 0.25) press(LEFT) eq(dialog, nil, "closed after the click")
near(moved.x, -335 + 0.25 * 750, "x") near(moved.z, 870 - 0.25 * 1500, "z")
actor.health = nil frame() eq(actor.health, 100, "protected") eq(statics.message.text, "ui_st_teleport_protected 10", "countdown") eq(overlays, 1, "one overlay")
now = now + 11000 frame() actor.health = nil frame() eq(actor.health, nil, "protection over") eq(overlays, 0, "overlay gone")
moved, walkable = nil, false press(F7) screen(0.5, 0.5) press(LEFT) eq(moved, nil, "nowhere to stand") frame()
eq(statics.message.text, "ui_st_teleport_nowhere", "says so") actor.health = nil frame() eq(actor.health, nil, "no protection") walkable = true
now = now + 4000 frame()
other_window = {} press(F7) eq(dialog, nil, "not over another window") other_window = nil
area = "nowhere" press(F7) eq(dialog, nil, "no map") eq(statics.message.text, "ui_st_teleport_nomap", "no map message")

-- other areas: only visited ones, saved before leaving, protected on arrival
store, moved = {}, nil
area = "escape" frame() eq(store.tp_seen_escape, true, "remembered")
press(F7) eq(statics.locked1.text, "marsh", "greyed") eq(statics.zone1.text, "", "not clickable yet") eq(statics.hint.text, "ui_st_teleport_locked", "says how to unlock") press(F7)
store.tp_seen_marsh, store.tp_seen_military, store.tp_seen_hospital = true, true, true
press(F7) eq(statics.zone1.text, "marsh", "open") eq(statics.locked2.text, "garbage", "unvisited greyed") eq(statics.zone7.text, "military", "last row")
mouse = { 900 * 1920 / 1024, 180 * 1080 / 768 } press(LEFT) assert(dialog, "a locked area does nothing")
mouse = { 900 * 1920 / 1024, 380 * 1080 / 768 } press(LEFT) eq(dialog, nil, "closed") eq(saved[#saved], "save before_teleport", "saved") eq(moved, nil, "waits for the save")
now = now + 1100 frame() eq(moved.patrol, "to_mil", "the military exit") eq(store.tp_from, "escape", "noted")
frame() eq(store.tp_from, "escape", "kept until the area changes")
now = now + 20000 area = "military" frame() eq(store.tp_from, "", "cleared") actor.health = nil frame() eq(actor.health, 100, "protected on arrival")
area = "limansk" press(F7) assert(dialog, "opens") eq(statics.hint.text, "ui_st_teleport_noroute", "no exit here") press(F7)
''', 'checks')
print('ok')
