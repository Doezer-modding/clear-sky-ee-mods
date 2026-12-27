"""Test live reads, checked writes and persistence with the game's LuaJIT.
Run: python -I tests/test_runtime_weight_limits.py ["path to the game folder"]
"""
import ctypes as C
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ARGS = [arg for arg in sys.argv[1:] if arg != "--cop-ui"]
GAME = Path(ARGS[0] if ARGS else r"C:\Games\GOG Galaxy\Games\STALKER Clear Sky - EE")
SOURCE = Path(__file__).resolve().parents[1] / "runtime-weight-limits"
lua = C.WinDLL(str(GAME / "lua51.dll"))
lua.luaL_newstate.restype = C.c_void_p
lua.lua_newuserdata.argtypes = [C.c_void_p, C.c_size_t]
lua.lua_newuserdata.restype = C.c_void_p
lua.lua_setfield.argtypes = [C.c_void_p, C.c_int, C.c_char_p]
lua.lua_tolstring.restype = C.c_char_p
L = C.c_void_p(lua.luaL_newstate())
lua.luaL_openlibs(L)

k32 = C.WinDLL("kernel32")
k32.VirtualAlloc.argtypes = [C.c_void_p, C.c_size_t, C.c_uint32, C.c_uint32]
k32.VirtualAlloc.restype = C.c_void_p
k32.VirtualFree.argtypes = [C.c_void_p, C.c_size_t, C.c_uint32]
k32.VirtualProtect.argtypes = [C.c_void_p, C.c_size_t, C.c_uint32, C.POINTER(C.c_uint32)]
pages = []


def run(code):
    data = code.encode("ascii")
    if lua.luaL_loadbuffer(L, data, C.c_size_t(len(data)), b"weight_limits") or lua.lua_pcall(L, 0, 0, 0):
        raise AssertionError(lua.lua_tolstring(L, -1, None).decode("utf-8"))


def page():
    address = k32.VirtualAlloc(None, 0x1000, 0x3000, 0x04)
    assert address is not None
    pages.append(address)
    return address


def store(address, value, kind=C.c_uint64):
    kind.from_address(address).value = value


def load_mod():
    run("local env = setmetatable({}, { __index = _G }) mod = env setfenv(1, env)\n"
        + (SOURCE / "runtime_weight_limits.script").read_text("ascii"))


