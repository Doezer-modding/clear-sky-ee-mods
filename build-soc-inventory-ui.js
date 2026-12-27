const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { openArchive } = require('./lib/xrdb')

const DEFAULT_GAME = 'C:\\Games\\GOG Galaxy\\Games\\STALKER Shadow of Chornobyl - EE'
const VERSION = '1.0.0'
const ZIP_NAME = `CoP-Inspired-Inventory-SOC-EE-${VERSION}.zip`
const UI = 'gamedata/config/ui/'
const TEXTURES = 'gamedata/textures/ui/'
const LAYOUTS = ['inventory_new.xml', 'inventory_new_16.xml', 'inventory_new_c_16.xml']
const BACK = { x: 8, y: 64, width: 1008, height: 660 }
const BACK_TEXTURE = 'soc_cop_inventory_back'
const CLEAR_TEXTURE = 'soc_cop_inventory_clear'
const PANEL = {
  gear: { x: 360, y: 70, width: 322, height: 647 },
  bag: { x: 688, y: 70, width: 322, height: 653 },
  item: { x: 14, y: 222, width: 340, height: 495 },
  belt: { x: 14, y: 70, width: 340, height: 146 }
}

function replaceOne (xml, pattern, update) {
  assert.equal([...xml.matchAll(pattern)].length, 1, `Expected one match for ${pattern}`)
  return xml.replace(pattern, update)
}

function place (xml, tag, attrs) {
  return replaceOne(xml, new RegExp(`<${tag}\\b[^>]*>`, 'g'), node => {
    for (const [name, value] of Object.entries(attrs)) {
      const attr = new RegExp(`\\b${name}\\s*=\\s*"[^"]*"`, 'g')
      node = name === 'stretch' && !node.includes('stretch=')
        ? node.replace(/\/?>$/, end => ` stretch="${value}"${end}`)
        : replaceOne(node, attr, () => `${name}="${value}"`)
    }
    return node
  })
}

function patchLayout (xml, file) {
  const wide = file !== LAYOUTS[0]
  const slots = text => {
    text = place(text, 'belt_slots', { x: 24, y: 75, width: 320, height: 80, stretch: 1 })
    text = replaceOne(text, /<texture>ui_slots_belt<\/texture>/g, () => `<texture>ui\\${CLEAR_TEXTURE}</texture>`)
    text = place(text, 'dragdrop_belt', { x: wide ? 72 : 34, y: 82, width: wide ? 225 : 300 })
    text = place(text, 'dragdrop_pistol', { x: wide ? 463 : 443, y: 86 })
    return place(text, 'dragdrop_automatic', { x: wide ? 404 : 365, y: 201 })
  }
  xml = place(xml, 'back', { ...BACK, stretch: 1 })
  xml = replaceOne(xml, /<texture>ui_inventory_main<\/texture>/g, () => `<texture>ui\\${BACK_TEXTURE}</texture>`)
  if (wide) {
    for (const mode of ['quickslots_enabled', 'quickslots_disabled']) {
      xml = replaceOne(xml, new RegExp(`<${mode}>[\\s\\S]*?<\\/${mode}>`, 'g'), slots)
    }
    xml = place(xml, 'belt_quickslots', { x: 79, y: 147, width: 210, height: 68 })
    xml = replaceOne(xml, /<texture>ui_quickslots_belt<\/texture>/g, () => `<texture>ui\\${CLEAR_TEXTURE}</texture>`)
    xml = place(xml, 'dragdrop_quickslots', { x: 94, y: 144 })
    for (let i = 1; i <= 4; i++) {
      xml = place(xml, `quick_slot${i}_text`, { x: 107 + 45 * (i - 1), y: 204 })
    }
  } else {
    xml = slots(xml)
  }
  xml = place(xml, 'bag_static', { x: 691, y: 74, width: 317, height: 478 })
  // Native bag cells are relative to bag_static; the item-info panel follows descr_static.
  xml = place(xml, 'dragdrop_bag', { x: wide ? 10 : 6 })
  xml = place(xml, 'money_static', { x: wide ? 916 : 889, y: 76 })
  xml = place(xml, 'descr_static', { x: 17, y: 230 })
  xml = place(xml, 'character_frame_window', { x: 386, y: 331, height: 374 })
  xml = place(xml, 'static_personal', { y: 80 })
  xml = place(xml, 'dragdrop_outfit', { x: wide ? 483 : 470, y: 374 })
  xml = place(xml, 'outfit_info', { x: 714, y: 553, height: 170 })
  xml = replaceOne(xml, /<outfit_info\b[\s\S]*?<\/outfit_info>/g, section =>
    place(section, 'scroll_view', { height: 137 }))
  xml = place(xml, 'rank', { x: 594, y: 354 })
  xml = place(xml, 'progress_background', { x: 377, y: 406 })
  xml = place(xml, 'progress_back_rank', { x: 616, y: 424 })

  const nav = {
    BagList: { l: 'AutomaticList', t: 'PistolList' },
    PistolList: { l: 'BeltList', r: 'BagList', b: 'AutomaticList' },
    AutomaticList: { l: wide ? 'QuickSlot' : 'BeltList', r: 'BagList', t: 'PistolList', b: wide ? 'OutfitList' : 'BagList' },
    BeltList: { r: 'PistolList', b: wide ? 'QuickSlot' : 'AutomaticList' },
    OutfitList: { r: 'BagList', t: 'AutomaticList' },
    QuickSlot: { r: 'AutomaticList', t: 'BeltList' }
  }
  return xml.replace(/<wnd_selector_info wnd="(\w+)"[^>]*\/>/g, (_, name) => {
    assert(nav[name], `Unknown inventory navigation target: ${name}`)
    const edges = Object.entries(nav[name]).map(([dir, target]) => ` wnd_${dir}="${target}"`).join('')
    return `<wnd_selector_info wnd="${name}"${edges} />`
  })
}

