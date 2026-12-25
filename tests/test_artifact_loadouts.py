"""Runs mods/Artifact-Loadouts in the game's own Lua, with stand-ins for the game, the engine and the mouse.
python -I tests/test_artifact_loadouts.py ["path to the game folder"]"""
import ctypes as C
import hashlib
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET

game = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE")
repo = Path(__file__).parent.parent
mod = repo / "mods/Artifact-Loadouts/gamedata"
image = (game / "xrEngine.exe").read_bytes()
assert hashlib.sha256(image).hexdigest() == "8967275006faeba2132148e43752cf33ded3c797950cc819d94e0a278ecd9963", "unsupported engine"

HOOK = b"\tif mode < 10 then artifact_loadouts.menu_mode(mode) end"
LANGUAGES = "cze eng fra ger ita jpn kor pol rus spa ukr zh_cn zh_tw".split()
script = (mod / "scripts/artifact_loadouts.script").read_bytes()
ui_xml = (mod / "configs/ui/ui_artifact_loadouts.xml").read_bytes()
strings_xml = (mod / "configs/text/eng/st_artifact_loadouts.xml").read_bytes()
assert all((mod / f"configs/text/{lang}/st_artifact_loadouts.xml").read_bytes() == strings_xml for lang in LANGUAGES)
patched = (mod / "scripts/actor_menu.script").read_bytes()
unload = (repo / "mods/Unload-All-Weapons/gamedata/scripts/unload_all.script").read_bytes()
unload_ffi = re.search(rb"get\.cdef\s*\[\[(.*?)\]\]", unload, flags=re.S).group(1)
# The shipped actor_menu.script is the game's own plus one hook line right after the function header
assert patched.count(HOOK) == 1, "inventory menu hook must appear exactly once"
assert re.search(rb"^function actor_menu_mode\(mode\)\r?\n" + re.escape(HOOK) + rb"\r?\n", patched, flags=re.M)
menu = re.sub(rb"^" + re.escape(HOOK) + rb"\r?\n", b"", patched, count=1, flags=re.M)
assert b"unload_all" not in menu and b"artifact_" not in menu, "expected vanilla actor_menu.script"

strings = {s.get("id"): s.findtext("text") for s in ET.fromstring(strings_xml).iter("string")}
assert strings_xml.isascii() and all(k.startswith("st_artifact_loadouts_") and v for k, v in strings.items())
ui_root = ET.fromstring(ui_xml)
ui_paths = set()


def collect(node, prefix):
    for child in node:
        path = prefix + child.tag
        ui_paths.add(path)
        collect(child, path + ":")


collect(ui_root, "")
for node in ui_root.iter("text"):
    assert not (node.text or "").strip() or node.text.strip() in strings, node.text
# Panel content keeps 50 px from the frame's left/right edges and stays above its bottom border;
# icons (50 + 4 * 48 + 44) end before the Save buttons; rows leave 15 px between names and the next label.
form = ui_root.find("form")
form_w, form_h = int(form.get("width")), int(form.get("height"))
for node in form:
    if node.tag not in ("icon", "badge", "texture"):
        x, y, w, h = (int(node.get(k)) for k in ("x", "y", "width", "height"))
        assert 50 <= x and x + w <= form_w - 50 and 16 <= y and y + h <= form_h - 30, node.tag
assert int(form.get("x")) + form_w <= 752 and int(form.get("y")) + form_h <= 768 and 50 + 4 * 48 + 44 < 294
for i in (1, 2):
    names, label = form.find(f"names_{i}"), form.find(f"slot_{i + 1}")
    assert int(names.get("y")) + int(names.get("height")) + 15 <= int(label.get("y"))
# Vertical button inside the inventory window, left of belt_list_over (wide 298 + 85, 4:3 358), along the belt.
rects = re.search(rb"local WIDE, NORMAL = \{(\d+), (\d+), (\d+), (\d+)\}, \{(\d+), (\d+), (\d+), (\d+)\}", script)
values = list(map(int, rects.groups()))
for (x, y, w, h), frame_right, belt_x in ((values[:4], 343, 383), (values[4:], 310, 358)):
    assert frame_right < x and x + w <= belt_x - 5 and y == 94 and y + h == 412, (x, y, w, h)
