/*
 * IDEA CUT — the Hermes Desktop page.
 *
 * Two screens: a library of videos, and one video open with a live preview.
 * The preview is the real player (the same code that renders the MP4), so what
 * plays here is what gets exported. Every edit goes through the same `edit`
 * operations the agent uses; the page and the chat always see one project.
 */
const rpc = (name, params = {}) => host.request(`plugin.ideacut.${name}`, params)
const THEME_NAMES = Object.keys(IdeaCut.THEMES)
const RATIOS = [['16:9', 'Landscape'], ['9:16', 'Vertical'], ['1:1', 'Square'], ['4:5', 'Portrait']]
const TYPE_LABEL = { title: 'Title', statement: 'Statement', showcase: 'Showcase', features: 'Features', steps: 'Steps', stats: 'Numbers', quote: 'Quote', code: 'Code', photo: 'Photo', gallery: 'Gallery', outro: 'Outro', screen: 'Screen recording', broll: 'B-roll', news_card: 'News card', split: 'Split comparison' }
const IMAGE_FILTERS = [{ name: 'Images', extensions: ['png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif'] }]
const CLIP_FILTERS = [{ name: 'Video clips', extensions: ['mp4', 'webm', 'mov', 'm4v', 'mkv'] }]
const MEDIA_FILTERS = [{ name: 'Videos & Images', extensions: ['mp4', 'webm', 'mov', 'm4v', 'mkv', 'png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif'] }]
const MUSIC_OPTIONS = [
  ['tech-launch', 'Tech Launch · 116 BPM'],
  ['lofi-tutorial', 'Lo-Fi Tutorial · 82 BPM'],
  ['hype-trend', 'Hype Trend · 126 BPM'],
  ['cinematic', 'Cinematic · 74 BPM'],
  ['upbeat-short', 'Upbeat Short · 118 BPM'],
  ['minimal-corp', 'Minimal Corporate · 98 BPM'],
]
const VOICE_PRESET_OPTIONS = [
  ['id-female-natural', 'ID · Female Natural', 'id'],
  ['id-male-casual', 'ID · Male Casual', 'id'],
  ['id-pro-narrator', 'ID · Pro Narrator', 'id'],
  ['id-energetic', 'ID · Energetic', 'id'],
  ['en-founder', 'EN · Founder', 'en'],
  ['en-energetic', 'EN · Energetic', 'en'],
  ['en-studio-female', 'EN · Studio Female', 'en'],
  ['en-casual-female', 'EN · Casual Female', 'en'],
]
const CAPTION_OPTIONS = [
  ['off', 'Off'],
  ['clean', 'Clean pill'],
  ['bold-pop', 'Bold pop (social)'],
  ['karaoke', 'Karaoke highlight'],
]
// What a person can change per scene type. [key, label, kind, options]
const FIELDS = {
  title: [['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['text', 'Supporting line', 'area'], ['align', 'Alignment', 'pick', ['center', 'left']]],
  statement: [['kicker', 'Small label'], ['headline', 'Statement', 'area'], ['text', 'Supporting line', 'area']],
  showcase: [['image', 'Screenshot', 'image'], ['step', 'Step label'], ['headline', 'Headline', 'area'], ['text', 'Caption', 'area'], ['url', 'Address bar'], ['frame', 'Device', 'pick', ['browser', 'macos', 'phone', 'none']], ['backdrop', 'Backdrop', 'pick', ['auto', 'gradient', 'studio', 'sunset', 'ocean', 'none']], ['layout', 'Device position', 'pick', ['left', 'right', 'center']], ['label', 'Callout label']],
  features: [['headline', 'Headline', 'area'], ['text', 'Supporting line'], ['items', 'Cards', 'items', ['title', 'text']]],
  steps: [['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['text', 'Supporting line'], ['items', 'Steps', 'items', ['title', 'text']]],
  stats: [['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['items', 'Numbers', 'items', ['value', 'label']]],
  quote: [['quote', 'Quote', 'area'], ['author', 'Name'], ['role', 'Role']],
  code: [['headline', 'Headline', 'area'], ['text', 'Supporting line'], ['title', 'Window title'], ['code', 'Code or terminal lines', 'code']],
  photo: [['image', 'Picture', 'image'], ['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['text', 'Supporting line', 'area']],
  gallery: [['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['text', 'Supporting line', 'area']],
  outro: [['headline', 'Headline', 'area'], ['text', 'Supporting line', 'area'], ['cta', 'Button'], ['url', 'Link']],
  screen: [['clip', 'Recording', 'clip'], ['step', 'Step label'], ['headline', 'Headline', 'area'], ['text', 'Caption', 'area'], ['url', 'Address bar'], ['frame', 'Device', 'pick', ['browser', 'macos', 'phone', 'none']], ['trim', 'Trim', 'trim'], ['speed', 'Speed', 'number'], ['crop', 'Crop', 'crop'], ['zoom', 'Camera zoom', 'zoom']],
  broll: [['clip', 'Video clip', 'clip'], ['image', 'Or still image', 'image'], ['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['text', 'Caption', 'area'], ['motion', 'Camera motion', 'pick', ['ken-burns', 'zoom-in', 'zoom-out', 'drift-left', 'drift-right', 'still']], ['scrim', 'Overlay scrim', 'pick', ['dark', 'subtle', 'none']], ['trim', 'Trim', 'trim'], ['speed', 'Speed', 'number']],
  news_card: [['image', 'Captured screenshot', 'image'], ['source', 'Source / Domain'], ['badge', 'Badge'], ['date', 'Date'], ['headline', 'Headline', 'area'], ['excerpt', 'Key excerpt', 'area'], ['highlight', 'Highlighted phrase'], ['url', 'Source URL']],
  split: [['kicker', 'Small label'], ['headline', 'Headline', 'area'], ['divider', 'Center badge (e.g. VS)'], ['left', 'Left / Top panel', 'panel'], ['right', 'Right / Bottom panel', 'panel']]
}
const BLANK = {
  title: { type: 'title', headline: 'Your headline' }, statement: { type: 'statement', headline: 'One clear *idea*' },
  features: { type: 'features', headline: 'What you get', items: [{ title: 'First benefit' }, { title: 'Second benefit' }, { title: 'Third benefit' }] },
  steps: { type: 'steps', headline: 'How it works', items: [{ title: 'First step' }, { title: 'Second step' }, { title: 'Third step' }] },
  stats: { type: 'stats', headline: 'In numbers', items: [{ value: '10x', label: 'Faster' }, { value: '99%', label: 'Uptime' }] },
  quote: { type: 'quote', quote: 'What someone said about it.', author: 'Name' },
  code: { type: 'code', headline: 'Get started', code: '$ install my-app\nDone.' },
  news_card: { type: 'news_card', source: 'techcrunch.com', badge: 'TREND', headline: 'Key headline from the source', excerpt: 'Highlight the key sentence that matters most to your audience.', highlight: 'key sentence that matters most' },
  split: { type: 'split', headline: 'Side by side', divider: 'VS', left: { label: 'Before', title: 'Manual workflow', items: [{ value: '4h', label: 'Per video' }] }, right: { label: 'After', title: 'With IDEA CUT', items: [{ value: '4m', label: 'Per video' }] } },
  outro: { type: 'outro', headline: 'Try it today', cta: 'Get started' }
}

const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
const errorText = e => String((e && (e.message || e.error)) || e || 'Something went wrong').replace(/^Error:\s*/, '')
const sceneLabel = sc => sc.headline || sc.quote || (sc.code || '').split('\n')[0] || TYPE_LABEL[sc.type]
const plain = s => String(s || '').replace(/\*/g, '')

const PAGE_CSS = `
.icx{height:100%;display:flex;flex-direction:column;min-height:0;font-size:13px;color:inherit;--line:var(--ui-stroke-secondary,rgba(128,128,128,.25));--dim:var(--ui-text-tertiary,rgba(128,128,128,.9));--mid:var(--ui-text-secondary,inherit);--acc:var(--ui-accent,#6d8cff);--well:color-mix(in srgb,currentColor 5%,transparent);--well2:color-mix(in srgb,currentColor 9%,transparent)}
.icx *{box-sizing:border-box}
.icx button{font:inherit;color:inherit;cursor:pointer}
.icx-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:30px;padding:0 12px;border-radius:8px;border:1px solid var(--line);background:transparent;white-space:nowrap}
.icx-btn:hover:not(:disabled){background:var(--well2)}
.icx-btn:disabled{opacity:.45;cursor:default}
.icx-btn[data-v=primary]{background:var(--acc);border-color:transparent;color:#fff;font-weight:600}
.icx-btn[data-v=primary]:hover:not(:disabled){filter:brightness(1.08);background:var(--acc)}
.icx-btn[data-v=ghost]{border-color:transparent}
.icx-btn[data-sq]{width:30px;padding:0}
.icx-btn svg{width:15px;height:15px}
.icx-in,.icx-ta,.icx-sel{width:100%;border:1px solid var(--line);background:var(--well);color:inherit;border-radius:8px;padding:7px 9px;font:inherit;outline:none}
.icx-in:focus,.icx-ta:focus,.icx-sel:focus{border-color:var(--acc)}
.icx-ta{resize:vertical;min-height:58px;line-height:1.4}
.icx-ta[data-code]{font-family:ui-monospace,Consolas,monospace;font-size:12px;min-height:120px;white-space:pre}
.icx-sel option{color:#111}
.icx-lbl{display:block;font-size:11px;color:var(--dim);margin:0 0 5px;letter-spacing:.02em}
.icx-f{margin-bottom:13px}
.icx-hint{color:var(--dim);font-size:12px;line-height:1.45;margin:0}

.icx-home{flex:1;overflow:auto;padding:0 0 64px}
.icx-bar{position:sticky;top:0;z-index:6;display:flex;align-items:center;gap:12px;padding:17px 30px;border-bottom:1px solid var(--line);background:var(--ui-bg-primary,transparent);backdrop-filter:blur(12px)}
.icx-brand{display:flex;align-items:center;gap:11px;min-width:0}
.icx-brand>svg{width:28px;height:28px;flex:none}
.icx-word{line-height:1;font-size:14.5px;font-weight:680;letter-spacing:.17em;text-transform:uppercase}
.icx-word small{display:block;margin-top:5px;font-size:9.5px;font-weight:500;letter-spacing:.13em;text-transform:uppercase;color:var(--dim)}
.icx-bar .sp{flex:1}
.icx-sect{max-width:1240px;margin:0 auto;padding:26px 30px 14px;display:flex;align-items:baseline;gap:10px}
.icx-sect h2{margin:0;font-size:12px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:var(--mid)}
.icx-sect span{color:var(--dim);font-size:12px}
.icx-chip{height:26px;padding:0 10px;border-radius:999px;border:1px solid var(--line);background:transparent;font-size:12px}
.icx-chip[aria-pressed=true]{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 16%,transparent)}
.icx-grid{max-width:1240px;margin:0 auto;padding:0 30px;display:grid;grid-template-columns:repeat(auto-fill,minmax(266px,1fr));gap:20px;align-items:start}
.icx-card{position:relative;border:1px solid var(--line);border-radius:13px;overflow:hidden;background:var(--well);text-align:left;padding:0;display:flex;flex-direction:column;transition:border-color .15s ease}
.icx-card:hover{border-color:var(--acc)}
.icx-card:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.icx-poster{position:relative;height:172px;background:#07080c;overflow:hidden}
.icx-poster>div{position:absolute;inset:0}
.icx-state{margin-left:auto;display:inline-flex;align-items:center;gap:5px;font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--mid)}
.icx-state i{width:5px;height:5px;border-radius:50%;background:#98a1b0;flex:none}
.icx-state[data-s=exported] i{background:#3ecf8e}
.icx-state[data-s=modified] i{background:#e0a33a}
.icx-state[data-s=rendering] i{background:var(--acc);animation:icx-pulse 1.2s ease-in-out infinite}
@keyframes icx-pulse{50%{opacity:.25}}
.icx-card b{display:block;font-weight:600;padding:11px 13px 3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.icx-meta{display:flex;align-items:center;gap:7px;color:var(--dim);font-size:11.5px;padding:0 13px 12px}
.icx-meta u{width:2px;height:2px;border-radius:50%;background:currentColor;opacity:.6}
.icx-empty{max-width:1240px;margin:0 auto;padding:64px 30px;display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center}
.icx-empty>svg{width:40px;height:40px;opacity:.5;margin-bottom:6px}
.icx-empty b{font-size:15px;font-weight:600}
.icx-empty p{margin:0 0 6px;color:var(--dim);font-size:12.5px;max-width:340px;line-height:1.55}
.icx-warns{max-width:1240px;margin:0 auto;padding:16px 30px 0}
.icx-warn{max-width:1240px;margin:0 auto;border:1px solid #c98a1b;border-radius:10px;padding:10px 12px;font-size:12.5px;line-height:1.5}

.icx-top{flex:none;display:flex;align-items:center;gap:8px;padding:9px 14px;border-bottom:1px solid var(--line)}
.icx-top .icx-in{max-width:320px;font-weight:600;background:transparent;border-color:transparent}
.icx-top .icx-in:hover{border-color:var(--line)}
.icx-top .sp{flex:1}
.icx-top small{color:var(--dim)}
.icx-work{flex:1;min-height:0;display:grid;grid-template-columns:232px minmax(0,1fr) 316px}
.icx-list{border-right:1px solid var(--line);overflow:auto;padding:10px}
.icx-row{width:100%;display:grid;grid-template-columns:22px minmax(0,1fr);gap:4px 8px;text-align:left;border:1px solid transparent;border-radius:9px;background:transparent;padding:8px 9px;margin-bottom:3px}
.icx-row:hover{background:var(--well)}
.icx-row[aria-current=true]{background:var(--well2);border-color:var(--line)}
.icx-row i{font-style:normal;color:var(--dim);font-variant-numeric:tabular-nums;grid-row:span 2;padding-top:1px}
.icx-row b{font-weight:560;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.icx-row span{color:var(--dim);font-size:11.5px}
.icx-add{display:flex;flex-wrap:wrap;gap:5px;margin-top:10px;padding-top:10px;border-top:1px solid var(--line)}
.icx-add .icx-chip:hover{border-color:var(--acc)}
.icx-mid{display:flex;flex-direction:column;min-width:0;min-height:0}
.icx-stage{flex:1;min-height:0;position:relative;margin:18px 18px 8px;border-radius:10px;overflow:hidden}
.icx-stage>div{position:absolute;inset:0}
.icx-transport{flex:none;display:flex;align-items:center;gap:10px;padding:6px 18px 14px}
.icx-transport input[type=range]{flex:1;accent-color:var(--acc);height:4px}
.icx-transport code{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--mid);min-width:86px;text-align:right}
.icx-marks{position:relative;height:6px;margin:0 18px 0 58px}
.icx-side{border-left:1px solid var(--line);overflow:auto;padding:0 14px 30px}
.icx-tabs{display:flex;gap:2px;position:sticky;top:0;background:var(--ui-bg-primary,var(--background,transparent));backdrop-filter:blur(10px);padding:10px 0 9px;margin-bottom:6px;z-index:2}
.icx-tabs button{border:0;background:transparent;padding:5px 10px;border-radius:7px;color:var(--dim)}
.icx-tabs button[aria-selected=true]{background:var(--well2);color:inherit}
.icx-sec{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);margin:18px 0 9px}
.icx-two{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.icx-item{border:1px solid var(--line);border-radius:9px;padding:8px;margin-bottom:7px;display:grid;gap:6px;position:relative}
.icx-item .x{position:absolute;right:4px;top:4px;border:0;background:transparent;color:var(--dim);width:20px;height:20px;border-radius:5px}
.icx-item .x:hover{background:var(--well2);color:inherit}
.icx-swatches{display:grid;grid-template-columns:repeat(3,1fr);gap:7px}
.icx-sw{height:46px;border-radius:9px;border:2px solid transparent;padding:0;position:relative;overflow:hidden;font-size:10.5px;display:flex;align-items:flex-end;justify-content:flex-start}
.icx-sw[aria-pressed=true]{border-color:var(--acc)}
.icx-sw em{font-style:normal;padding:3px 6px;text-transform:capitalize}
.icx-sw u{position:absolute;right:6px;top:6px;width:12px;height:12px;border-radius:50%}
.icx-check{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.icx-check input{accent-color:var(--acc)}
.icx-prog{height:4px;border-radius:4px;background:var(--well2);overflow:hidden;margin:8px 0}
.icx-prog i{display:block;height:100%;background:var(--acc);transition:width .4s}
.icx-pop{position:absolute;right:14px;top:50px;width:300px;z-index:20;border:1px solid var(--line);border-radius:12px;padding:14px;background:var(--ui-bg-elevated,var(--popover,#16171c));box-shadow:0 18px 50px rgba(0,0,0,.4)}
.icx-pop h3{margin:0 0 8px;font-size:13px}
.icx-thumb{height:92px;border-radius:8px;border:1px solid var(--line);background-size:cover;background-position:50% 0;margin-bottom:7px}
@media (max-width:1080px){.icx-work{grid-template-columns:190px minmax(0,1fr) 272px}}
`

const PATHS = {
  back: 'M15 5l-7 7 7 7', play: 'M7 4.5v15l12-7.5z', pause: 'M7 5h3.5v14H7zM13.5 5H17v14h-3.5z', undo: 'M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3',
  redo: 'M15 14l5-5-5-5M20 9H10a6 6 0 0 0 0 12h3', up: 'M6 14l6-6 6 6', down: 'M6 10l6 6 6-6', copy: 'M9 9h10v10H9zM5 15V5h10', trash: 'M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13',
  export: 'M12 15V4M7 9l5-5 5 5M4 20h16', chat: 'M4 5h16v11H9l-5 4z', folder: 'M3 7h7l2 2h9v10H3z', x: 'M6 6l12 12M18 6L6 18', plus: 'M12 5v14M5 12h14',
  grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z', spark: 'M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z'
}
function Icon({ name, fill }) {
  return h('svg', { viewBox: '0 0 24 24', fill: fill ? 'currentColor' : 'none', stroke: fill ? 'none' : 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true }, h('path', { d: PATHS[name] }))
}
function Btn({ v, sq, children, ...rest }) {
  return h('button', { type: 'button', className: 'icx-btn', 'data-v': v, 'data-sq': sq ? '' : undefined, ...rest }, children)
}
/** Text control that saves when you leave it (or press Enter), not on every key. */
function Commit({ value, onCommit, area, code, ...rest }) {
  const [draft, setDraft] = useState(value ?? '')
  const focused = useRef(false)
  useEffect(() => { if (!focused.current) setDraft(value ?? '') }, [value])
  const done = () => { focused.current = false; if (draft !== (value ?? '')) onCommit(draft) }
  return h(area || code ? 'textarea' : 'input', {
    className: area || code ? 'icx-ta' : 'icx-in', 'data-code': code ? '' : undefined, value: draft, spellCheck: !code,
    onFocus: () => { focused.current = true }, onChange: e => setDraft(e.target.value), onBlur: done,
    onKeyDown: e => { if (e.key === 'Enter' && (!(area || code) || e.metaKey || e.ctrlKey)) e.currentTarget.blur() }, ...rest
  })
}
function Field({ label, children }) { return h('label', { className: 'icx-f', style: { display: 'block' } }, h('span', { className: 'icx-lbl' }, label), children) }

/* ---- assets: images arrive once per project as data URLs and are kept ---- */
const assetCache = new Map()
function useAssets(project) {
  const names = Object.keys(project?.assets || {})
  const key = project ? project.id + '|' + names.join('|') : ''
  const [, bump] = useState(0)
  useEffect(() => {
    if (!project) return
    let live = true
    names.forEach(name => {
      const k = project.id + '/' + name
      if (assetCache.has(k)) return
      assetCache.set(k, null)
      rpc('asset', { project_id: project.id, name }).then(r => { assetCache.set(k, r.url); if (live) bump(n => n + 1) }, () => assetCache.delete(k))
    })
    return () => { live = false }
  }, [key])
  const map = {}
  let loaded = 0
  names.forEach(name => { const url = assetCache.get(project.id + '/' + name); if (url) { map[name] = url; loaded++ } })
  return { map, ready: loaded === names.length, stamp: loaded }
}

/** The real player, mounted into the page. */
function Player({ project, assets, stamp, time, onReady }) {
  const box = useRef(null), player = useRef(null), t = useRef(time)
  t.current = time
  useEffect(() => {
    if (!box.current || !project) return
    const mounted = IdeaCut.mount(box.current, project, { assets, time: t.current })
    player.current = mounted
    if (onReady) onReady(mounted)
    return () => { mounted.destroy(); player.current = null }
  }, [project && project.id, project && project.revision, stamp])
  useEffect(() => { if (player.current) player.current.seek(time) }, [time])
  return h('div', { ref: box })
}

const STATUS_NAME = { draft: 'Draft', modified: 'Edited', exported: 'Exported', rendering: 'Rendering' }

/** The mark: crop marks around a play head — drawn once, in theme colours. */
function Mark() {
  const c = { stroke: 'var(--acc)', strokeWidth: 2.2, strokeLinecap: 'round', strokeLinejoin: 'round' }
  return h('svg', { viewBox: '0 0 32 32', 'aria-hidden': true, fill: 'none' },
    h('path', { d: 'M4 11V6.6A2.6 2.6 0 0 1 6.6 4H11', ...c }),
    h('path', { d: 'M21 4h4.4A2.6 2.6 0 0 1 28 6.6V11', ...c }),
    h('path', { d: 'M28 21v4.4a2.6 2.6 0 0 1-2.6 2.6H21', ...c }),
    h('path', { d: 'M11 28H6.6A2.6 2.6 0 0 1 4 25.4V21', ...c }),
    h('path', { d: 'M13.8 11.5l7.4 4.5-7.4 4.5z', fill: 'var(--acc)', stroke: 'none' }))
}

const sleep = ms => new Promise(done => setTimeout(done, ms))

/**
 * Hand text to the real Hermes composer — never sends it.
 * This page owns the workspace pane, so the chat composer usually is not
 * mounted while it is open: use the chat that is already there, else open a
 * fresh chat draft through the app's own door (`host.newChat`).
 */
async function draftInHermes(text) {
  const composer = host.composer
  try {
    if (typeof host.navigate === 'function') host.navigate('/')
    await sleep(200)
    if (composer && typeof composer.insertText === 'function' && await composer.insertText(null, text, { mode: 'block' })) {
      if (typeof composer.focus === 'function') composer.focus(null)
      return true
    }
    if (typeof host.newChat === 'function') host.newChat()
    await sleep(260)
    if (composer && typeof composer.setDraft === 'function' && await composer.setDraft('new', text)) {
      if (typeof composer.focus === 'function') composer.focus('new')
      return true
    }
    if (composer && typeof composer.focus === 'function') composer.focus('new')
    return false
  } catch (e) {
    return false
  }
}

function Poster({ item }) {
  const q = useQuery({ queryKey: ['ideacut', 'poster', item.id, item.revision], queryFn: () => rpc('project', { project_id: item.id }), staleTime: Infinity, retry: false })
  const project = q.data?.project
  const first = useMemo(() => project ? { ...project, scenes: [{ ...project.scenes[0], transition: 'none' }], progress: false, assets: {} } : null, [project])
  return h('div', { className: 'icx-poster' },
    first && h(Player, { project: first, assets: {}, stamp: 0, time: Math.min(2.6, first.scenes[0].duration - 0.6) }))
}

/* ------------------------------------------------------------------ */
function Studio({ ctx }) {
  const qc = useQueryClient()
  const [pid, setPid] = useState(null)
  useEffect(() => {
    if (document.querySelector('style[data-icx]')) return
    const s = document.createElement('style'); s.setAttribute('data-icx', ''); s.textContent = PAGE_CSS
    document.head.appendChild(s)
  }, [])
  useEffect(() => {
    const off = host.onEvent ? host.onEvent('plugin.ideacut.changed', () => qc.invalidateQueries({ queryKey: ['ideacut'] })) : null
    return () => { if (typeof off === 'function') off() }
  }, [])
  const notify = useCallback((message, kind = 'info') => host.notify({ kind, message }), [])
  const info = useQuery({ queryKey: ['ideacut', 'info'], queryFn: () => rpc('info'), staleTime: 60000, retry: false })
  const list = useQuery({ queryKey: ['ideacut', 'projects'], queryFn: () => rpc('projects'), refetchInterval: 4000, enabled: !pid })
  const open = useQuery({ queryKey: ['ideacut', 'project', pid], queryFn: () => rpc('project', { project_id: pid }), enabled: !!pid, refetchInterval: 1500, retry: false })
  useEffect(() => { if (pid && open.isError) { setPid(null); notify('That video no longer exists.', 'warning') } }, [pid, open.isError])
  if (pid && open.data) return h('div', { className: 'icx' }, h(Editor, { ctx, data: open.data, qc, notify, onBack: () => { setPid(null); qc.invalidateQueries({ queryKey: ['ideacut', 'projects'] }) } }))
  return h('div', { className: 'icx' }, h(Home, { ctx, info: info.data, loadError: info.isError || list.isError, items: list.data || [], loading: list.isLoading, onOpen: setPid, notify }))
}

function Home({ ctx, info, loadError, items, loading, onOpen, notify }) {
  // Creating a video is a conversation: the page never collects a prompt of
  // its own, it opens the real Hermes chat and leaves the composer focused.
  const create = async () => {
    try {
      if (typeof host.newChat === 'function') host.newChat()
      await sleep(240)
      if (host.composer && typeof host.composer.focus === 'function') host.composer.focus('new')
      notify('Hermes Chat is open — describe the video you want.')
    } catch (e) {
      notify('Open Hermes Chat and describe the video you want.', 'warning')
    }
  }
  const count = items.length
  const warn = loadError || (info?.problems || []).length > 0
  return h('div', { className: 'icx-home' },
    h('header', { className: 'icx-bar' },
      h('div', { className: 'icx-brand' },
        h(Mark),
        h('div', { className: 'icx-word' }, 'IDEA CUT', h('small', null, 'Video studio · Hermes'))),
      h('span', { className: 'sp' }),
      h(Btn, { v: 'primary', onClick: create, title: 'Describe a video in Hermes Chat' }, h(Icon, { name: 'spark' }), 'Create with Hermes')),
    warn && h('div', { className: 'icx-warns' },
      loadError && h('div', { className: 'icx-warn' }, 'IDEA CUT’s agent half is not running. Enable the ideacut plugin for this profile (Capabilities → Plugins) and restart the gateway.'),
      (info?.problems || []).map((p, i) => h('div', { key: p, className: 'icx-warn', style: i || loadError ? { marginTop: 8 } : null }, p))),
    count > 0 && h('div', { className: 'icx-sect' },
      h('h2', null, 'Videos'),
      h('span', null, `${count} ${count === 1 ? 'project' : 'projects'} · newest first`)),
    h('div', { className: 'icx-grid' }, items.map(item => h('button', {
      key: item.id, type: 'button', className: 'icx-card', onClick: () => onOpen(item.id), title: `Open “${item.title}”`
    },
      h(Poster, { item }),
      h('b', null, item.title || 'Untitled'),
      h('div', { className: 'icx-meta' },
        h('span', null, `${item.scenes} ${item.scenes === 1 ? 'scene' : 'scenes'}`), h('u'),
        h('span', null, fmt(item.seconds || 0)), h('u'),
        h('span', null, item.ratio),
        h('span', { className: 'icx-state', 'data-s': item.status || 'draft', title: 'Project status' },
          h('i'), STATUS_NAME[item.status] || 'Draft'))))),
    !loading && !count && !loadError && h('div', { className: 'icx-empty' },
      h(Mark),
      h('b', null, 'No videos yet'),
      h('p', null, 'Ask Hermes what the video should show. It writes the storyboard, the project appears here, and you cut it.'),
      h(Btn, { v: 'primary', onClick: create }, h(Icon, { name: 'spark' }), 'Create with Hermes')))
}

/* ------------------------------------------------------------------ */
function Editor({ ctx, data, qc, notify, onBack }) {
  const project = data.project
  const { map: assets, stamp } = useAssets(project)
  const total = IdeaCut.duration(project), starts = IdeaCut.starts(project)
  const [time, setTime] = useState(() => IdeaCut.posterTime(project, 0))
  const [playing, setPlaying] = useState(false)
  const [sel, setSel] = useState(project.scenes[0].id)
  const [tab, setTab] = useState('scene')
  const [busy, setBusy] = useState(false)
  const [exportOpen, setExportOpen] = useState(false)
  const [job, setJob] = useState(null)
  const scene = project.scenes.find(s => s.id === sel) || project.scenes[0]
  const index = project.scenes.indexOf(scene)

  // playback clock
  useEffect(() => {
    if (!playing) return
    let raf = 0, last = performance.now()
    const tick = now => {
      const dt = (now - last) / 1000; last = now
      setTime(t => { const n = t + dt; if (n >= total) { setPlaying(false); return total - 0.001 } return n })
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [playing, total])
  useEffect(() => { if (time > total) setTime(Math.max(0, total - 0.001)) }, [total])
  // follow the playhead in the scene list while playing
  useEffect(() => { if (playing) { const at = IdeaCut.sceneAt(project, time).index; if (project.scenes[at] && project.scenes[at].id !== sel) setSel(project.scenes[at].id) } }, [time, playing])

  const apply = async (params, ok) => {
    setBusy(true)
    try {
      const r = await rpc('edit', { project_id: project.id, ...params })
      qc.setQueryData(['ideacut', 'project', project.id], { project: r.project, history: r.history })
      if (r.warnings && r.warnings.length) notify(r.warnings[0], 'warning'); else if (ok) notify(ok)
      return r.project
    } catch (e) { notify(errorText(e), 'error'); return null } finally { setBusy(false) }
  }
  const edit = (ops, ok) => apply({ ops }, ok)
  const update = (fields, id = scene.id) => edit([{ op: 'update', scene: id, fields }])
  const jump = sc => { setSel(sc.id); setPlaying(false); setTime(IdeaCut.posterTime(project, project.scenes.indexOf(sc))); setTab('scene') }
  const addScene = async type => {
    const made = await edit([{ op: 'add', scene: BLANK[type], at: index + 2 }])
    if (made) { const sc = made.scenes[index + 1]; setSel(sc.id); setTime(IdeaCut.starts(made)[index + 1] + Math.min(2, sc.duration * 0.6)) }
  }
  const addShowcase = async () => {
    const path = await ctx.os.pickOpenPath({ title: 'Choose a screenshot or picture', filters: IMAGE_FILTERS })
    if (!path) return
    const made = await edit([{ op: 'add', scene: { type: 'showcase', image: path, headline: 'Show this' }, at: index + 2 }])
    if (made) setSel(made.scenes[index + 1].id)
  }
  const pickImage = async key => {
    const path = await ctx.os.pickOpenPath({ title: 'Choose a screenshot or picture', filters: IMAGE_FILTERS })
    if (path) update({ [key]: path })
  }
  const pickClip = async () => {
    const path = await ctx.os.pickOpenPath({ title: 'Choose a screen recording or video clip', filters: CLIP_FILTERS })
    if (path) update({ clip: path })
  }
  const addScreen = async () => {
    const path = await ctx.os.pickOpenPath({ title: 'Choose a screen recording or video clip', filters: CLIP_FILTERS })
    if (!path) return
    const made = await edit([{ op: 'add', scene: { type: 'screen', clip: path, headline: 'Screen recording' }, at: index + 2 }])
    if (made) { const sc = made.scenes[index + 1]; setSel(sc.id); setTime(IdeaCut.starts(made)[index + 1]) }
  }
  const addBroll = async () => {
    const path = await ctx.os.pickOpenPath({ title: 'Choose a B-roll video or image', filters: MEDIA_FILTERS })
    if (!path) return
    const isVid = /\.(mp4|webm|mov|m4v|mkv)$/i.test(path)
    const made = await edit([{ op: 'add', scene: { type: 'broll', [isVid ? 'clip' : 'image']: path, motion: 'ken-burns' }, at: index + 2 }])
    if (made) { const sc = made.scenes[index + 1]; setSel(sc.id); setTime(IdeaCut.starts(made)[index + 1]) }
  }
  const pickPanelMedia = async (side, kind) => {
    const path = await ctx.os.pickOpenPath({ title: kind === 'clip' ? 'Choose panel video clip' : 'Choose panel image', filters: kind === 'clip' ? CLIP_FILTERS : IMAGE_FILTERS })
    if (!path) return
    const next = { ...(scene[side] || {}), [kind]: path }
    if (kind === 'clip') delete next.image; else delete next.clip
    update({ [side]: next })
  }
  const setCrop = (key, raw) => {
    if (raw !== '' && (!Number.isFinite(Number(raw)) || Number(raw) < 0 || Number(raw) > 1)) return
    const crop = { x: 0, y: 0, w: 1, h: 1, ...(scene.crop || {}) }
    if (raw === '') crop[key] = key === 'w' || key === 'h' ? 1 : 0; else crop[key] = Number(raw)
    update({ crop: Object.keys(crop).length ? crop : null })
  }
  const setTrim = (key, raw) => {
    if (raw !== '' && (!Number.isFinite(Number(raw)) || Number(raw) < 0)) return
    const trim = { ...(scene.trim || {}) }
    if (raw === '') delete trim[key]; else trim[key] = Number(raw)
    update({ trim: Object.keys(trim).length ? trim : null })
  }
  const setSpeed = raw => {
    const n = Number(raw)
    if (raw !== '' && Number.isFinite(n) && n >= 0.25 && n <= 4) update({ speed: n })
    else if (raw === '') update({ speed: null })
  }
  const remove = async () => { const next = project.scenes[index + 1] || project.scenes[index - 1]; const made = await edit([{ op: 'remove', scene: scene.id }]); if (made && next) setSel(next.id) }
  const duplicate = () => { const copy = { ...scene }; delete copy.id; edit([{ op: 'add', scene: copy, at: index + 2 }]) }
  // The editor never asks for a change on its own surface: it hands the exact
  // project, revision and scene to the one Hermes composer, unsent.
  const editWithHermes = async () => {
    const text = `Edit my IDEA CUT video “${project.title}” (project ${project.id}, revision ${project.revision}), scene ${index + 1} — ${plain(sceneLabel(scene)).slice(0, 90)}:\n\n`
    if (await draftInHermes(text)) notify('Added to Hermes Chat — finish the sentence and send it.')
    else if (await ctx.os.writeClipboard(text)) notify('Copied. Paste it into Hermes Chat and say what to change.', 'warning')
    else notify('Open Hermes Chat and say what to change.', 'warning')
  }

  // export
  const status = useQuery({ queryKey: ['ideacut', 'job', job], queryFn: () => rpc('job', { job }), enabled: !!job, refetchInterval: q => (q.state.data && q.state.data.state !== 'running' ? false : 800), retry: false })
  const run = status.data
  useEffect(() => { if (run && run.state === 'done') notify('Video exported.'); if (run && run.state === 'error') notify(run.error, 'error') }, [run && run.state])
  const startExport = async quality => {
    try { const r = await rpc('export', { project_id: project.id, quality }); setJob(r.job) } catch (e) { notify(errorText(e), 'error') }
  }

  const fields = FIELDS[scene.type] || []
  return h(Fragment, null,
    h('div', { className: 'icx-top' },
      h(Btn, { onClick: onBack, title: 'Back to the video gallery' }, h(Icon, { name: 'back' }), 'Library'),
      h(Commit, { value: project.title, 'aria-label': 'Video title', onCommit: v => v.trim() && edit([{ op: 'set', fields: { title: v } }]) }),
      h('small', null, `${project.scenes.length} scenes · ${fmt(total)}`),
      h('span', { className: 'sp' }),
      h(Btn, { sq: true, v: 'ghost', disabled: busy || !data.history.undo, onClick: () => apply({ action: 'undo' }), title: 'Undo', 'aria-label': 'Undo' }, h(Icon, { name: 'undo' })),
      h(Btn, { sq: true, v: 'ghost', disabled: busy || !data.history.redo, onClick: () => apply({ action: 'redo' }), title: 'Redo', 'aria-label': 'Redo' }, h(Icon, { name: 'redo' })),
      h(Btn, { onClick: editWithHermes, title: 'Continue this video in Hermes Chat' }, h(Icon, { name: 'chat' }), 'Edit with Hermes'),
      h(Btn, { v: 'primary', onClick: () => setExportOpen(o => !o) }, h(Icon, { name: 'export' }), 'Export'),
      exportOpen && h(ExportPop, { ctx, run, onStart: startExport, onClose: () => setExportOpen(false), voice: project.voice && project.voice.enabled })),
    h('div', { className: 'icx-work' },
      h('div', { className: 'icx-list' },
        project.scenes.map((sc, i) => h('button', { key: sc.id, type: 'button', className: 'icx-row', 'aria-current': sc.id === scene.id, onClick: () => jump(sc) },
          h('i', null, i + 1), h('b', null, plain(sceneLabel(sc))), h('span', null, `${TYPE_LABEL[sc.type]} · ${sc.duration}s`))),
        h('div', { className: 'icx-add' },
          h('span', { className: 'icx-lbl', style: { width: '100%' } }, 'Add a scene after this one'),
          h('button', { type: 'button', className: 'icx-chip', disabled: busy, onClick: addShowcase }, 'Screenshot…'),
          h('button', { type: 'button', className: 'icx-chip', disabled: busy, onClick: addScreen }, 'Screen recording…'),
          h('button', { type: 'button', className: 'icx-chip', disabled: busy, onClick: addBroll }, 'B-roll…'),
          Object.keys(BLANK).map(type => h('button', { key: type, type: 'button', className: 'icx-chip', disabled: busy, onClick: () => addScene(type) }, TYPE_LABEL[type])))),
      h('div', { className: 'icx-mid' },
        h('div', { className: 'icx-stage' }, h(Player, { project, assets, stamp, time })),
        h('div', { className: 'icx-transport' },
          h(Btn, { sq: true, v: 'primary', onClick: () => { if (!playing && time >= total - 0.05) setTime(0); setPlaying(p => !p) }, 'aria-label': playing ? 'Pause' : 'Play' }, h(Icon, { name: playing ? 'pause' : 'play', fill: true })),
          h('input', { type: 'range', min: 0, max: total, step: 0.01, value: time, 'aria-label': 'Position', onChange: e => { setPlaying(false); const t = +e.target.value; setTime(t); const at = IdeaCut.sceneAt(project, t).index; setSel(project.scenes[at].id) } }),
          h('code', null, `${fmt(time)} / ${fmt(total)}`))),
      h('div', { className: 'icx-side' },
        h('div', { className: 'icx-tabs', role: 'tablist' },
          h('button', { type: 'button', role: 'tab', 'aria-selected': tab === 'scene', onClick: () => setTab('scene') }, `Scene ${index + 1}`),
          h('button', { type: 'button', role: 'tab', 'aria-selected': tab === 'style', onClick: () => setTab('style') }, 'Look & sound')),
        tab === 'scene'
          ? h(SceneForm, { key: scene.id, project, scene, index, fields, assets, busy, update, pickImage, pickClip, pickPanelMedia, setTrim, setSpeed, setCrop, edit, remove, duplicate })
          : h(StyleForm, { ctx, project, edit, busy }))))
}

function SceneForm({ project, scene, index, fields, assets, busy, update, pickImage, pickClip, pickPanelMedia, setTrim, setSpeed, setCrop, edit, remove, duplicate }) {
  const count = project.scenes.length
  return h(Fragment, null,
    fields.map(([key, label, kind, options]) => {
      if (kind === 'image') return h(Field, { key, label },
        h('div', { className: 'icx-thumb', style: { backgroundImage: assets[scene[key]] ? `url(${assets[scene[key]]})` : 'none' } }),
        h(Btn, { disabled: busy, onClick: e => { e.preventDefault(); pickImage(key) } }, 'Replace picture…'))
      if (kind === 'clip') return h(Field, { key, label },
        h('p', { className: 'icx-hint', style: { marginBottom: 7, overflowWrap: 'anywhere' } }, scene.clip || 'No clip selected'),
        h(Btn, { disabled: busy, onClick: e => { e.preventDefault(); pickClip() } }, scene.clip ? 'Replace clip…' : 'Choose clip…'))
      if (kind === 'trim') return h(Fragment, { key },
        h('div', { className: 'icx-two' },
          h(Field, { label: 'Start (seconds)' }, h(Commit, { value: scene.trim?.start == null ? '' : String(scene.trim.start), type: 'number', min: 0, step: 0.1, placeholder: '0', disabled: busy, onCommit: v => setTrim('start', v) })),
          h(Field, { label: 'End (seconds)' }, h(Commit, { value: scene.trim?.end == null ? '' : String(scene.trim.end), type: 'number', min: 0.5, step: 0.1, placeholder: 'Clip end', disabled: busy, onCommit: v => setTrim('end', v) }))))
      if (kind === 'number') return h(Field, { key, label }, h(Commit, { value: scene.speed == null ? '1' : String(scene.speed), type: 'number', min: 0.25, max: 4, step: 0.05, disabled: busy, onCommit: setSpeed }))
      if (kind === 'crop') return h(Fragment, { key },
        h('div', { className: 'icx-sec', style: { marginTop: 4 } }, label + ' · fractions 0–1'),
        h('div', { className: 'icx-two' }, ['x', 'y', 'w', 'h'].map(k => h(Field, { key: k, label: ({ x: 'Left', y: 'Top', w: 'Width', h: 'Height' })[k] },
          h(Commit, { value: scene.crop?.[k] == null ? '' : String(scene.crop[k]), type: 'number', min: 0, max: 1, step: 0.01, placeholder: k === 'w' || k === 'h' ? '1' : '0', disabled: busy, onCommit: v => setCrop(k, v) })))))
      if (kind === 'zoom') return h(Fragment, { key },
        h(Field, { label: 'Camera zoom' }, h('select', { className: 'icx-sel', value: scene.zoom == null ? 'auto' : String(scene.zoom), disabled: busy, onChange: e => {
          const v = e.target.value
          update({ zoom: v === 'auto' ? null : v === 'off' ? 'off' : Number(v) })
        } }, h('option', { value: 'auto' }, 'Automatic'), h('option', { value: 'off' }, 'Off'),
          [1, 1.25, 1.5, 1.75, 2, 2.5, 3].map(n => h('option', { key: n, value: String(n) }, `${n}×`)))))
      if (kind === 'pick') return h(Field, { key, label }, h('select', { className: 'icx-sel', value: scene[key] || '', disabled: busy, onChange: e => update({ [key]: e.target.value || null }) },
        h('option', { value: '' }, 'Automatic'), options.map(o => h('option', { key: o, value: o }, o[0].toUpperCase() + o.slice(1)))))
      if (kind === 'items') return h(Items, { key, label, keys: options, items: scene.items || [], busy, onChange: items => update({ items }) })
      if (kind === 'panel') {
        const p = scene[key] || {}
        const setP = patch => update({ [key]: { ...p, ...patch } })
        return h('div', { key, className: 'icx-item' },
          h('span', { className: 'icx-lbl', style: { marginBottom: 2 } }, label),
          h(Commit, { value: p.label, placeholder: 'Badge label (e.g. Before)', disabled: busy, onCommit: v => setP({ label: v.trim() || undefined }) }),
          h(Commit, { value: p.title, placeholder: 'Panel title', disabled: busy, onCommit: v => setP({ title: v.trim() || undefined }) }),
          h(Commit, { value: p.text, area: true, rows: 2, placeholder: 'Supporting line', disabled: busy, onCommit: v => setP({ text: v.trim() || undefined }) }),
          h('div', { style: { display: 'flex', gap: 6 } },
            h(Btn, { disabled: busy, onClick: e => { e.preventDefault(); pickPanelMedia(key, 'image') } }, p.image ? 'Replace image…' : 'Image…'),
            h(Btn, { disabled: busy, onClick: e => { e.preventDefault(); pickPanelMedia(key, 'clip') } }, p.clip ? 'Replace clip…' : 'Clip…')))
      }
      return h(Field, { key, label }, h(Commit, { value: scene[key], area: kind === 'area', code: kind === 'code', rows: kind === 'area' ? 2 : undefined, disabled: busy, onCommit: v => update({ [key]: v.trim() ? v : null }) }))
    }),
    scene.type !== 'code' && fields.some(f => f[0] === 'headline') && h('p', { className: 'icx-hint', style: { marginTop: -4 } }, 'Tip: wrap a word in *asterisks* to colour it.'),
    h('div', { className: 'icx-sec' }, 'Timing'),
    h('div', { className: 'icx-two' },
      h(Field, { label: scene.duration_auto ? 'Length (automatic)' : 'Length (seconds)' }, h(Commit, { value: String(scene.duration), type: 'number', min: 1.5, max: 30, step: 0.5, disabled: busy, onCommit: v => { const n = parseFloat(v); if (isFinite(n)) update({ duration: n }) } })),
      index > 0 ? h(Field, { label: 'Transition in' }, h('select', { className: 'icx-sel', value: scene.transition, disabled: busy, onChange: e => update({ transition: e.target.value }) }, IdeaCut.TRANSITIONS.map(t => h('option', { key: t, value: t }, t[0].toUpperCase() + t.slice(1))))) : h('span')),
    !scene.duration_auto && h(Btn, { v: 'ghost', disabled: busy, onClick: () => update({ duration: 'auto' }) }, 'Time it automatically'),
    h(DesignForm, { scene, update, busy }),
    h('div', { className: 'icx-sec' }, 'Voice-over line'),
    h(Commit, { value: scene.narration, area: true, rows: 2, placeholder: 'One sentence spoken over this scene (optional)', disabled: busy, onCommit: v => update({ narration: v.trim() ? v : null }) }),
    h('div', { className: 'icx-sec' }, 'Scene'),
    h('div', { style: { display: 'flex', gap: 6, flexWrap: 'wrap' } },
      h(Btn, { sq: true, disabled: busy || index === 0, title: 'Move earlier', 'aria-label': 'Move earlier', onClick: () => edit([{ op: 'move', scene: scene.id, to: index }]) }, h(Icon, { name: 'up' })),
      h(Btn, { sq: true, disabled: busy || index === count - 1, title: 'Move later', 'aria-label': 'Move later', onClick: () => edit([{ op: 'move', scene: scene.id, to: index + 2 }]) }, h(Icon, { name: 'down' })),
      h(Btn, { disabled: busy, onClick: duplicate }, h(Icon, { name: 'copy' }), 'Duplicate'),
      h(Btn, { disabled: busy || count === 1, onClick: remove }, h(Icon, { name: 'trash' }), 'Delete')))
}

/* Per-scene art direction. The player owns the layout; these are the knobs that
 * let one scene look different from the next without a new template. */
const MOTION_LABEL = { auto: 'Automatic', rise: 'Rise', fade: 'Fade in', zoom: 'Settle', drift: 'Drift', still: 'No entrance' }
function DesignForm({ scene, update, busy }) {
  const d = scene.design || {}
  const set = (key, value) => {
    const next = { ...d, [key]: value }
    if (value == null) delete next[key]
    update({ design: Object.keys(next).length ? next : null })
  }
  const slider = (key, label, min, max, step, value, fmt = v => v) => h(Field, { label: `${label} ${fmt(value)}` },
    h('input', {
      type: 'range', min, max, step, defaultValue: value, disabled: busy, 'aria-label': label,
      style: { width: '100%', accentColor: 'var(--acc)', marginTop: 10 },
      onMouseUp: e => set(key, +e.target.value), onKeyUp: e => set(key, +e.target.value)
    }))
  const scale = d.scale ?? 1
  return h(Fragment, null,
    h('div', { className: 'icx-sec' }, 'Composition'),
    h('div', { className: 'icx-two' },
      slider('x', 'Move across', -30, 30, 1, Math.round((d.x || 0) * 100), v => `${v}%`),
      slider('y', 'Move down', -30, 30, 1, Math.round((d.y || 0) * 100), v => `${v}%`)),
    h('div', { className: 'icx-two' },
      slider('scale', 'Size', 70, 150, 1, Math.round(scale * 100), v => `${v}%`),
      slider('rotate', 'Tilt', -8, 8, 0.5, d.rotate || 0, v => `${v}°`)),
    h('div', { className: 'icx-two' },
      h(Field, { label: 'Entrance' }, h('select', { className: 'icx-sel', value: d.motion || 'auto', disabled: busy, onChange: e => set('motion', e.target.value === 'auto' ? null : e.target.value) },
        Object.entries(MOTION_LABEL).map(([k, name]) => h('option', { key: k, value: k }, name)))),
      h(Field, { label: 'Easing' }, h('select', { className: 'icx-sel', value: d.easing || 'smooth', disabled: busy, onChange: e => set('easing', e.target.value === 'smooth' ? null : e.target.value) },
        h('option', { value: 'smooth' }, 'Smooth'), h('option', { value: 'snappy' }, 'Snappy'), h('option', { value: 'linear' }, 'Linear')))),
    h(Field, { label: 'Scene colour' },
      h('div', { style: { display: 'flex', gap: 6 } },
        h('input', { type: 'color', value: d.accent || IdeaCut.palette({ theme: scene.theme, accent: scene.accent }).accent, disabled: busy, 'aria-label': 'Scene colour',
          style: { width: 36, height: 32, padding: 0, border: 0, background: 'none' }, onChange: e => { e.target.dataset.v = e.target.value }, onBlur: e => e.target.dataset.v && set('accent', e.target.dataset.v) }),
        d.accent && h(Btn, { v: 'ghost', disabled: busy, onClick: () => set('accent', null) }, 'Reset'))),
    (d.x || d.y || d.scale || d.rotate || d.motion || d.accent) && h(Btn, { v: 'ghost', disabled: busy, onClick: () => update({ design: null }) }, 'Reset composition'))
}

function Items({ label, keys, items, busy, onChange }) {
  const set = (i, key, value) => onChange(items.map((it, n) => (n === i ? { ...it, [key]: value } : it)))
  return h('div', { className: 'icx-f' }, h('span', { className: 'icx-lbl' }, label),
    items.map((it, i) => h('div', { key: i, className: 'icx-item' },
      items.length > 1 && h('button', { type: 'button', className: 'x', 'aria-label': 'Remove', disabled: busy, onClick: () => onChange(items.filter((_, n) => n !== i)) }, '×'),
      keys.map(k => h(Commit, { key: k, value: it[k], placeholder: k[0].toUpperCase() + k.slice(1), disabled: busy, onCommit: v => set(i, k, v), style: k === keys[0] ? { fontWeight: 600, width: 'calc(100% - 22px)' } : null })))),
    items.length < 6 && h(Btn, { v: 'ghost', disabled: busy, onClick: () => onChange([...items, { [keys[0]]: keys[0] === 'value' ? '100' : 'New item', ...(keys[0] === 'value' ? { label: 'Label' } : {}) }]) }, h(Icon, { name: 'plus' }), 'Add'))
}

function StyleForm({ ctx, project, edit, busy }) {
  const set = fields => edit([{ op: 'set', fields }])
  const music = project.music || { style: 'ambient', volume: 0.5 }
  const voice = project.voice || { enabled: false }
  const capStyle = IdeaCut.captionStyle(project)
  const pickMusic = async () => {
    const path = await ctx.os.pickOpenPath({ title: 'Choose a music file', filters: [{ name: 'Audio', extensions: ['mp3', 'wav', 'm4a', 'aac', 'ogg', 'flac'] }] })
    if (path) set({ music: { style: 'file', file: path, volume: music.volume } })
  }
  const setVoicePreset = val => {
    if (!val) {
      const next = { ...voice }; delete next.preset
      set({ voice: next })
      return
    }
    const found = VOICE_PRESET_OPTIONS.find(([id]) => id === val)
    const patch = { voice: { ...voice, enabled: true, preset: val } }
    if (found && found[2]) patch.language = found[2]
    set(patch)
  }
  return h(Fragment, null,
    h('div', { className: 'icx-sec' }, 'Theme'),
    h('div', { className: 'icx-swatches' }, THEME_NAMES.map(name => { const t = IdeaCut.THEMES[name]; return h('button', { key: name, type: 'button', className: 'icx-sw', 'aria-pressed': project.theme === name, disabled: busy, style: { background: t.bg, color: t.text }, onClick: () => set({ theme: name }) }, h('u', { style: { background: `linear-gradient(135deg,${t.accent},${t.accent2})` } }), h('em', null, name)) })),
    h('div', { className: 'icx-two', style: { marginTop: 14 } },
      h(Field, { label: 'Brand colour' }, h('div', { style: { display: 'flex', gap: 6 } },
        h('input', { type: 'color', value: project.accent || IdeaCut.palette(project).accent, disabled: busy, 'aria-label': 'Brand colour', style: { width: 36, height: 32, padding: 0, border: 0, background: 'none' }, onChange: e => { e.target.dataset.v = e.target.value }, onBlur: e => e.target.dataset.v && set({ accent: e.target.dataset.v }) }),
        project.accent && h(Btn, { v: 'ghost', disabled: busy, onClick: () => set({ accent: null }) }, 'Reset'))),
      h(Field, { label: 'Format' }, h('select', { className: 'icx-sel', value: project.ratio, disabled: busy, onChange: e => set({ ratio: e.target.value }) }, RATIOS.map(([r, n]) => h('option', { key: r, value: r }, `${n} ${r}`))))),
    h(Field, { label: 'Name in the corner' }, h(Commit, { value: project.brand, placeholder: 'Product or company name', disabled: busy, onCommit: v => set({ brand: v.trim() || null }) })),
    h('label', { className: 'icx-check' }, h('input', { type: 'checkbox', checked: project.progress !== false, disabled: busy, onChange: e => set({ progress: e.target.checked }) }), 'Progress line at the bottom'),
    h('div', { className: 'icx-sec' }, 'Music & SFX'),
    h(Field, { label: 'Music mood / catalog' }, h('select', { className: 'icx-sel', value: music.style, disabled: busy, 'aria-label': 'Music mood', onChange: e => (e.target.value === 'file' ? pickMusic() : set({ music: { style: e.target.value, volume: music.volume } })) },
      h('optgroup', { label: 'Mood catalog' }, MUSIC_OPTIONS.map(([id, label]) => h('option', { key: id, value: id }, label))),
      h('optgroup', { label: 'Classic beds' },
        h('option', { value: 'ambient' }, 'Ambient · 84 BPM'),
        h('option', { value: 'pulse' }, 'Pulse · 104 BPM')),
      h('optgroup', { label: 'Custom' },
        h('option', { value: 'file' }, music.style === 'file' ? 'Your file' : 'Your own file…'),
        h('option', { value: 'none' }, 'No music')))),
    music.style !== 'none' && h(Field, { label: `Volume ${Math.round(music.volume * 100)}%` }, h('input', { type: 'range', min: 0, max: 1, step: 0.05, defaultValue: music.volume, disabled: busy, style: { width: '100%', accentColor: 'var(--acc)', marginTop: 10 }, onMouseUp: e => set({ music: { ...music, volume: +e.target.value } }), onKeyUp: e => set({ music: { ...music, volume: +e.target.value } }) })),
    h('label', { className: 'icx-check' }, h('input', { type: 'checkbox', checked: !!project.sfx, disabled: busy, onChange: e => set({ sfx: e.target.checked }) }), 'Automatic SFX (whoosh, click, ding)'),
    h('div', { className: 'icx-sec' }, 'Voice-over & captions'),
    h('div', { className: 'icx-two' },
      h(Field, { label: 'Voice preset' }, h('select', { className: 'icx-sel', value: voice.preset || '', disabled: busy, 'aria-label': 'Voice preset', onChange: e => setVoicePreset(e.target.value) },
        h('option', { value: '' }, 'Auto (language)'),
        h('optgroup', { label: 'Bahasa Indonesia' }, VOICE_PRESET_OPTIONS.filter(v => v[2] === 'id').map(([id, label]) => h('option', { key: id, value: id }, label))),
        h('optgroup', { label: 'English' }, VOICE_PRESET_OPTIONS.filter(v => v[2] === 'en').map(([id, label]) => h('option', { key: id, value: id }, label))))),
      h(Field, { label: 'Language' }, h('select', { className: 'icx-sel', value: project.language || '', disabled: busy, 'aria-label': 'Voice language', onChange: e => set({ language: e.target.value || null }) },
        h('option', { value: '' }, 'Auto'), h('option', { value: 'en' }, 'English'), h('option', { value: 'id' }, 'Bahasa Indonesia')))),
    h('label', { className: 'icx-check' }, h('input', { type: 'checkbox', checked: !!voice.enabled, disabled: busy, onChange: e => set({ voice: { ...voice, enabled: e.target.checked } }) }), 'Speak each scene’s voice-over line'),
    h(Field, { label: 'Caption style' }, h('select', { className: 'icx-sel', value: capStyle, disabled: busy, 'aria-label': 'Caption style', onChange: e => set({ captions: e.target.value }) },
      CAPTION_OPTIONS.map(([id, label]) => h('option', { key: id, value: id }, label)))),
    h('p', { className: 'icx-hint' }, 'Voice-over defaults to free Edge TTS (with word-level caption sync) and auto-ducks music during speech. Music and voice are heard in the exported MP4; captions preview live here.'))
}

function ExportPop({ ctx, run, onStart, onClose, voice }) {
  const [quality, setQuality] = useState('1080p')
  const running = run && run.state === 'running', done = run && run.state === 'done' ? run.result : null
  return h('div', { className: 'icx-pop', role: 'dialog', 'aria-label': 'Export video' },
    h('h3', null, 'Export MP4'),
    h('div', { style: { display: 'flex', gap: 6, marginBottom: 10 } }, ['720p', '1080p', '4k'].map(q => h('button', { key: q, type: 'button', className: 'icx-chip', 'aria-pressed': quality === q, disabled: running, onClick: () => setQuality(q) }, q === '4k' ? '4K' : q))),
    h('p', { className: 'icx-hint' }, quality === '4k' ? '4K takes several times longer to render.' : 'Rendering takes about as long as the video itself.', voice ? ' Voice-over lines are sent to your text-to-speech provider.' : ''),
    running && h(Fragment, null, h('div', { className: 'icx-prog' }, h('i', { style: { width: `${Math.round((run.progress || 0) * 100)}%` } })), h('p', { className: 'icx-hint' }, run.message)),
    run && run.state === 'error' && h('p', { className: 'icx-hint', style: { color: '#e5484d', marginTop: 8 } }, run.error),
    done && h('p', { className: 'icx-hint', style: { marginTop: 8 } }, `Saved ${done.width}×${done.height}, ${fmt(done.duration)}, ${(done.bytes / 1048576).toFixed(1)} MB${done.audio ? ', with sound' : ''}.`),
    h('div', { style: { display: 'flex', gap: 6, marginTop: 12 } },
      h(Btn, { v: 'primary', disabled: running, onClick: () => onStart(quality) }, running ? 'Rendering…' : done ? 'Export again' : 'Export'),
      done && h(Btn, { onClick: () => ctx.os.revealPath(done.path) }, h(Icon, { name: 'folder' }), 'Show file'),
      h('span', { style: { flex: 1 } }), h(Btn, { v: 'ghost', onClick: onClose }, 'Close')))
}

export const internals = { FIELDS, BLANK, TYPE_LABEL, MUSIC_OPTIONS, VOICE_PRESET_OPTIONS, CAPTION_OPTIONS, fmt, sceneLabel, IdeaCut }

const registrations = new WeakSet()
export default {
  id: 'ideacut', name: 'IDEA CUT',
  register(ctx) {
    if (registrations.has(ctx)) return
    registrations.add(ctx)
    const dispose = ctx.registerMany([
      { id: 'studio', area: ROUTES_AREA, data: { path: '/ideacut' }, render: () => h(Studio, { ctx }) },
      { id: 'nav', area: SIDEBAR_NAV_AREA, data: { path: '/ideacut', label: 'IDEA CUT', codicon: 'play-circle' } }
    ])
    ctx.onDispose(() => {
      dispose(); registrations.delete(ctx)
      if (typeof document !== 'undefined') document.querySelectorAll('style[data-icx],style[data-icp]').forEach(n => n.remove())
    })
  }
}
