"""Run after building: python -I tests/test_ee_runtime_weight_limits.py."""

import ctypes as C
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile


DIST = Path(__file__).resolve().parents[1] / "dist"
GAMES = Path(r"C:\Games\GOG Galaxy\Games")
ENTRY = "gamedata/scripts/ee_runtime_weight_limits.script"
SOC_VERSION = "0.2.4"
COP_VERSION = "0.2.5"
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
get_texture_info = function() return "ui_iconsTotal_locations", {} end
debug.setmetatable(owner, { __index = { give_game_news = function(_, first, second)
    news = fix.name == "SoC" and first:match("^Runtime Weight Limits: (.*)$") or second
end } })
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
assert(reset())
"""
SETTINGS_CHECKS = """
local settings = ee_weight_limits_settings
assert(settings.load() == nil)
change(50, 60)
assert(configure(275))
expect(275, 295)
assert(settings.load() == 275)
change(50, 60)
assert(restore())
expect(275, 295)
local save = settings.save
settings.save = function() error("simulated save failure") end
local ok, problem = configure(100)
assert(not ok and problem:find("simulated save failure", 1, true))
expect(275, 295)
assert(settings.load() == 275)
settings.save = save
local clear_settings = settings.clear
settings.clear = function() error("simulated clear failure") end
assert(not clear())
expect(275, 295)
settings.clear = clear_settings
assert(clear())
expect(50, 60)
assert(settings.load() == nil and restore())
expect(50, 60)
"""
SOC_BUTTON_STUBS = """
local ffi = require("ffi")
local real = ffi.C
pcall(ffi.cdef, "void* GetCurrentProcess(void);")
pcall(ffi.cdef, "int ReadProcessMemory(void*, const void*, void*, size_t, size_t*);")
local function at(buf, offset) return ffi.cast("uint8_t*", buf) + offset end
local function put(buf, offset, kind, value) ffi.cast(kind .. "*", at(buf, offset))[0] = value end
local image = ffi.new("uint8_t[?]", 0x109b000)
local hud, holder, ui, menu, stack = ffi.new("uint8_t[64]"), ffi.new("uint8_t[256]"), ffi.new("uint8_t[256]"), ffi.new("uint8_t[512]"), ffi.new("uint8_t[32]")
local items, actions = ffi.new("uint8_t[32]"), ffi.new("uint8_t[32]")
put(image, 0x3c, "uint32_t", 0x100)
put(image, 0x100, "uint32_t", 0x4550)
put(image, 0x108, "uint32_t", 0x6a4a3bd2)
put(image, 0x150, "uint32_t", 0x13f4000)
put(image, 0x158, "uint32_t", 0x123f541)
put(image, 0x1039eb8, "void*", hud)
put(hud, 0, "void*", at(image, 0xc43470))
put(hud, 0x20, "void*", holder)
put(holder, 0, "void*", at(image, 0xc4ca38))
put(holder, 0x70, "void*", ui)
put(holder, 0x20, "void*", stack)
put(holder, 0x28, "void*", at(stack, 32))
put(ui, 0, "void*", at(image, 0xc4caf8))
put(ui, 0x68, "void*", menu)
put(stack, 16, "void*", menu)
put(menu, 0, "void*", at(image, 0xc44510))
put(menu, 0xc, "uint8_t", 1)
put(menu, 0x148, "void*", items)
put(menu, 0x150, "void*", actions)

local keys, mouse_at, foreground = {}, { 0, 0 }, true
local user32 = {
    GetAsyncKeyState = function(key) return keys[key] and -32768 or 0 end,
    GetForegroundWindow = function() return nil end,
    GetWindowThreadProcessId = function(_, pid) pid[0] = foreground and 7 or 8 return 1 end,
    GetCursorPos = function(point) point[0], point[1] = mouse_at[1], mouse_at[2] return 1 end,
    ScreenToClient = function() return 1 end,
    GetClientRect = function(_, rect) rect[0], rect[1], rect[2], rect[3] = 0, 0, 2048, 1536 return 1 end,
}
local kernel32 = {
    GetCurrentProcessId = function() return 7 end,
    GetCurrentProcess = function() return real.GetCurrentProcess() end,
    GetModuleHandleW = function() return image end,
    ReadProcessMemory = function(...) return real.ReadProcessMemory(...) end,
}
ffi.load = function(name) return name == "user32" and user32 or assert(name == "kernel32" and kernel32) end
-- The 2048x1536 client maps to the 1024x768 canvas at half scale.
local function point(x, y) mouse_at = { x * 2, y * 2 } end
local function click(x, y)
    point(x, y)
    keys[1] = true
    update(false)
    keys[1] = nil
    update(false)