assert strings["st_artifact_loadouts_button"].count("\\n") == 7
assert all(ui_root.find(t).get("complex_mode") == "1" for t in ("button", "button_hover"))
for stat in re.findall(rb'\{"\w+", "(\w+)", -?\d+', script):
    assert "st_artifact_loadouts_stat_" + stat.decode() in strings, stat

lua = C.WinDLL(str(game / "lua51.dll"))
lua.luaL_newstate.restype = C.c_void_p
lua.luaL_openlibs.argtypes = [C.c_void_p]
lua.luaL_loadbuffer.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t, C.c_char_p]
lua.lua_pcall.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int]
lua.lua_tolstring.argtypes = [C.c_void_p, C.c_int, C.c_void_p]
lua.lua_tolstring.restype = C.c_char_p
lua.lua_close.argtypes = [C.c_void_p]

pe = struct.unpack_from("<I", image, 0x3C)[0]
optional_size = struct.unpack_from("<H", image, pe + 20)[0]
number_sections = struct.unpack_from("<H", image, pe + 6)[0]


def image_bytes(rva, count):
    for i in range(number_sections):
        _, va, size, start = struct.unpack_from("<IIII", image, pe + 24 + optional_size + 40 * i + 8)
        if va <= rva and rva + count <= va + size:
            return image[start + rva - va:start + rva - va + count]
    raise ValueError(hex(rva))


def quoted(data):
    if isinstance(data, str):
        data = data.encode()
    return '"' + "".join(f"\\{b:03}" for b in data) + '"'


NATIVES = {0x3F4FE0: "RECEIVER", 0x4FDD50: "TO_BELT", 0x4FE810: "TO_BAG", 0x4F96C0: "REFRESH", 0x477060: "WIDTH"}

