"""Builds and checks Wait Anywhere: the script runs in the game's own Lua with stand-ins for the game and the keyboard,
and the packaged bind_stalker.script differs from the game's by one line.
node build-wait-anywhere.js && python -I tests/test_wait_anywhere.py ["path to the game folder"]"""
import ctypes as C, difflib, json, os, pathlib, subprocess, sys, tempfile, xml.etree.ElementTree as ET, zipfile

ROOT = pathlib.Path(__file__).parent.parent
GAME = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'C:/Games/GOG Galaxy/Games/STALKER Shadow of Chornobyl - EE')
ZIP = zipfile.ZipFile(ROOT / 'dist/Wait-Anywhere-SOC-EE-1.0.1.zip')
NOTES = pathlib.Path(tempfile.gettempdir()) / f'wait_anywhere_test_{os.getpid()}.log'

# The package: one added line in the actor update, readable layout and string tables, a black texture.
vanilla = subprocess.run(['node', '-e', 'const a = require("./lib/xrdb").openArchive(process.argv[1]); process.stdout.write(a.read("gamedata/scripts/bind_stalker.script")); a.close()',
                          str(GAME / 'resources/configs.db')], cwd=ROOT, capture_output=True, check=True).stdout.decode('latin1')
modded = ZIP.read('gamedata/scripts/bind_stalker.script').decode('latin1')
changes = [l for l in difflib.unified_diff(vanilla.splitlines(), modded.splitlines(), lineterm='', n=0) if l[:1] in '+-' and l[:3] not in ('+++', '---')]
assert changes == ['+\twait_anywhere.update() -- Wait Anywhere'], changes
assert modded.splitlines()[modded.splitlines().index('\twait_anywhere.update() -- Wait Anywhere') - 1] == '\txr_sound.update_actor()'
layout = ET.fromstring(ZIP.read('gamedata/config/ui/ui_wait_anywhere.xml'))
assert {e.tag for e in layout.find('form')} == {'texture', 'caption', 'amount', 'btn_minus', 'btn_plus', 'btn_ok', 'btn_cancel'}
texts = json.loads((ROOT / 'wait-anywhere/texts.json').read_text('utf-8'))
for language, (encoding, *_) in texts.items():
    table = ZIP.read(f'gamedata/config/text/{language}/string_table_wait_anywhere.xml')
    root = ET.fromstring(table.decode(encoding).replace('encoding="windows-1251"', '').encode('utf-8') if encoding != 'utf-8' else table)
    assert len(root) == 10, language
dds = ZIP.read('gamedata/textures/ui/ui_wait_anywhere_black.dds')
assert dds[:4] == b'DDS ' and len(dds) == 128 + 64 and dds[128:132] == b'\0\0\0\xff'

lua = C.WinDLL(str(GAME / 'lua51.dll'))
lua.luaL_newstate.restype = C.c_void_p
lua.lua_tolstring.restype = C.c_char_p
L = C.c_void_p(lua.luaL_newstate())
lua.luaL_openlibs(L)

def run(code, name):
    data = code.encode('latin1')
    if lua.luaL_loadbuffer(L, data, C.c_size_t(len(data)), name.encode()) or lua.lua_pcall(L, 0, 0, 0):
        sys.exit(lua.lua_tolstring(L, -1, None).decode('latin1'))