end

local applied, resets, restores = nil, 0, 0
local modal
local render = {}
level = {
    add_dialog_to_render = function(window) assert(not render[window]) render[window] = true end,
    remove_dialog_to_render = function(window) assert(render[window]) render[window] = nil end,
    main_input_receiver = function() return ffi.cast("uint8_t*", menu)[0xc] == 1 and {} or nil end,
    start_stop_menu = function(window) window.shown = not window.shown modal = window.shown and window or nil end,
}
local function drawn() return next(render) end
main_menu = { in_controller_mode = function() return false end }
ui_events = { BUTTON_CLICKED = 1, WINDOW_KEY_PRESSED = 2 }
DIK_keys = { DIK_ESCAPE = 1 }
function printf() end

local window = {
    GetHolder = function() return { start_stop_menu = function(_, window) level.start_stop_menu(window) end } end,
    IsShown = function(self) return self.shown end,
    ShowDialog = function(self) assert(not modal) self.shown, modal = true, self end,
    HideDialog = function(self) assert(modal == self) self.shown, modal = false, nil end,
    SetWndRect = function() end,
    Register = function() end,
    AddCallback = function(self, name, event, action, arg)
        assert(event == ui_events.BUTTON_CLICKED and not self.callbacks[name])
        self.callbacks[name] = function() action(arg) end
    end
}
CUIScriptWnd = window
function class(name)
    return function(base)
        local cls = setmetatable({}, { __index = base, __call = function(c, ...)
            local self = setmetatable({ shown = false, callbacks = {} }, { __index = c })
            self:__init(...)
            return self
        end })
        _G[name] = cls
    end
end
function super() end
function Frect() return { set = function() return {} end } end
function CScriptXmlInit()
    local function widget()
        return {
            shown = true,
            TextControl = function(self) return self end,
            SetText = function(self, text) self.text = text end,
            GetText = function(self) return self.text end,
            Show = function(self, shown) self.shown = shown end,
            GetWndPos = function() return { x = BUTTON[1], y = BUTTON[2] } end,
            GetWidth = function() return BUTTON[3] end,
            GetHeight = function() return BUTTON[4] end,
            IsShown = window.IsShown
        }
    end
    return { ParseFile = function() end, Init3tButton = widget, InitStatic = widget, InitEditBox = widget }
end
ee_runtime_weight_limits = {
    limits = function() return 50, 60 end,
    configure = function(value) applied = value return true end,
    clear = function() resets = resets + 1 return true end,
    restore = function() restores = restores + 1 end
}
"""

SOC_BUTTON_CHECKS = """
local x, y = BUTTON[1] + BUTTON[3] / 2, BUTTON[2] + BUTTON[4] / 2
update(true)
local overlay = assert(drawn())
assert(restores == 1 and overlay.normal.text == "Weight limits")
point(x, y)
update(false)
assert(overlay.hover.shown)

-- A drag that ends on the button is not a click.
point(10, 10)
keys[1] = true
update(false)
point(x, y)
keys[1] = nil
update(false)
assert(not modal and drawn() == overlay)

click(x, y)
assert(modal and modal.over_inventory and modal.carry:GetText() == "50" and not drawn())
update(false)
assert(not drawn())
modal.carry:SetText("25")
modal.callbacks.apply()
assert(not modal and applied == 25)
update(false)
assert(drawn() == overlay)

click(x, y)
modal.callbacks.reset()
assert(not modal and resets == 1)
update(false)
click(x, y)
modal:OnKeyboard(DIK_keys.DIK_ESCAPE, ui_events.WINDOW_KEY_PRESSED)
assert(not modal and applied == 25 and resets == 1)