stand_ins = r'''
local real = assert(package.loadlib("lua51.dll", "luaopen_ffi"))()
local PTR = "uint8_t *"
local keep = {}
local function bytes(size) local b = real.new("uint8_t[?]", size) keep[#keep+1] = b return b end
local function ptr(data) return real.cast(PTR, data) end
local function addr(p) return tonumber(real.cast("intptr_t", p)) end
local function put(data, offset, ctype, value)
  local buf = real.new(ctype .. "[1]", value)
  real.copy(ptr(data)+offset, buf, real.sizeof(buf))
end
local function link(data, at, value) put(data, at, PTR, value and ptr(value) or nil) end

local base = bytes(0x14c8000)
real.copy(base, HEADER)
for rva, code in pairs(CODE) do real.copy(ptr(base)+rva, code) end
if WRONG then base[0x4fe810] = 0 end
local menu, hud, owner, inv, props = bytes(0x250), bytes(8), bytes(0x40), bytes(8), bytes(0x10)
local lists = {belt = bytes(0xd0), bag = bytes(0xd0)}
link(base, 0x1104878, hud)
link(menu, 0, ptr(base)+0xce9708)
put(menu, 0xc, "uint8_t", 1)
put(menu, 0xc0, "uint32_t", 1)
link(menu, 0x150, props)
link(menu, 0x178, lists.belt)
link(menu, 0x1a0, lists.bag)
link(menu, 0x240, owner)
link(owner, 0x38, inv)

-- UI model: groups of item ids, first id = root cell, others = stacked child cells.
local section_of = {[11]="af_medusa", [12]="af_medusa", [23]="af_medusa", [24]="af_medusa", [13]="af_soul",
  [21]="af_fire", [22]="af_gravi", [40]="wpn_pm", [41]="af_medusa"}
local parent_of = {[41]=99}
ui = {belt = {{11}, {13}}, bag = {{21}, {22}, {12, 23, 24}, {40}, {41}}}
width, refuse, glitch = 3, false, false
calls = {belt = 0, bag = 0, refresh = 0, casts = 0}
local cell_info = {}
local function make_cell(id, list)
  local cell, item, object = bytes(0x240), bytes(0x138), bytes(0x148)
  link(cell, 0, ptr(base)+0xd88460)
  link(cell, 0x1e8, list)
  link(cell, 0x238, item)
  link(item, 0x130, object)
  put(object, 0x140, "uint16_t", id)
  return cell
end
local function sync()
  cell_info = {}
  for name, groups in pairs(ui) do
    local list, container, roots = lists[name], bytes(0x40), bytes(8 * (#groups + 1))
    link(list, 0xc8, container)
    for g, group in ipairs(groups) do
      local root = make_cell(group[1], list)
      put(roots, (g-1)*8, PTR, ptr(root))
      cell_info[addr(root)] = {name, g, 1}
      if #group > 1 then
        local kids = bytes(8 * #group)
        for k = 2, #group do
          local child = make_cell(group[k], list)
          put(kids, (k-2)*8, PTR, ptr(child))
          cell_info[addr(child)] = {name, g, k}
        end
        link(root, 0x1d0, kids)
        put(root, 0x1d8, PTR, ptr(kids) + 8*(#group-1))
      end
    end
    link(container, 0x30, roots)
    put(container, 0x38, PTR, ptr(roots) + 8*#groups)
  end
end
sync()
function belt_ids()
  local ids = {}
  for _, group in ipairs(ui.belt) do for _, id in ipairs(group) do ids[#ids+1] = id end end
  table.sort(ids)
  return table.concat(ids, ",")
end
local function take(cell, from)
  local info = assert(cell_info[addr(cell)], "stale or unknown cell pointer")
  assert(info[1] == from, "cell is in the wrong list")
  local group = ui[from][info[2]]
  -- Native RemoveItem moves the item of the passed cell, even for a stack root.
  local id = table.remove(group, info[3])
  if #group == 0 then table.remove(ui[from], info[2]) end
  return id
end
local function native_move(from, to)
  return function(m, cell, use_cursor)
    assert(m == ptr(menu) and use_cursor == 0)
    calls[to] = calls[to] + 1
    if to == "belt" then
      local count = 0
      for _, group in ipairs(ui.belt) do count = count + #group end
      assert(count < width, "ToBelt called with a full belt")
    end
    if refuse then return 0 end
    local id = take(cell, from)
    if to == "bag" then
      local done
      for _, group in ipairs(ui.bag) do
        if not done and section_of[group[1]] == section_of[id] then group[#group+1] = id done = true end
      end
      if not done then ui.bag[#ui.bag+1] = {id} end
      if glitch then table.remove(ui.belt, 1) end
    else
      ui.belt[#ui.belt+1] = {id}
    end
    sync()
    return 1
  end
end

local held, mouse, focused, single = false, false, true, true
pointer, client = {0, 0}, {1366, 768}
callbacks, messages, pstor = {}, {}, {}
local api = {
  GetCurrentProcess = function() return ptr(hud) end,
  GetModuleHandleW = function() return ptr(base) end,
  GetCurrentProcessId = function() return 7 end,
  GetForegroundWindow = function() return ptr(hud) end,
  GetWindowThreadProcessId = function(_, out) out[0] = focused and 7 or 17 return 1 end,
  GetAsyncKeyState = function(key) return (key == 0x79 and held or key == 1 and mouse) and -32768 or 0 end,
  GetCursorPos = function(point) point[0], point[1] = pointer[1], pointer[2] return 1 end,
  ScreenToClient = function(window, point) assert(window == ptr(hud)) return 1 end,
  GetClientRect = function(_, rect) rect[0], rect[1], rect[2], rect[3] = 0, 0, client[1], client[2] return 1 end,
  ReadProcessMemory = function(_, source, out, count) real.copy(out, source, count) return 1 end,
}
local natives = {
  [0x3f4fe0] = function() return ptr(menu) end,
  [0x4fdd50] = native_move("bag", "belt"),
  [0x4fe810] = native_move("belt", "bag"),
  [0x4f96c0] = function(m) assert(m == ptr(menu)) calls.refresh = calls.refresh + 1 end,
  [0x477060] = function(i) assert(i == ptr(inv)) return width end,
}
local types = {[0x3f4fe0]="void *(*)(void)", [0x4fdd50]="uint8_t (*)(void *, void *, uint8_t)",
  [0x4fe810]="uint8_t (*)(void *, void *, uint8_t)", [0x4f96c0]="void (*)(void *)", [0x477060]="uint32_t (*)(void *)"}
package.loaded.ffi = setmetatable({
  load = function() return api end,
  cast = function(typ, address)
    for rva, native in pairs(natives) do
      if typ == types[rva] and address == ptr(base)+rva then calls.casts = calls.casts + 1 return native end
    end
    assert(not typ:find("(*)", 1, true), "unexpected native cast " .. typ)
    return real.cast(typ, address)
  end,
}, {__index = real})

local function game_object(id)
  local object = {id = function() return id end, section = function() return section_of[id] end}
  function object:parent() return game_object(parent_of[id] or 7) end
  return object
end
function isArtefact(object) return (object:section() or ""):find("^af_") ~= nil end
function printf(f, ...) messages[#messages+1] = string.format(f, ...) end
function IsGameTypeSingle() return single end
main_menu = {in_controller_mode = function() return false end}
db = {actor = game_object(7)}
function db.actor:iterate_belt(f, x)
  for _, group in ipairs(ui.belt) do for _, id in ipairs(group) do f(x, game_object(id)) end end
end
rendered = {}
level = {
  add_call = function(f) callbacks[#callbacks+1] = f end,
  add_dialog_to_render = function(wnd) assert(not rendered[wnd]) rendered[wnd] = true end,
  remove_dialog_to_render = function(wnd) assert(rendered[wnd]) rendered[wnd] = nil end,
  object_by_id = function(id) return section_of[id] and game_object(id) or nil end,
}
xr_logic = {
  pstor_store = function(obj, key, value) assert(obj == db.actor and type(value) == "string") pstor[key] = value end,
  pstor_retrieve = function(obj, key, default) assert(obj == db.actor) return pstor[key] or default end,
}
local INI = {
  af_medusa = {inv_name_short="st_af_medusa_name", radiation_restore_speed=-0.002, hit_absorbation_sect="af_medusa_absorbation",
    inv_grid_x=14, inv_grid_y=4},
  af_medusa_absorbation = {burn_immunity=0, strike_immunity=0},
  af_soul = {inv_name="st_af_soul_name", health_restore_speed=0.002, radiation_restore_speed=0.002, inv_grid_x=2, inv_grid_y=7},
  af_fire = {inv_name_short="st_af_fire_name", radiation_restore_speed=0.003, bleeding_restore_speed=0.06,
    inv_grid_x=3, inv_grid_y=5, inv_grid_width=2, inv_grid_height=1},
  af_gravi = {inv_name_short="st_af_gravi_name", additional_inventory_weight=20, inv_grid_x=0, inv_grid_y=0},
  af_cristall = {inv_name_short="st_af_cristall_name", hit_absorbation_sect="af_cristall_absorbation"},
  af_cristall_absorbation = {burn_immunity=0.002},
}
local NAMES = {st_af_medusa_name="Medusa", st_af_soul_name="Soul", st_af_fire_name="Fireball",
  st_af_gravi_name="Gravi", st_af_cristall_name="Crystal"}
function system_ini()
  return {
    section_exist = function(_, s) return INI[s] ~= nil end,
    line_exist = function(_, s, k) return INI[s] ~= nil and INI[s][k] ~= nil end,
    r_float = function(_, s, k) return assert(tonumber(INI[s][k])) end,
    r_string = function(_, s, k) return tostring(INI[s][k]) end,
  }
end
game = {translate_string = function(id)
  if id:find("^st_artifact_loadouts_") then return assert(STRINGS[id], "missing string " .. id) end
  return NAMES[id] or id
end}

-- luabind-like UI stand-ins
ui_events = {BUTTON_CLICKED = 16, WINDOW_KEY_PRESSED = 10}
DIK_keys = {DIK_ESCAPE = 1, DIK_F10 = 68}
local function point_type() return {set = function(self, ...) self.v = {...} return self end} end
Frect, vector2 = point_type, point_type
function class(name)
  local env = getfenv(2)
  return function(parent)
    local cls = {}
    cls.__index = cls
    setmetatable(cls, {__index = parent, __call = function(c, ...)
      local object = setmetatable({}, c)
      super = function() parent.__init(object) end
      c.__init(object, ...)
      super = nil
      return object
    end})
    env[name] = cls
  end
end
dialog = nil
CUIScriptWnd = {}
function CUIScriptWnd.__init(self) self.callbacks, self.shown = {}, false end
function CUIScriptWnd:SetWndRect(rect) assert(rect) end
function CUIScriptWnd:Register(control, name) assert(control and name) end
function CUIScriptWnd:AddCallback(name, event, fn, object)
  assert(event == ui_events.BUTTON_CLICKED and object == self)
  self.callbacks[name] = function() fn(object) end
end
dialog_count = 0
function CUIScriptWnd:ShowDialog(flag)
  assert(flag == true and not self.shown) self.shown = true dialog = self dialog_count = dialog_count + 1
end
function CUIScriptWnd:HideDialog() assert(self.shown) self.shown = false end
function CUIScriptWnd:IsShown() return self.shown end
function CUIScriptWnd:OnKeyboard() return false end
controls, all_controls = {}, {}
function CScriptXmlInit()
  local xml = {}
  function xml:ParseFile(name) assert(name == "ui_artifact_loadouts.xml") end
  local function init(_, path, parent)
    assert(UI_PATHS[path] and parent, "missing ui element " .. path)
    local control = {text = "", shown = true}
    function control:SetText(value) assert(type(value) == "string") self.text = value end
    function control:Show(flag) assert(type(flag) == "boolean") self.shown = flag end
    function control:SetWndPos(v) self.pos = v.v end
    function control:SetWndSize(v) self.size = v.v end
    function control:InitTexture(name) self.texture = name end
    function control:SetOriginalRect(r) self.rect = table.concat(r.v, ",") end
    function control:SetStretchTexture(flag) assert(flag == true) self.stretch = flag end
    controls[path] = control
    all_controls[path] = all_controls[path] or {}
    table.insert(all_controls[path], control)
    return control
  end
  xml.InitStatic, xml.Init3tButton = init, init
  return xml
end

local function frame()
  local kept = {}
  for _, callback in ipairs(callbacks) do if not callback() then kept[#kept+1] = callback end end
  callbacks = kept
end
local function press() held = true frame() frame() held = false frame() end
local function last(text) return messages[#messages]:find(text, 1, true) end
local function status() return controls["form:status"].text end
local function click(name) dialog.callbacks[name]() end
local function open() press() assert(dialog and dialog.shown, "panel did not open") end
local function button() return next(rendered) end
-- moves the cursor to a point of the 1024x768 canvas and clicks
local function click_at(x, y, before)
  pointer = {math.floor(x * client[1] / 1024 + 0.5), math.floor(y * client[2] / 768 + 0.5)}
  frame()
  if before then before() end
  mouse = true frame()
  mouse = false frame()
end
local function icon(slot, k) return all_controls["form:icon"][(dialog_count - 1) * 15 + (slot - 1) * 5 + k] end
local function badge(slot, k) return all_controls["form:badge"][(dialog_count - 1) * 15 + (slot - 1) * 5 + k] end

function checks()
  if WRONG then
    actor_menu.actor_menu_mode(1)
    frame() press()
    assert(calls.casts == 0 and calls.belt + calls.bag == 0 and #callbacks == 0 and dialog == nil)
    assert(table.concat(messages):find("unsupported engine", 1, true) and next(rendered) == nil)
    real.cdef(UNLOAD_FFI) -- Unload All declaring after us
    return
  end
  local p = artifact_loadouts.plan({{"af_medusa", 2}, {"af_soul", 1}, {"af_fire", 1}, {"af_gravi", 1}},
    {"af_soul", "af_gravi"}, {af_medusa = 1, af_fire = 1}, 3)
  assert(table.concat(p.target, ",") == "af_medusa,af_soul,af_fire" and table.concat(p.remove, ",") == "af_gravi"
    and table.concat(p.add, ",") == "af_medusa,af_fire" and p.missing[1] == "af_medusa" and p.no_room[1] == "af_gravi")
  -- icon rects: inv_grid_* cells of 50 px as left, top, right, bottom; no grid values means no icon
  assert(table.concat({artifact_loadouts.icon_rect("af_medusa")}, ",") == "700,200,750,250")
  assert(table.concat({artifact_loadouts.icon_rect("af_fire")}, ",") == "150,250,250,300")
  assert(artifact_loadouts.icon_rect("af_cristall") == nil and artifact_loadouts.icon_rect("af_unknown") == nil)

  -- guards: not single player, held key at open, focus, mouse, wrong menu, context menu
  single = false actor_menu.actor_menu_mode(1) frame() press()
  assert(#callbacks == 0 and dialog == nil)
  actor_menu.actor_menu_mode(0) single = true
  held = true actor_menu.actor_menu_mode(1) frame() frame()
  held = false frame()
  assert(dialog == nil)
  focused = false press() focused = true
  mouse = true press() mouse = false
  assert(dialog == nil)
  put(menu, 0xc0, "uint32_t", 2) press() put(menu, 0xc0, "uint32_t", 1)
  assert(dialog == nil and last("open the inventory screen first"))
  put(props, 0xc, "uint8_t", 1) press() put(props, 0xc, "uint8_t", 0)
  assert(dialog == nil and last("close the item context menu first"))

  -- inventory button (drawn only, mouse read from Windows): wide x 350..378, 4:3 x 320..350, y 94..412
  local b = button()
  assert(b and dialog == nil and b.normal and not b.hover.shown, "button not drawn")
  assert(table.concat(b.normal.pos, ",") == "350,94" and table.concat(b.normal.size, ",") == "28,318")
  click_at(364, 420)
  assert(dialog == nil, "click below the button")
  pointer = {0, 0} frame() mouse = true frame()
  pointer = {486, 200} frame()
  assert(b.hover.shown) mouse = false frame()
  assert(dialog == nil, "a drag released over the button must not open the panel")
  put(props, 0xc, "uint8_t", 1) mouse = true frame() put(props, 0xc, "uint8_t", 0) mouse = false frame()
  assert(dialog == nil, "a click that closes the context menu must not open the panel")
  client = {1024, 768}
  click_at(364, 200)
  assert(dialog == nil and table.concat(b.normal.pos, ",") == "320,94" and table.concat(b.hover.size, ",") == "30,318")
  click_at(335, 300)
  assert(dialog and dialog.shown and not rendered[b], "4:3 click did not open the panel and hide the button")
  click("close") frame()
  assert(rendered[b] and not dialog.shown, "button back after closing the panel")
  client = {1366, 768}
  click_at(364, 300)
  assert(dialog.shown and not rendered[b], "wide click did not open the panel")
  press()
  assert(not dialog.shown and rendered[b] and #callbacks == 1)

  -- open, save, F10 closes, reopen shows the saved slot
  open()
  assert(controls["form:slot_1"].text == "Slot 1" and controls["form:names_1"].text == "empty" and status():find("Save stores", 1, true))
  assert(#all_controls["form:icon"] == 15 * dialog_count and not icon(1, 1).shown and not badge(1, 1).shown)
  click("save_1")
  assert(pstor.artifact_loadouts_1 == "af_medusa=1,af_soul=1" and controls["form:names_1"].text == "Medusa, Soul")
  assert(icon(1, 1).shown and icon(1, 1).texture == "ui\\ui_icon_equipment" and icon(1, 1).rect == "700,200,750,250")
  assert(icon(1, 2).shown and icon(1, 2).rect == "100,350,150,400" and not icon(1, 3).shown and not badge(1, 1).shown)
  assert(table.concat(icon(1, 2).pos, ",") == "98,86" and table.concat(icon(1, 2).size, ",") == "44,44")
  assert(status() == "Slot 1 saved: Medusa, Soul" and last("slot 1 saved: af_medusa=1,af_soul=1"))
  press()
  assert(not dialog.shown)
  open()
  assert(controls["form:names_1"].text == "Medusa, Soul" and icon(1, 1).rect == "700,200,750,250")

  -- stacked bag cells are all counted (3 medusas in one stack + 1 on the belt)
  pstor.artifact_loadouts_3 = "af_medusa=4"
  width = 5 click("apply_3") width = 3
  assert(status():find("Slot 3 preview", 1, true) and not status():find("Missing", 1, true))
  click("close")
  assert(not dialog.shown)

  -- preview then swap: soul out, fireball and a stacked medusa in; crystal missing, gravi no room
  pstor.artifact_loadouts_2 = "af_fire=1,af_medusa=2,af_cristall=1,af_gravi=1"
  open()
  -- stack badge, a 2x1 icon scaled into 44 px, and a section without icon left to the name line
  assert(badge(3, 1).shown and badge(3, 1).text == "x4" and badge(2, 2).text == "x2" and not badge(2, 1).shown)
  assert(icon(2, 1).rect == "150,250,250,300" and table.concat(icon(2, 1).size, ",") == "44,22" and not icon(2, 3).shown)
  assert(icon(2, 4).shown and icon(2, 4).rect == "0,0,50,50" and controls["form:names_2"].text == "Fireball, Medusa x2, Crystal, Gravi")
  click("apply_2")
  assert(calls.belt + calls.bag == 0 and status():find("Slot 2 preview. Click Apply again", 1, true))
  assert(status():find("Health regen: +2.00 -> +0.00", 1, true) and status():find("Bleeding heal: +0.00 -> +60.00", 1, true))
  assert(status():find("Missing: Crystal", 1, true) and status():find("No room on belt: Gravi", 1, true))
  assert(not status():find("Carry weight", 1, true) and not status():find("Burn", 1, true))
  -- one line per entry, separated by the two characters \n that CUILines breaks on
  local lines = {}
  for line in (status() .. "\\n"):gmatch("(.-)\\n") do lines[#lines+1] = line end
  assert(not status():find("\n", 1, true) and #lines == 6 and lines[1] == "Slot 2 preview. Click Apply again to equip.")
  assert(lines[5] == "Missing: Crystal" and lines[6] == "No room on belt: Gravi", status())
  click("save_1") click("apply_2")
  assert(calls.belt + calls.bag == 0, "save must cancel a pending apply")
  click("apply_2")
  assert(calls.bag == 1 and calls.belt == 2 and calls.refresh == 3, "swap out then in")
  assert(belt_ids() == "11,12,21" and status():find("Slot 2 applied.", 1, true) and status():find("Missing: Crystal", 1, true))
  assert(last("slot 2 applied: 1 removed, 2 added"))

  -- full belt: three medusas fit, the fourth is reported; another stacked medusa is moved after a re-scan
  click("apply_3") click("apply_3")
  assert(belt_ids() == "11,12,23" and status():find("No room on belt: Medusa", 1, true))
  -- applying the same slot again changes nothing
  click("apply_3") click("apply_3")
  assert(belt_ids() == "11,12,23" and calls.bag == 2 and calls.belt == 3)

  -- no outfit, then a refused native move stops without disabling
  width = 0 click("apply_2")
  assert(status() == "Wear an outfit with artifact slots first.") width = 3
  refuse = true click("apply_2") click("apply_2") refuse = false
  assert(status():find("The game refused to move Medusa. Stopped.", 1, true) and belt_ids() == "11,12,23")
  click("apply_1") click("apply_1")
  assert(belt_ids() == "13,23" and status():find("Slot 1 applied.", 1, true))

  -- Esc closes; closing the inventory closes the panel and ends the loop
  dialog:OnKeyboard(1, ui_events.WINDOW_KEY_PRESSED)
  assert(not dialog.shown)
  frame()
  assert(button())
  actor_menu.actor_menu_mode(0)
  assert(next(rendered) == nil, "closing the inventory removes the button")
  frame()
  assert(#callbacks == 0)
  actor_menu.actor_menu_mode(1) frame() open()
  actor_menu.actor_menu_mode(0) frame()
  assert(not dialog.shown and #callbacks == 0 and next(rendered) == nil)

  -- unexpected belt change aborts and disables further native moves
  actor_menu.actor_menu_mode(1) frame() open()
  glitch = true click("apply_2") click("apply_2") glitch = false
  assert(status():find("Stopped, artifact moves disabled", 1, true) and last("disabled: "))
  assert(last("unexpectedly removed"))
  local moves = calls.belt + calls.bag
  click("apply_2") click("apply_2")
  assert(calls.belt + calls.bag == moves and status():find("disabled", 1, true))
  press()
  assert(not dialog.shown and #callbacks == 0 and next(rendered) == nil)
end
real.cdef(UNLOAD_FFI) -- Unload All declaring before us
'''