run(f'NOTES = [[{NOTES}]]', 'notes path')
run(r'''
package.loaded.ffi = nil
local real = assert(package.loadlib("lua51.dll", "luaopen_ffi"))()
keys, front = {}, true
local fake = {
  GetAsyncKeyState = function(k) return keys[k] and -32768 or 0 end,
  GetForegroundWindow = function() return nil end,
  GetWindowThreadProcessId = function(_, p) p[0] = front and 7 or 8 return 1 end,
  GetCurrentProcessId = function() return 7 end,
}
-- the real cdef checks the declarations; real cdata crashes this ctypes host now and then, so new gives a table
package.loaded.ffi = { cdef = real.cdef, new = function() return {} end, load = function() return fake end }

CUIScriptWnd = { Init = function() end, OnKeyboard = function() end,
  Register = function(s, w, n) s.widgets = s.widgets or {} s.widgets[n] = w end,
  AddCallback = function(s, n, e, f, o) s.clicks = s.clicks or {} s.clicks[n] = function() f(o) end end,
  GetHolder = function() return { start_stop_menu = function(_, w) level.start_stop_menu(w) end } end }
function class(name)
  return function(parent)
    local c = setmetatable({}, { __index = parent, __call = function(c, ...) local o = setmetatable({}, { __index = c }) c.__init(o, ...) return o end })
    _G[name] = c
  end
end
function super() end
local function static() return { SetText = function(s, t) s.text = t end, SetColor = function(s, c) s.color = c end } end
function CScriptXmlInit() return { ParseFile = function() end, InitStatic = static, Init3tButton = static } end
function GetARGB(a) return a end
function get_texture_info() return "icon", {} end
function getFS() return { update_path = function(_, root, name) assert(root == "$logs$" and name == "wait_anywhere.log") return NOTES end } end
function notes() local f = io.open(NOTES) if not f then return "" end local t = f:read("*a") f:close() return t end
ui_events = { BUTTON_CLICKED = 17, WINDOW_KEY_PRESSED = 10 }
DIK_keys = { DIK_ESCAPE = 1, DIK_RETURN = 28, DIK_NUMPADENTER = 156, DIK_LEFT = 203, DIK_RIGHT = 205, DIK_SUBTRACT = 74, DIK_ADD = 78 }
game_object = { friend = 0, neutral = 1, enemy = 2 }
function system_ini() return { r_float = function(_, s, k) assert(s == "alife" and k == "time_factor") return 10 end } end
now, clock, factor, news, menu, dialogs, input, indicators = 0, 0, 10, {}, nil, 0, true, true
function time_global() return now end
game = { time = function() return clock end, translate_string = function(s) return s == "st_wait_anywhere_hours" and "h" or s end }
level = {
  get_time_factor = function() return factor end, set_time_factor = function(f) factor = f end,
  main_input_receiver = function() return menu end,
  start_stop_menu = function(w) if menu == w then menu = nil else assert(menu == nil, "two menus") menu = w end end,
  add_dialog_to_render = function() dialogs = dialogs + 1 end, remove_dialog_to_render = function() dialogs = dialogs - 1 end,
  disable_input = function() input = false end, enable_input = function() input = true end,
  hide_indicators = function() indicators = false end, show_indicators = function() indicators = true end,
  is_wfx_playing = function() return wfx end,
  object_by_id = function(id) return objects[id] end,
}
local function at(x) return { distance_to = function(_, o) return math.abs(x - o.x) end, x = x } end
function npc(kind, x, relation, alive)
  return { kind = kind, position = function() return at(x) end, alive = function() return alive ~= false end,
    relation = function() return relation or game_object.neutral end }
end
function IsMonster(o) return o.kind == "monster" end
function IsStalker(o) return o.kind == "stalker" or o.kind == "actor" end
function reset()
  actor = { kind = "actor", health = 0.8, radiation = 0, bleeding = 0, dead = false,
    id = function() return 0 end, position = function() return at(0) end, alive = function(s) return not s.dead end,
    is_talking = function() return talking end, get_bleeding = function(s) return s.bleeding end,
    give_game_news = function(_, text) news[#news + 1] = text end }
  local power = actor.power
  setmetatable(actor, { __newindex = function(s, k, v) if k == "power" then s.added = v else rawset(s, k, v) end end })
  db = { actor = actor, storage = { [0] = {} } }
  objects = { [0] = actor }
end
function frame() now = now + 250 clock = clock + 250 * factor wait_anywhere.update() end
reset()
''', 'stand-ins')
script = (ROOT / 'wait-anywhere/wait_anywhere.script').read_text('latin1')
load = 'local env = setmetatable({}, { __index = _G }) wait_anywhere = env setfenv(1, env) ' + script
run(load, 'wait_anywhere')
run(r'''
local function eq(a, b, what) if a ~= b then error(what .. ": " .. tostring(a) .. " instead of " .. tostring(b), 2) end end
local F6 = 0x75
local function press() keys[F6] = true frame() keys[F6] = nil frame() end
local function last() return news[#news] or "" end
local function key(k) menu:OnKeyboard(k, ui_events.WINDOW_KEY_PRESSED) end
local function add(id, o) db.storage[id] = {} objects[id] = o end

frame() eq(factor, 10, "normal clock left alone")
keys[F6] = true frame() eq(menu ~= nil, true, "F6 opens the window") frame() keys[F6] = nil frame() eq(menu ~= nil, true, "holding F6 does not toggle")
eq(menu.amount.text, "1 h", "starts at one hour")
key(DIK_keys.DIK_LEFT) eq(menu.amount.text, "1 h", "at least one hour")
for _ = 1, 20 do key(DIK_keys.DIK_RIGHT) end eq(menu.amount.text, "12 h", "at most twelve hours")
menu.clicks.btn_minus() key(DIK_keys.DIK_SUBTRACT) eq(menu.amount.text, "10 h", "minus")
menu.clicks.btn_plus() key(DIK_keys.DIK_ADD) eq(menu.amount.text, "12 h", "plus")
key(DIK_keys.DIK_ESCAPE) eq(menu, nil, "Esc closes") frame() eq(input, true, "Esc does not wait")
press() for _ = 1, 9 do key(DIK_keys.DIK_LEFT) end menu.clicks.btn_cancel() eq(menu, nil, "Cancel closes") frame() eq(input, true, "Cancel does not wait")

-- Waiting three hours: fade out, fast clock, fade in, stamina back.
press() eq(menu.amount.text, "3 h", "remembers the last choice")
local start = clock key(DIK_keys.DIK_RETURN) eq(menu, nil, "Enter closes")
eq(input, false, "controls off") eq(indicators, false, "HUD off") eq(dialogs, 1, "black screen")
press() eq(menu, nil, "F6 ignored while waiting")
for _ = 1, 3 do frame() end eq(factor, 6000, "fast clock after the fade")
local frames = 0 while factor ~= 10 do frame() frames = frames + 1 assert(frames < 100, "never woke") end
assert(clock - start >= 3 * 3600000 and clock - start < 3 * 3600000 + 6000 * 250 * 2, "three hours passed: " .. (clock - start))
eq(actor.added, 1, "stamina restored") eq(input, false, "controls off while fading in")
for _ = 1, 4 do frame() end
eq(input, true, "controls back") eq(indicators, true, "HUD back") eq(dialogs, 0, "black screen gone")
assert(last():find("#st_wait_anywhere_done# 3 h", 1, true), last())

-- Refusals: each one tells why and opens nothing.
local function refused(id, what) local count = #news press() eq(menu, nil, what) eq(#news, count + 1, what) assert(last():find(id, 1, true), last()) end
add(5, npc("stalker", 30, game_object.enemy)) refused("st_wait_anywhere_enemies", "enemy stalker near")
objects[5] = npc("stalker", 80, game_object.enemy) press() eq(menu ~= nil, true, "enemy far away") key(DIK_keys.DIK_ESCAPE)
objects[5] = npc("stalker", 10, game_object.neutral) press() eq(menu ~= nil, true, "neutral near") key(DIK_keys.DIK_ESCAPE)
objects[5] = npc("monster", 40) refused("st_wait_anywhere_enemies", "mutant near")
objects[5] = npc("monster", 10, nil, false) press() eq(menu ~= nil, true, "dead mutant") key(DIK_keys.DIK_ESCAPE)
objects[5] = nil
actor.bleeding = 0.3 refused("st_wait_anywhere_bleeding", "bleeding") actor.bleeding = 0
actor.radiation = 0.2 refused("st_wait_anywhere_radiation", "irradiated") actor.radiation = 0
wfx = true refused("st_wait_anywhere_not_now", "scripted effect") wfx = false
local count = #news
talking = true press() eq(menu, nil, "talking") talking = false
db.storage[0].disable_input_time = 1 press() eq(menu, nil, "scripted scene") db.storage[0].disable_input_time = nil
local other = {} menu = other press() eq(menu, other, "another window") menu = nil
front = false press() eq(menu, nil, "game in the background") front = true
actor.dead = true press() eq(menu, nil, "dead") actor.dead = false
eq(#news, count, "silent when the key is not for us: " .. last())
for _, line in ipairs({ "script loaded", "started, time factor 10", "F6 opened the window", "waiting 3 h", "done", "F6 refused: st_wait_anywhere_enemies",
  "F6 ignored: talking", "F6 ignored: scripted scene", "F6 ignored: another window is open", "F6 ignored: the game is not the active window" }) do
  assert(notes():find(line, 1, true), "no note: " .. line)
end

-- An enemy turns up between opening and confirming.
press() add(6, npc("monster", 5)) key(DIK_keys.DIK_RETURN) eq(input, true, "checked again on confirm") assert(last():find("enemies", 1, true), last()) objects[6] = nil

-- A hit wakes you up at once, without the stamina.
actor.added = nil press() key(DIK_keys.DIK_RETURN) for _ = 1, 5 do frame() end eq(factor, 6000, "waiting")
actor.health = 0.5 frame() eq(factor, 10, "woken by a hit") eq(actor.added, nil, "no rest when woken")
for _ = 1, 5 do frame() end eq(input, true, "controls back after waking") assert(last():find("woken", 1, true), last())

-- Death during the wait puts everything back and stays quiet.
count = #news actor.health = 0.5 press() key(DIK_keys.DIK_RETURN) for _ = 1, 5 do frame() end actor.dead = true
for _ = 1, 6 do frame() end eq(factor, 10, "clock after death") eq(input, true, "controls after death") eq(dialogs, 0, "screen after death") eq(#news, count, "no news when dead")
actor.dead = false

-- A script error mid-wait puts the game back and turns the mod off.
press() key(DIK_keys.DIK_RETURN) for _ = 1, 5 do frame() end eq(factor, 6000, "waiting before the error")
local time = game.time game.time = function() error("broken clock") end frame() game.time = time
eq(factor, 10, "clock after an error") eq(input, true, "controls after an error") eq(indicators, true, "HUD after an error") eq(dialogs, 0, "screen after an error")
assert(notes():find("error, turned off until the next load: [^\n]*broken clock"), notes())
assert(last():find("Wait Anywhere: [^\n]*broken clock"), last()) press() eq(menu, nil, "off after an error")
factor = 6000
''', 'checks')
run(load, 'wait_anywhere reloaded')
run(r'''
frame() if factor ~= 10 then error("a save made while waiting keeps the fast clock") end
''', 'load check')
NOTES.unlink(missing_ok=True)
print('ok')