-- Hidden for an item menu, a closed inventory, another top window, or an unfocused game.
update(false)
for _, case in ipairs({
    { items, 0xc, "uint8_t", 0, 1 },
    { menu, 0xc, "uint8_t", 1, 0 },
    { stack, 16, "void*", menu, nil },
}) do
    put(case[1], case[2], case[3], case[5])
    update(false)
    assert(not drawn())
    click(x, y)
    assert(not modal)
    put(case[1], case[2], case[3], case[4])
    update(false)
    assert(drawn() == overlay)
end
foreground = false
update(false)
assert(not drawn())
foreground = true
-- An absent item-menu widget counts as closed, as in the stock inventory.
put(menu, 0x148, "void*", nil)
update(false)
assert(drawn() == overlay)
put(menu, 0x148, "void*", items)

-- F11 is ignored over the inventory and opens the standalone dialog otherwise.
keys[0x7a] = true
update(false)
keys[0x7a] = nil
update(false)
assert(not modal)
put(menu, 0xc, "uint8_t", 0)
keys[0x7a] = true
update(false)
keys[0x7a] = nil
assert(modal and not modal.over_inventory and not drawn())
modal.callbacks.cancel()
assert(not modal)
"""
PATCH_TARGETS = {
    "SoC": {"gamedata/scripts/bind_stalker.script"},
    "CoP": {"gamedata/scripts/actor_menu.script", "gamedata/scripts/bind_stalker.script"},
}
# the hook each patched script must contain once
HOOKS = {
    "SoC": {"gamedata/scripts/bind_stalker.script": b"weight_limits_ui.update(self.bCheckStart)"},
    "CoP": {"gamedata/scripts/actor_menu.script": b"weight_limits_ui.menu_mode(mode)",
            "gamedata/scripts/bind_stalker.script": b"ee_runtime_weight_limits.restore()"},
}
CONFIG = {"SoC": "config", "CoP": "configs"}


def patched_scripts(archive, game, label):
    assets = {
        target: f"payload/{target.rsplit('/', 1)[1]}"
        for target in (ENTRY, "gamedata/scripts/weight_limits_ui.script",
                       "gamedata/scripts/ee_weight_limits_settings.script",
                       f"gamedata/{CONFIG[label]}/ui/weight_limits_ui.xml")
    }
    manifest_name = "xray-script-patches.json"
    assert sorted(archive.namelist()) == sorted(["README.txt", manifest_name, *assets.values()])
    manifest = json.loads(archive.read(manifest_name))
    patches = manifest["patches"]
    targets = [f"gamedata/scripts/{patch['file']}" for patch in patches]
    assert manifest["format"] == 1 and sorted(targets) == sorted(PATCH_TARGETS[label])
    originals = json.loads(subprocess.check_output([
        "node", "-e",
        """const db = require('./lib/xrdb').openArchive(process.argv[1])
try { console.log(JSON.stringify(process.argv.slice(2).map(name => db.read(name).toString('hex')))) }
finally { db.close() }""",
        str(game / "resources" / "configs.db"), *targets,
    ], cwd=DIST.parent, encoding="ascii"))
    scripts = {target: archive.read(name) for target, name in assets.items() if name.endswith(".script")}
    for target, patch, encoded in zip(targets, patches, originals, strict=True):
        stock = bytes.fromhex(encoded)
        offset = patch["offset"]
        assert sha256(stock).hexdigest() == patch["sha256"] and 0 < offset < len(stock)
        scripts[target] = stock[:offset] + patch["insert"].encode("ascii") + stock[offset:]
    return scripts


def check_stock_inventory_clear(game, button):
    layouts = json.loads(subprocess.check_output([
        "node", "-e",
        """const db = require('./lib/xrdb').openArchive(process.argv[1])