def verify(wrong):
    state = lua.luaL_newstate()
    assert state
    lua.luaL_openlibs(state)

    def run(name, code):
        if lua.luaL_loadbuffer(state, code, len(code), name.encode()) or lua.lua_pcall(state, 0, 0, 0):
            raise RuntimeError(lua.lua_tolstring(state, -1, None).decode("latin1"))

    try:
        setup = f"local WRONG={'true' if wrong else 'false'};local HEADER={quoted(image[:0x400])};"
        setup += f"local UNLOAD_FFI={quoted(unload_ffi)};local CODE={{"
        setup += "".join(f"[{rva}]={quoted(image_bytes(rva, 64))}," for rva in NATIVES) + "};"
        setup += "local UI_PATHS={" + "".join(f"[{quoted(p)}]=true," for p in sorted(ui_paths)) + "};"
        setup += "local STRINGS={" + "".join(f"[{quoted(k)}]={quoted(v)}," for k, v in strings.items()) + "};"
        run("stand-ins", (setup + stand_ins).encode())
        for name, content in (("artifact_loadouts", script), ("actor_menu", patched)):
            env = f"{name}=setmetatable({{}},{{__index=_G}});setfenv(1,{name});".encode()
            run(name, env + content)
        run("checks", b"checks()")
    finally:
        lua.lua_close(state)


verify(wrong=False)
verify(wrong=True)
print("ok")
