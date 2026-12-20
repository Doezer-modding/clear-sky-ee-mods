// Builds the Last Save Main Menu mods, one per game from your own copy of the game into mods/ and dist/.
// Rerun after a game update:  node build-last-save.js [cs|soc|cop|cs-centered|cop-unofficial [other mod folder or zip]]
// Each edit is anchored on game text that must occur exactly once, so an update fails loudly.
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const VERSION = '1.0.1'
const ROOT = 'C:/Games/GOG Galaxy/Games/'
const GAMES = {
  cs: ['STALKER Clear Sky - EE', 'Last Save Main Menu (Clear Sky EE)'],
  soc: ['STALKER Shadow of Chornobyl - EE', 'Last Save Main Menu (Shadow of Chornobyl EE)'],
  cop: ['STALKER Call of Prypiat - EE', 'Last Save Main Menu (Call of Prypiat EE)']
}
const SCRIPT = 'gamedata/scripts/ui_main_menu.script'

// Same save lookup as the game's own delete-save code in ui_load_dialog.script.
// shortcut: main page id 0 is the engine's epi_main (documented for CoP, same enum in CS/SoC).
const helpers = ext => `-- Last Save Main Menu: show "Last save" at startup, Enter loads it
local lsmm_ext = saved_game_extension or "${ext}" -- only defined once ui_load_dialog has loaded
local function lsmm_newest_save()
	local flist = getFS():file_list_open_ex("$game_saves$", bit_or(FS.FS_ListFiles, FS.FS_RootOnly), "*"..lsmm_ext, true, false)
	if flist:Size() == 0 then return nil end
	flist:Sort(FS.FS_sort_by_modif_down)
	local name = flist:GetAt(0):NameFull()
	return string.sub(name, 0, string.len(name) - string.len(lsmm_ext))
end

local function lsmm_startup()
	if level.present() or _G.__last_save_mm_done then return end
	_G.__last_save_mm_done = true
	local name = lsmm_newest_save()
	if name then get_console():execute("set_last_save "..name) end
end

local function lsmm_enter_checked(self)
	if level.present() or self.mbox_mode ~= 0 or not Is_EULA_accepted() then return false end
	if self.shniaga:CurrentPageId() ~= 0 or not lsmm_newest_save() then return false end
	self:OnButton_last_save()
	return true
end

local function lsmm_enter(self)
	local ok, handled = pcall(lsmm_enter_checked, self)
	return ok and handled
end

`
const edits = ext => [
  ['class "main_menu" (CUIScriptWnd)', m => helpers(ext) + m],
  ['self:InitControls()', m => 'pcall(lsmm_startup)\n\t' + m],
  ['if dik == DIK_keys.DIK_ESCAPE then', m => 'if dik == DIK_keys.DIK_RETURN and lsmm_enter(self) then\n\t\t\t\treturn true\n\t\t\tend\n\t\t\t' + m]
]

// Button order comes from the menu_main_last_save section of each ui_mm_main*.xml: put Last save first.
const MENU_XML = /^gamedata\/configs?\/ui\/ui_mm_main\w*\.xml$/
function moveLastSave (text) {
  const section = /(<menu_main_last_save\b[^>]*>[ \t]*\r?\n)([\s\S]*?)(<\/menu_main_last_save>)/g
  const parts = [...text.matchAll(section)]
  assert.strictEqual(parts.length, 1, 'menu_main_last_save not unique')
  const [whole, open, body, close] = parts[0]
  const line = /^[ \t]*<btn name="btn_lastsave"[^\r\n]*\r?\n/gm
  const found = body.match(line)
  assert.strictEqual(found && found.length, 1, 'btn_lastsave not unique in section')
  return text.replace(whole, () => open + found[0] + body.replace(line, '') + close)
}

function patch (text, ext) {
  const eol = text.includes('\r\n') ? '\r\n' : '\n'
  let out = text.replace(/\r\n/g, '\n')
  for (const [anchor, make] of edits(ext)) {
    assert.strictEqual(out.split(anchor).length - 1, 1, 'anchor not unique: ' + anchor)
    out = out.replace(anchor, () => make(anchor))
  }
  return out.replace(/\n/g, eol)
}