// Legacy 32-bit ARGB DDS: use a private texture so no shared UI atlas is replaced.
function dds (width, height, paint) {
  const pixels = Buffer.alloc(width * height * 4)
  if (paint) {
    const rect = (x, y, w, h, argb) => {
      assert(x >= 0 && y >= 0 && x + w <= width && y + h <= height, 'Texture rectangle outside canvas')
      for (let row = y; row < y + h; row++) pixels.fill(argb, (row * width + x) * 4, (row * width + x + w) * 4, 'hex')
    }
    paint(rect)
  }
  const header = Buffer.alloc(128)
  header.write('DDS ')
  for (const [offset, value] of [
    [4, 124], [8, 0x100f], [12, height], [16, width], [20, width * 4],
    [76, 32], [80, 0x41], [88, 32], [92, 0xff0000], [96, 0xff00], [100, 0xff],
    [104, 0xff000000], [108, 0x1000]
  ]) header.writeUInt32LE(value, offset)
  return Buffer.concat([header, pixels])
}

function backdrop () {
  return dds(1024, 1024, rect => {
    const fill = (x, y, w, h, color) => rect(x, y, w, h,
      `${color.slice(4, 6)}${color.slice(2, 4)}${color.slice(0, 2)}ff`)
    fill(0, 0, 1024, 1024, '161a1d')
    // The 1024 square maps to the logical inventory background rectangle.
    const box = (x, y, width, height, color) => {
      const sx = value => Math.round((value - BACK.x) * 1024 / BACK.width)
      const sy = value => Math.round((value - BACK.y) * 1024 / BACK.height)
      fill(sx(x), sy(y), sx(x + width) - sx(x), sy(y + height) - sy(y), color)
    }
    for (const { x, y, width, height } of Object.values(PANEL)) {
      box(x, y, width, height, '51565a')
      box(x + 2, y + 2, width - 4, height - 4, '262c31')
      box(x + 2, y + 2, width - 4, 5, '857153')
    }
    box(368, 194, 305, 1, '51565a')
    box(368, 316, 305, 1, '51565a')
    box(699, 551, 300, 1, '51565a')
  })
}

function buildFiles (game) {
  const archive = openArchive(path.join(game, 'resources', 'configs.db'))
  try {
    const files = new Map(LAYOUTS.map(name => {
      const entry = UI + name
      assert(archive.has(entry), `Not the expected SoC EE config archive: missing ${entry}`)
      return [entry, Buffer.from(patchLayout(archive.read(entry).toString('latin1'), name), 'latin1')]
    }))
    files.set(`${TEXTURES}${BACK_TEXTURE}.dds`, backdrop())
    files.set(`${TEXTURES}${CLEAR_TEXTURE}.dds`, dds(4, 4))
    return files
  } finally {
    archive.close()
  }
}

if (require.main === module) {
  const [game = DEFAULT_GAME, output = path.join(__dirname, 'dist'), ...extra] = process.argv.slice(2)
  assert.equal(extra.length, 0, 'Usage: node build-soc-inventory-ui.js [SoC game folder] [output folder]')
  const files = buildFiles(game)
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'soc-inventory-ui-'))
  try {
    for (const [name, data] of files) {
      const file = path.join(temp, name)
      fs.mkdirSync(path.dirname(file), { recursive: true })
      fs.writeFileSync(file, data)
    }
    const zip = path.join(path.resolve(output), ZIP_NAME)
    execFileSync('tar.exe', ['-a', '-c', '-f', path.join(temp, ZIP_NAME), 'gamedata'], { cwd: temp })
    fs.mkdirSync(path.dirname(zip), { recursive: true })
    fs.copyFileSync(path.join(temp, ZIP_NAME), zip)
    console.log(zip)
  } finally {
    fs.rmSync(temp, { recursive: true })
  }
}