try { console.log(JSON.stringify(process.argv.slice(2).map(name => db.read(name).toString('latin1')))) }
finally { db.close() }""",
        str(game / "resources" / "configs.db"),
        "gamedata/config/ui/inventory_new.xml", "gamedata/config/ui/inventory_new_16.xml",
    ], cwd=DIST.parent, encoding="ascii"))
    x, y, w, h = button
    backgrounds = {"main", "back", "belt_slots", "bottom_static"}
    for layout in layouts:
        root = ElementTree.fromstring(re.sub(r"<\?xml[^>]*\?>", "", layout))
        widgets = [node for node in root if node.tag not in backgrounds and "x" in node.attrib]
        assert any(node.tag == "exit_button" for node in widgets)
        for node in widgets:
            nx, ny = float(node.get("x")), float(node.get("y"))
            nw, nh = float(node.get("width", 0)), float(node.get("height", 0))
            assert not (nx < x + w and x < nx + nw and ny < y + h and y < ny + nh), node.tag


def check(label, game_name, output):
    game = GAMES / f"STALKER {game_name} - EE"
    with ZipFile(output) as archive:
        scripts = patched_scripts(archive, game, label)
        backend = scripts.pop(ENTRY)
        if label == "SoC":
            xml = archive.read("payload/weight_limits_ui.xml")
            button = [int(v) for v in re.search(
                rb'<inventory_button x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)"', xml).groups()]
            assert button[1] >= 725 and button[1] + button[3] <= 768
            check_stock_inventory_clear(game, button)
        header, source = backend.split(b"\n\n", 1)
    for target, hook in HOOKS[label].items():
        assert scripts[target].count(hook) == 1, target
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
    lua.lua_settop.argtypes = [C.c_void_p, C.c_int]
    lua.lua_close.argtypes = [C.c_void_p]
    state = lua.luaL_newstate()
    assert state
    def load(code, name):
        if lua.luaL_loadbuffer(state, code, len(code), name):
            raise AssertionError(lua.lua_tolstring(state, -1, None).decode())

    def run(code, name):
        load(code, name)
        if lua.lua_pcall(state, 0, 0, 0):
            raise AssertionError(lua.lua_tolstring(state, -1, None).decode())

    try:
        lua.luaL_openlibs(state)
        assert lua.lua_newuserdata(state, 8)
        lua.lua_setfield(state, -10002, b"lua_actor")
        for name, script in scripts.items():
            load(script, name.encode("ascii"))
            lua.lua_settop(state, 0)
        with TemporaryDirectory(prefix="ee-weight-limits-") as tmp:
            path = json.dumps(str(Path(tmp) / "ee_runtime_weight_limits.txt"))
            settings = scripts["gamedata/scripts/ee_weight_limits_settings.script"]
            setup = (f'function getFS() return {{ update_path = function(_, alias, name)\n'
                     f'assert(alias == "$app_data_root$" and name == "ee_runtime_weight_limits.txt")\n'
                     f'return {path} end }} end\n'
                     'ee_weight_limits_settings = setmetatable({}, { __index = _G })\n'
                     'local function init_settings()\n'
                     'setfenv(1, ee_weight_limits_settings)\n').encode("ascii") + settings + b"\nend\ninit_settings()\n"
            code = b"\n".join((header, CASES.encode("ascii"), setup, source, CHECKS.encode("ascii"),
                              SETTINGS_CHECKS.encode("ascii")))
            run(code, b"runtime_weight_limits")
        if label == "SoC":
            run(b"\n".join((f"BUTTON = {{ {', '.join(map(str, button))} }}".encode("ascii"),
                            SOC_BUTTON_STUBS.encode("ascii"), scripts["gamedata/scripts/weight_limits_ui.script"],
                            SOC_BUTTON_CHECKS.encode("ascii"))), b"soc_inventory_button")
            print("SoC: inventory button visibility, click, apply/reset, and F11 passed")
    finally:
        lua.lua_close(state)
    print(f"{label}: engine header, ZIP, build and object guards, set/reset, and rollback passed")


check("SoC", "Shadow of Chornobyl", DIST / f"Runtime-Weight-Limits-SoC-EE-{SOC_VERSION}.zip")
check("CoP", "Call of Prypiat", DIST / f"Runtime-Weight-Limits-CoP-EE-{COP_VERSION}.zip")