const mods = path.join(__dirname, 'mods')
const dist = path.join(__dirname, 'dist')
// Variants ship another mod's menu layout files (same single move). base: the game they extend;
// keepBase: also keep the game's own xml files the other mod does not ship.
const APPDATA = (process.env.APPDATA || '').replace(/\\/g, '/') + '/Vortex/'
const VARIANTS = {
  'cs-centered': { // "ClearSky Enhanced Centered UI" replaces these two files
    base: 'cs', mod: 'Last Save Main Menu (Clear Sky EE) - Centered UI patch', keepBase: false,
    files: ['ui_mm_main_16.xml', 'ui_mm_main_c_16.xml'],
    path: APPDATA + 'stalkerclearskyenhancededition/mods/ClearSky Enhanced Centered UI 1.0.1 21 3 2026-07-30T20-38Z 2L7x8Ctql'
  },
  'cop-unofficial': { // "Unofficial Call of Prypiat Enhanced Edition Patch" 2.0.4
    base: 'cop', mod: 'Last Save Main Menu (Call of Prypiat EE) - Unofficial Patch version', keepBase: true,
    files: ['ui_mm_main_16.xml'],
    path: APPDATA + 'stalkercallofprypiatenhancededition/mods/Unofficial Call of Prypiat Enhanced Edition Patch-2-0-4-1748597368'
  }
}
const KEYS = [...Object.keys(GAMES), ...Object.keys(VARIANTS)]
const args = process.argv.slice(2)
const wanted = args.filter(a => KEYS.includes(a))
const given = args.find(a => !KEYS.includes(a)) // folder or zip of the other mod
assert(!given || wanted.filter(k => VARIANTS[k]).length === 1, 'unknown argument: ' + given)
const all = !wanted.length
const want = key => all || wanted.includes(key)

function variantFiles (v) {
  let dir = given || v.path
  if (/\.zip$/i.test(dir)) { // tar.exe reads zips
    dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'variant-'))
    execFileSync('C:/Windows/System32/tar.exe', ['-x', '-f', given, '-C', dir])
  }
  return v.files.map(f => {
    const name = 'gamedata/configs/ui/' + f
    const before = fs.readFileSync(path.join(dir, name)).toString('latin1')
    return { name, before, after: moveLastSave(before) }
  })
}
const usable = key => want(key) && (!all || fs.existsSync(VARIANTS[key].path))

// read every archive first, so a failure leaves existing output alone
const built = []
const games = {}
for (const [key, [folder, mod]] of Object.entries(GAMES)) {
  const variants = Object.keys(VARIANTS).filter(k => VARIANTS[k].base === key && usable(k))
  if (!want(key) && !variants.length) continue
  const archive = openArchive(ROOT + folder + '/resources/configs.db')
  const text = archive.read(SCRIPT).toString('latin1')
  const ext = /^saved_game_extension\s*=\s*"([^"]+)"/m.exec(archive.read('gamedata/scripts/ui_load_dialog.script').toString('latin1'))[1]
  const xml = archive.names().filter(n => MENU_XML.test(n)).map(name => {
    const before = archive.read(name).toString('latin1')
    return { name, before, after: moveLastSave(before) }
  })
  assert(xml.length, 'no ui_mm_main xml found')
  archive.close()
  const entry = { mod, text, ext, xml, out: patch(text, ext) }
  if (want(key)) built.push(entry)
  for (const k of variants) {
    const v = VARIANTS[k]
    const own = variantFiles(v)
    const rest = v.keepBase ? xml.filter(x => !own.some(o => o.name === x.name)) : []
    built.push({ ...entry, mod: v.mod, xml: [...rest, ...own] })
  }
}
for (const k of Object.keys(VARIANTS)) {
  if (want(k) && all && !fs.existsSync(VARIANTS[k].path)) console.log(`skipping ${k}, not found: ${VARIANTS[k].path}`)
}
module.exports = { built }

if (require.main === module) {
  fs.mkdirSync(dist, { recursive: true })
  for (const { mod, out } of built) {
    const dir = path.join(mods, mod)
    const zip = path.join(dist, `${mod}-${VERSION}.zip`)
    fs.rmSync(dir, { recursive: true, force: true })
    fs.rmSync(zip, { force: true })
    const file = path.join(dir, SCRIPT)
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, out, 'latin1')
    for (const { name, after } of built.find(b => b.mod === mod).xml) {
      fs.mkdirSync(path.dirname(path.join(dir, name)), { recursive: true })
      fs.writeFileSync(path.join(dir, name), after, 'latin1')
    }
    // Nexus wants gamedata/ at the root of each zip; Windows' tar.exe writes zips
    execFileSync('C:/Windows/System32/tar.exe', ['-a', '-c', '-f', zip, 'gamedata'], { cwd: dir })
    console.log(zip)
  }
}