def check_inventory_ui(source, cop=False):
    run("cop_ui_test = " + ("true" if cop else "false"))
    run(r"""
local ffi = require("ffi")
local down = {}
local f11_tapped = false
local windows = {
  GetAsyncKeyState = function(key)
    local pressed = down[key] and -32768 or 0
    if key == 0x7a and f11_tapped then
      f11_tapped = false
      return pressed + 1
    end
    return pressed
  end,
  GetForegroundWindow = function() return nil end,
  GetWindowThreadProcessId = function(_, pid) pid[0] = background and 666 or 42 return 1 end,
  GetCurrentProcessId = function() return 42 end,
  GetCursorPos = function(point) point[0], point[1] = mouse[1], mouse[2] return 1 end,
  ScreenToClient = function() return 1 end,
  GetClientRect = function(_, rect) rect[0], rect[1], rect[2], rect[3] = 0, 0, screen[1], screen[2] return 1 end,
}
mouse, screen = { 0, 0 }, { 1920, 1080 }
rendered = {}
ffi.load = function(name)
  assert(name == "kernel32" or name == "user32")
  return windows
end
local calls = {}
local time = 0
function time_global() return time end
function frame()
  time = time + 17
  local old = calls
  calls = {}
  for _, call in ipairs(old) do
    if call[1]() then call[2]() else calls[#calls + 1] = call end
  end
end
function key(code, pressed) down[code] = pressed frame() end
function tap_f11() f11_tapped = true end

level = {
  add_call = function(cond, action) calls[#calls + 1] = { cond, action } end,
  add_dialog_to_render = function(wnd) assert(not rendered[wnd]) rendered[wnd] = true end,
  remove_dialog_to_render = function(wnd) assert(rendered[wnd]) rendered[wnd] = nil end,
}
if not cop_ui_test then
  level.main_input_receiver = function() return busy and {} end
end
function button_shown()
  for wnd in pairs(rendered) do return wnd end
end
function vector2() return { set = function(v, x, y) v.x, v.y = x, y return v end } end
function get_hud()
  return { HideActorMenu = function()
    if not delay_inventory_close then finish_inventory_close() end
  end }
end
function finish_inventory_close() inventory_hidden = true weight_limits_ui.menu_mode(0) end
main_menu = { in_controller_mode = function() return controller end }
ui_events = { BUTTON_CLICKED = 1, WINDOW_KEY_PRESSED = 2 }
DIK_keys = { DIK_ESCAPE = 1 }
CUIScriptWnd = {
  SetWndRect = function() end,
  IsShown = function(self) return modal == self end,
  ShowDialog = function(wnd, open)
    assert(open and inventory_hidden and not modal and not busy)
    modal = wnd
  end,
  HideDialog = function(wnd) assert(modal == wnd) modal = nil end,
  OnKeyboard = function() end,
  Register = function() end,
  AddCallback = function(self, name, event, action, arg)
    assert(event == ui_events.BUTTON_CLICKED)
    self.callbacks[name] = function() action(arg) end
  end,
}
function class(name)
  local cls = setmetatable({}, {
    __index = CUIScriptWnd,
    __call = function(c, ...)
      local obj = setmetatable({ callbacks = {} }, { __index = c })
      c.__init(obj, ...)
      return obj
    end,
  })
  _G[name] = cls
  return function() end
end
function super() end
function Frect() return { set = function() end } end
function CScriptXmlInit()
  local function widget()
    local text = {}
    text.SetText = function(self, value) self.value = value end
    text.GetText = function(self) return self.value end
    return { TextControl = function() return text end, Show = function(self, on) self.visible = on end,
      SetWndPos = function(self, pos) self.pos = pos end, SetWndSize = function(self, size) self.size = size end }
  end
  return { ParseFile = function(_, file) assert(file == "weight_limits_ui.xml") end,
    InitStatic = widget, Init3tButton = widget,
    InitEditBox = function(_, name)
      assert(name == "form:carry")
      return { SetText = function(self, text) self.text = text end, GetText = function(self) return self.text end }
    end }
end
local carry = 1000
runtime_weight_limits = {
  current = function() return carry end,
  set = function(value, ...)
    assert(select("#", ...) == 0)
    if not value then return false, "Bad weight" end
    carry = value
    return true
  end,
  reset = function()
    carry = 1000
    return true
  end,
}
ee_runtime_weight_limits = {
  limits = runtime_weight_limits.current,
  configure = runtime_weight_limits.set,
  clear = runtime_weight_limits.reset,
}
""")
    run("weight_limits_ui = _G\n" + source)
    run(r"""
local F11 = 0x7a
controller = true
menu_mode(1)
key(F11, true) key(F11, false) assert(not modal)
controller = false
menu_mode(1)
background = true
key(F11, true) key(F11, false) assert(not modal)
background = false
key(1, true) key(F11, true) key(F11, false) key(1, false) assert(not modal)
delay_inventory_close = true
key(F11, true) frame() assert(not modal)
finish_inventory_close()
delay_inventory_close = false
if not cop_ui_test then busy = true frame() assert(not modal) busy = false end
frame() assert(modal)
assert(modal.carry:GetText() == "1000")
modal.carry:SetText("no")
modal.callbacks.apply()
assert(modal and modal.message:GetText() == "Bad weight")
modal.carry:SetText("250")
modal.callbacks.apply()
assert(not modal)
menu_mode(1) key(F11, true) frame() assert(not modal) -- held before opening
key(F11, false) key(F11, true) frame()
assert(modal.carry:GetText() == "250")
modal.carry:SetText("900")
modal.callbacks.cancel()
assert(not modal)
key(F11, false) menu_mode(1) key(F11, true) frame()
assert(modal.carry:GetText() == "250")
modal.carry:SetText("800")
modal:OnKeyboard(DIK_keys.DIK_ESCAPE, ui_events.WINDOW_KEY_PRESSED)
assert(not modal)
key(F11, false) menu_mode(1) key(F11, true) frame()
assert(modal.carry:GetText() == "250")
modal.callbacks.reset() assert(not modal)
key(F11, false) menu_mode(1) key(F11, true) frame()
assert(modal.carry:GetText() == "1000")
modal.callbacks.cancel() key(F11, false)

-- F11 taps can start and end between two inventory updates.
tap_f11() menu_mode(1) frame() assert(not modal) -- ignore a tap before opening
for i = 1, 2 do
  tap_f11() frame() frame() assert(modal)
  modal.callbacks.cancel()
  menu_mode(1) frame() assert(not modal)
end
menu_mode(0)

-- the button under the weight row
local LEFT = 1
menu_mode(1) frame()
local wnd = button_shown()
assert(wnd and wnd.normal:TextControl():GetText() == "Set limit (F11)")
assert(wnd.hover:TextControl():GetText() == "Set limit (F11)")
assert(wnd.normal.pos.x == 743 and wnd.normal.pos.y == 753 and wnd.normal.size.x == 104)
mouse = { 700 * 1920 / 1024, 760 * 1080 / 768 } -- beside it
key(LEFT, true) key(LEFT, false) frame()
assert(not modal and button_shown() == wnd and not wnd.hover.visible)
mouse = { 780 * 1920 / 1024, 760 * 1080 / 768 }
frame() assert(wnd.hover.visible)
background = true key(LEFT, true) key(LEFT, false) frame() assert(not modal)
background = false
key(LEFT, true) frame()
assert(modal and modal.carry:GetText() == "1000" and not button_shown())
key(LEFT, false) modal.callbacks.cancel()

-- held before the inventory opens: not a click
key(LEFT, true) menu_mode(1) frame() frame()
assert(not modal and button_shown())
menu_mode(0) assert(not button_shown())
key(LEFT, false)

-- 4:3 layout
screen = { 1024, 768 }
mouse = { 795, 760 }
menu_mode(1) frame()
assert(button_shown().normal.pos.x == 790 and button_shown().normal.size.x == 120)
key(LEFT, true) frame()
assert(modal and not button_shown())
key(LEFT, false) modal.callbacks.cancel()

-- A failed inventory close must time out rather than open the dialog later.
delay_inventory_close = true
menu_mode(1) key(F11, true)
for i = 1, 62 do frame() end
assert(not modal and last_log:find("Could not open weight settings", 1, true))
finish_inventory_close() key(F11, false) assert(not modal)
delay_inventory_close = false

-- controller mode: no button
controller = true menu_mode(1) frame() assert(not button_shown())
controller = false menu_mode(0)
""")


