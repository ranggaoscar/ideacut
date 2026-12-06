// The Desktop half must load as one plain ES module and register its page.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'

const read = name => fs.readFileSync(new URL('../desktop/' + name, import.meta.url), 'utf8').replace(/\r\n/g, '\n')
const source = read('plugin.js')
assert.ok(source.includes(read('player.js').trimEnd()) && source.includes(read('page.js')), 'plugin.js is stale: run python scripts/build.py')
const imports = [...source.matchAll(/^import .* from '(.*)'$/gm)].map(m => m[1])
assert.deepEqual(imports, ['@hermes/plugin-sdk', 'react'], 'only the SDK and react may be imported')
assert.ok(!/composer\.submit\(/.test(source), 'must never send a chat message by itself')

// Hermes Chat is the only conversation surface: the page may hand a draft to
// the real composer, never collect a prompt of its own.
assert.ok(!/icx-ask|Send to Hermes chat|icx-ideas/.test(read('page.js')), 'the page must not build its own chat box')
assert.ok(/host\.newChat\(/.test(source), 'opening a chat must use the app door')
assert.ok(/composer\.setDraft\(|composer\.insertText\(/.test(source), 'a draft must land in the real composer')
assert.ok(/icx-state/.test(source) && !/icx-badge/.test(source), 'status belongs in the card meta row')
assert.ok(/Edit with Hermes/.test(source) && /Library/.test(source), 'the editor needs a gallery exit and a chat handoff')

const sdk = 'const ROUTES_AREA="routes",SIDEBAR_NAV_AREA="nav",host={};const h=()=>null,Fragment=null,useState=null,useEffect=null,useRef=null,useMemo=null,useCallback=null,useQuery=null,useQueryClient=null;\n'
const mod = await import('data:text/javascript;base64,' + Buffer.from(sdk + source.replace(/^import .* from .*\n/gm, '')).toString('base64'))
const items = [], cleanup = []
const ctx = { registerMany(list) { items.push(...list); return () => { items.length = 0 } }, onDispose(fn) { cleanup.push(fn) } }
mod.default.register(ctx); mod.default.register(ctx)
assert.equal(items.length, 2)
assert.equal(items[0].data.path, '/ideacut')
cleanup[0](); assert.equal(items.length, 0)

// the page and the Python model must agree on what exists
const { IdeaCut, FIELDS, BLANK, MUSIC_OPTIONS, VOICE_PRESET_OPTIONS, CAPTION_OPTIONS } = mod.internals
const dump = 'import sys,json,tempfile;sys.path.insert(0,".");from tests._pkg import load;load(tempfile.mkdtemp());from ideacut import model;' +
  'print(json.dumps({"types":list(model.SCENES),"themes":list(model.THEMES),"transitions":list(model.TRANSITIONS),' +
  '"captions":list(model.CAPTION_STYLES),"music_moods":list(model.MUSIC_MOODS),"voice_presets":list(model.VOICE_PRESETS),' +
  '"icons":list(model.ICONS),"ratios":list(model.RATIOS),"fields":{k:list(v) for k,v in model.SCENES.items()}}))'
const py = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c', dump], { cwd: new URL('..', import.meta.url), encoding: 'utf8' }))
assert.deepEqual([...IdeaCut.TYPES].sort(), [...py.types].sort())
assert.deepEqual(Object.keys(IdeaCut.THEMES), py.themes)
assert.deepEqual(IdeaCut.TRANSITIONS, py.transitions)
assert.deepEqual(IdeaCut.CAPTION_STYLES, py.captions)
assert.deepEqual(IdeaCut.MUSIC_MOODS, py.music_moods)
assert.deepEqual(IdeaCut.VOICE_PRESETS, py.voice_presets)
assert.deepEqual(MUSIC_OPTIONS.map(([id]) => id), py.music_moods)
assert.deepEqual(VOICE_PRESET_OPTIONS.map(([id]) => id), py.voice_presets)
assert.deepEqual(CAPTION_OPTIONS.map(([id]) => id), py.captions)
assert.deepEqual([...IdeaCut.ICONS].sort(), [...py.icons].sort())
assert.deepEqual(Object.keys(IdeaCut.SIZES), py.ratios)
for (const [type, fields] of Object.entries(FIELDS)) for (const [key] of fields) assert.ok(py.fields[type].includes(key), `${type}.${key} is not a model field`)
assert.deepEqual(FIELDS.screen.map(([key]) => key), ['clip', 'step', 'headline', 'text', 'url', 'frame', 'trim', 'speed', 'crop', 'zoom'])
for (const newType of ['broll', 'news_card', 'split']) {
  assert.ok(IdeaCut.TYPES.includes(newType), `player missing scene type ${newType}`)
  assert.ok(FIELDS[newType] && FIELDS[newType].length > 0, `page missing FIELDS.${newType}`)
}
const page = read('page.js')
for (const control of ['CLIP_FILTERS', 'Screen recording…', "setTrim('start'", "setTrim('end'", 'setSpeed', 'setCrop', 'scene.zoom',
  'Voice preset', 'Music mood', 'Automatic SFX', 'Caption style', 'B-roll…']) assert.ok(page.includes(control), `editor missing ${control}`)
assert.ok(/extensions: \['mp4', 'webm', 'mov', 'm4v', 'mkv'\]/.test(page), 'clip picker must include supported video extensions')
assert.ok(/min: 0\.25, max: 4/.test(page), 'speed control must expose the model range')
assert.ok(/fractions 0–1/.test(page), 'crop controls must explain normalized coordinates')
for (const scene of Object.values(BLANK)) assert.ok(py.types.includes(scene.type))

// caption config backward compatibility (v1.2 booleans + v2.0 styles)
assert.equal(IdeaCut.captionStyle({ captions: false }), 'off')
assert.equal(IdeaCut.captionStyle({ captions: true }), 'clean')
assert.equal(IdeaCut.captionStyle({ captions: 'bold-pop' }), 'bold-pop')
assert.equal(IdeaCut.captionStyle({ captions: 'karaoke' }), 'karaoke')
assert.equal(IdeaCut.captionStyle({ captions: 'off' }), 'off')

const p = { scenes: [{ duration: 3 }, { duration: 5 }] }
assert.equal(IdeaCut.duration(p), 8)
assert.deepEqual(IdeaCut.sceneAt(p, 4), { index: 1, local: 1, start: 3 })
assert.equal(IdeaCut.sceneAt(p, 0).index, 0)
console.log('PASS desktop: single module, registration, model parity, v2 scenes, captions, timeline')