def world(carry=1000, walk=1500):
    obj = lua.lua_newuserdata(L, 16)
    assert obj
    lua.lua_setfield(L, -10002, b"userdata")
    wrapper, actor, inventory, condition = (page() for _ in range(4))
    store(obj, wrapper)
    store(wrapper + 0x48, actor)
    store(actor + 0x4d8, inventory)
    store(actor + 0x398, condition)
    store(inventory + 0x9c, carry, C.c_float)
    store(inventory + 0xa0, 141.55275, C.c_float)
    store(condition + 0x168, walk, C.c_float)
    run(f"inventory = {inventory} condition = {condition} attach(userdata)")
    return inventory, condition


try:
    with TemporaryDirectory(prefix="cs-weight-limits-") as tmp:
        prefs = Path(tmp) / "runtime_weight_limits.txt"
        module = page()
        with (GAME / "xrEngine.exe").open("rb") as f:
            C.memmove(module, f.read(0x400), 0x400)
        run(rf"""
local ffi = require("ffi")
ffi.cdef [[
  typedef struct {{ unsigned char bytes[48]; }} previous_mbi;
  size_t VirtualQuery(const void*, previous_mbi*, size_t);
]]
local windows = ffi.load("kernel32")
local api = setmetatable({{
  GetModuleHandleA = function() return ffi.cast("void*", {module}) end,
}}, {{ __index = function(_, k) return windows[k] end }})
real_write = function(...) return windows.WriteProcessMemory(...) end
api.WriteProcessMemory = function(process, at, ...)
  if tonumber(ffi.cast("uint64_t", at)) == fail_write_at then return 0 end
  return real_write(process, at, ...)
end
api.MoveFileExA = function(...)
  if fail_save then return 0 end
  return windows.MoveFileExA(...)
end
package.loaded.ffi = setmetatable({{
  load = function(name) assert(name == "kernel32") return api end,
}}, {{ __index = ffi }})
local function weight(at) return ffi.cast("float*", at)[0] end
db = {{}}
messages = {{}}
local methods = {{
  get_max_weight = function() return weight(inventory + 0x9c) end,
  get_current_weight = function() return claimed_current or weight(inventory + 0xa0) end,
  give_game_news = function(_, _, text) messages[#messages + 1] = text end,
}}
function printf(f, ...) last_log = string.format(f, ...) end
function attach(ud) debug.setmetatable(ud, {{ __index = methods }}) db.actor = ud end
function system_ini() return {{
  r_string = function(_, s, k) assert(s == "actor" and k == "condition_sect") return "actor_condition" end,
  r_float = function(_, s, k) assert(s == "actor_condition" and k == "max_walk_weight") return 1500 end,
}} end
function getFS() return {{ update_path = function(_, alias, name)
  assert(alias == "$app_data_root$" and name == "runtime_weight_limits.txt")
  return [[{prefs}]]
end }} end
function live(carry, walk)
  assert(weight(inventory + 0x9c) == carry and weight(condition + 0x168) == walk, "unexpected native values")
end
function limits(carry, walk)
  local a, b = mod.current()
  assert(a == carry and b == walk, tostring(a) .. " / " .. tostring(b))
  live(carry, walk)
end
function rejects(ok, why, text)
  assert(not ok and why:find(text, 1, true), tostring(why))
end
""")
        world()
        load_mod()
        run("""
assert(mod.restore()) limits(1000, 1500)
assert(mod.set(1000)) limits(1000, 1020)
assert(mod.set(1)) limits(1, 21)
assert(mod.set(10000)) limits(10000, 10020)
assert(mod.set(250)) limits(250, 270)
assert(mod.set(140)) limits(140, 160)
for _, value in ipairs({0, -1, 2.5, 10001, math.huge, 0/0, "5"}) do
  local ok, problem = mod.set(value) rejects(ok, problem, "Enter a whole carry weight")
end
limits(140, 160)
""")
        assert prefs.read_bytes() == b"140\n"

        # Reopen the module as on restart, and restore again with a new actor as on a save load.
        world()
        load_mod()
        run("assert(mod.restore()) limits(140, 160)")
        world()
        run("assert(mod.restore()) limits(140, 160)")

        # Preserve an older carry setting, but ignore its separate walk limit.
        prefs.write_bytes(b"250 900\r\n")
        inventory, condition = world()
        run("assert(mod.restore()) limits(250, 270) assert(mod.set(250))")
        assert prefs.read_bytes() == b"250\n"
        run("assert(mod.reset()) limits(1000, 1500)")
        assert not prefs.exists()

        # No writes if the second field cannot be trusted or written.
        run("""
claimed_current = 99
local ok, why = mod.set(200) rejects(ok, why, "getters") live(1000, 1500)
claimed_current = nil
""")
        store(condition + 0x168, 99, C.c_float)
        run('local ok, why = mod.set(200) rejects(ok, why, "walk limit") live(1000, 99)')
        store(condition + 0x168, 1500, C.c_float)
        old = C.c_uint32()
        assert k32.VirtualProtect(condition, 0x1000, 0x02, C.byref(old))
        run('local ok, why = mod.set(200) rejects(ok, why, "not writable") limits(1000, 1500)')
        assert k32.VirtualProtect(condition, 0x1000, 0x04, C.byref(old))
        run(f'fail_write_at = {condition + 0x168}')
        run('local ok, why = mod.set(200) rejects(ok, why, "new walk limit") limits(1000, 1500) fail_write_at = nil')
        assert not prefs.exists()

        # A failed settings replacement must leave both live fields and the last good values alone.
        run("assert(mod.set(140))")
        run('fail_save = true local ok, why = mod.set(200) '
            'rejects(ok, why, "Could not save weight settings") limits(140, 160) fail_save = nil')
        assert prefs.read_bytes() == b"140\n"
        assert not prefs.with_suffix(".txt.tmp").exists()
        store(module + 0x198, 0, C.c_uint32)
        run('local ok, why = mod.set(200) rejects(ok, why, "Unsupported build") live(140, 160)')
        assert prefs.read_bytes() == b"140\n"

        prefs.write_bytes(b"200 invalid\n")
        world()
        run('local ok, why = mod.restore() rejects(ok, why, "Invalid saved weight settings") live(1000, 1500)')
        run('assert(#messages == 1 and last_log:find("Invalid saved weight settings", 1, true))')
        cop_zip = SOURCE.parent / "dist" / "Runtime-Weight-Limits-CoP-EE-0.2.5.zip"
        if "--cop-ui" in sys.argv[1:]:
            with ZipFile(cop_zip) as archive:
                check_inventory_ui(archive.read("payload/weight_limits_ui.script").decode("ascii"), cop=True)
        check_inventory_ui((SOURCE / "weight_limits_ui.script").read_text("ascii"))
finally:
    lua.lua_close(L)
    for address in pages:
        assert k32.VirtualFree(address, 0, 0x8000)

print("ok")
