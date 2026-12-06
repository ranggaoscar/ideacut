/*
 * IDEA CUT player — the one renderer.
 *
 * mount(container, project, {assets}) builds the whole video as DOM and returns
 * seek(seconds). Nothing animates by itself: every frame is a pure function of
 * time, so the live preview in Hermes Desktop and the frame-by-frame MP4 export
 * (headless Chromium) show exactly the same pixels.
 *
 * A project is a list of typed scenes (title, showcase, features, ...). Layout,
 * typography, camera and easing live here, so whoever writes the storyboard only
 * chooses a scene type and its words.
 */
const IdeaCut = (() => {
  const SIZES = { '16:9': [1920, 1080], '9:16': [1080, 1920], '1:1': [1080, 1080], '4:5': [1080, 1350] }
  const SANS = '"Inter","Segoe UI Variable Display","SF Pro Display",-apple-system,"Segoe UI",system-ui,sans-serif'
  const SERIF = '"Sitka Display","Sitka Heading","Iowan Old Style",Georgia,serif'
  const MONO = '"Cascadia Code","JetBrains Mono","SF Mono",Consolas,monospace'
  const THEMES = {
    midnight: { mode: 'dark', bg: '#070a14', surface: '#121829', text: '#f4f6ff', muted: '#9ba6c7', accent: '#6d8cff', accent2: '#b57bff', display: SANS },
    noir: { mode: 'dark', bg: '#0a0a0b', surface: '#17171a', text: '#fafafa', muted: '#a1a1a8', accent: '#f6d44a', accent2: '#ff8f3d', display: SANS },
    aurora: { mode: 'dark', bg: '#04110f', surface: '#0d211e', text: '#effcf8', muted: '#8fb5ac', accent: '#2fe6a8', accent2: '#38b6ff', display: SANS },
    ember: { mode: 'dark', bg: '#130806', surface: '#22120d', text: '#fff5ee', muted: '#cdab9b', accent: '#ff6a3d', accent2: '#ffb53b', display: SANS },
    paper: { mode: 'light', bg: '#f3efe6', surface: '#fffdf8', text: '#17150f', muted: '#6d6759', accent: '#dd4b25', accent2: '#b0761a', display: SERIF },
    cloud: { mode: 'light', bg: '#f4f6fb', surface: '#ffffff', text: '#0c1222', muted: '#5b6680', accent: '#2f5bff', accent2: '#8a3cff', display: SANS }
  }
  const TRANSITIONS = ['fade', 'slide', 'zoom', 'wipe', 'none']
  const CAPTION_STYLES = ['off', 'clean', 'bold-pop', 'karaoke']
  const MUSIC_MOODS = ['tech-launch', 'lofi-tutorial', 'hype-trend', 'cinematic', 'upbeat-short', 'minimal-corp']
  const VOICE_PRESETS = ['id-female-natural', 'id-male-casual', 'id-pro-narrator', 'id-energetic', 'en-founder', 'en-energetic', 'en-studio-female', 'en-casual-female']
  const ICONS = {
    sparkles: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7z',
    bolt: 'M13 2 4 14h7l-1 8 9-12h-7z', shield: 'M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6z',
    chart: 'M4 20V10M10 20V4M16 20v-7M22 20H2', clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2',
    heart: 'M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z', code: 'M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16',
    globe: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.500 5.6 12 3z',
    lock: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3', rocket: 'M12 15l-3-3c1-4 3.5-7.5 9-9-1.5 5.5-5 8-9 9zM9 12l-4 1 2-4M12 15l-1 4 4-2M6.5 17.5c-1 1-1.5 3-1.5 3s2-.5 3-1.5',
    check: 'M5 12.5l4.5 4.5L19 7.5', star: 'M12 3l2.7 5.6 6.1.8-4.5 4.3 1.1 6.1L12 16.9 6.6 19.8l1.1-6.1L3.2 9.4l6.1-.8z',
    users: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6M16 4.2a3.5 3.5 0 0 1 0 6.6M18 14.3c2.1.8 3.5 2.8 3.500 5.7',
    layers: 'M12 3l9 5-9 5-9-5zM3 12.5l9 5 9-5M3 16.5l9 5 9-5', wand: 'M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M18 6l-2.5 2.5M8.5 15.5L6 18',
    play: 'M7 4.5v15l12-7.5z', cursor: 'M5 3l14 8-6 1.5L10 19z', image: 'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4',
    mic: 'M12 15a3 3 0 0 0 3-3V7a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3zM6 11.5a6 6 0 0 0 12 0M12 17.5V21', search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4',
    chat: 'M4 5h16v11H9l-5 4z', dollar: 'M12 3v18M16.5 7.5c-.8-1.3-2.4-2-4.5-2-2.5 0-4.3 1.2-4.3 3.2 0 4.4 9 2 9 6.6 0 2-1.9 3.2-4.7 3.2-2.300 0-4-.8-4.9-2.3',
    phone: 'M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11 18h2', edit: 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4',
    download: 'M12 4v11M7 11l5 5 5-5M4 20h16', link: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.700l1-1'
  }

  /* ---------- math ---------- */
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v))
  const lerp = (a, b, p) => a + (b - a) * p
  const E = {
    linear: p => p,
    out: p => 1 - Math.pow(1 - p, 3),
    in: p => p * p * p,
    inOut: p => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    expo: p => (p >= 1 ? 1 : 1 - Math.pow(2, -10 * p)),
    back: p => 1 + 2.2 * Math.pow(p - 1, 3) + 1.2 * Math.pow(p - 1, 2)
  }
  const seg = (t, at, dur, ease = E.expo) => ease(clamp((t - at) / dur))
  const r3 = v => Math.round(v * 1000) / 1000

  /* ---------- timeline (pure; also used by tests and the editor) ---------- */
  const duration = p => p.scenes.reduce((s, sc) => s + sc.duration, 0)
  const starts = p => { let t = 0; return p.scenes.map(sc => { const s = t; t += sc.duration; return s }) }
  function sceneAt(p, t) {
    const st = starts(p)
    for (let i = p.scenes.length - 1; i >= 0; i--) if (t >= st[i] - 1e-9) return { index: i, local: t - st[i], start: st[i] }
    return { index: 0, local: 0, start: 0 }
  }
  const posterTime = (p, i) => starts(p)[i] + Math.min(p.scenes[i].duration * 0.62, Math.max(0, p.scenes[i].duration - 0.7))

  /* ---------- colour ---------- */
  function hexA(hex, a) {
    const n = parseInt(hex.slice(1), 16)
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`
  }
  function shiftHue(hex, deg) {
    const n = parseInt(hex.slice(1), 16); let r = ((n >> 16) & 255) / 255, g = ((n >> 8) & 255) / 255, b = (n & 255) / 255
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2; let h = 0, s = 0
    if (mx !== mn) {
      const d = mx - mn; s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn)
      h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h /= 6
    }
    h = (h + deg / 360 + 1) % 1
    const f = (p, q, t) => { t = (t + 1) % 1; return t < 1 / 6 ? p + (q - p) * 6 * t : t < 0.5 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p }
    const q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q
    const to = v => Math.round(v * 255).toString(16).padStart(2, '0')
    return '#' + to(f(p, q, h + 1 / 3)) + to(f(p, q, h)) + to(f(p, q, h - 1 / 3))
  }
  function palette(project) {
    const base = THEMES[project.theme] || THEMES.midnight
    const t = { ...base }
    if (/^#[0-9a-f]{6}$/i.test(project.accent || '')) { t.accent = project.accent.toLowerCase(); t.accent2 = shiftHue(t.accent, 38) }
    return t
  }

  /* ---------- dom helpers ---------- */
  function el(tag, cls, parent, text) {
    const n = document.createElement(tag)
    if (cls) n.className = cls
    if (text != null) n.textContent = text
    if (parent) parent.appendChild(n)
    return n
  }
  function svg(path, cls, parent, fill) {
    const n = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    n.setAttribute('viewBox', '0 0 24 24'); n.setAttribute('class', cls || '')
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path')
    p.setAttribute('d', path)
    if (fill) { p.setAttribute('fill', 'currentColor') } else {
      p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '1.8')
      p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-linejoin', 'round')
    }
    n.appendChild(p); if (parent) parent.appendChild(n)
    return n
  }
  /** Set transform/opacity in one place so every element animates the same way. */
  function put(node, o) {
    const s = node.style
    if (o.o != null) s.opacity = String(r3(clamp(o.o)))
    let tf = ''
    if (o.x || o.y) tf += `translate3d(${r3(o.x || 0)}px,${r3(o.y || 0)}px,0) `
    if (o.rx) tf += `rotateX(${r3(o.rx)}deg) `
    if (o.ry) tf += `rotateY(${r3(o.ry)}deg) `
    if (o.r) tf += `rotate(${r3(o.r)}deg) `
    if (o.s != null && o.s !== 1) tf += `scale(${r3(o.s)}) `
    s.transform = tf || 'none'
  }
  const rise = (node, t, at, y = 44, dur = 0.9) => { const p = seg(t, at, dur); put(node, { o: clamp((t - at) / (dur * 0.45)), y: (1 - p) * y }); return p }
  /** Words sit in clipping masks and slide up into place. *word* marks the accent colour. */
  function words(parent, text) {
    parent.textContent = ''
    const out = []
    String(text || '').split(/(\*[^*\n]+\*)/).forEach(chunk => {
      const accent = /^\*[^*]+\*$/.test(chunk)
      const body = accent ? chunk.slice(1, -1) : chunk
      body.split(/(\n)/).forEach(part => {
        if (part === '\n') { el('br', '', parent); return }
        part.split(/\s+/).filter(Boolean).forEach(word => {
          const mask = el('span', 'icp-w', parent)
          out.push(el('span', 'icp-wi' + (accent ? ' icp-acc' : ''), mask, word))
          parent.appendChild(document.createTextNode(' '))
        })
      })
    })
    return out
  }
  function reveal(list, t, at, step = 0.055, dur = 0.85) {
    for (let i = 0; i < list.length; i++) {
      const p = seg(t, at + i * step, dur)
      list[i].style.transform = `translate3d(0,${r3((1 - p) * 108)}%,0)`
    }
    return at + list.length * step + dur * 0.5
  }
  /** Largest font size (px) at which the node fits its box. Geometry stays where CSS put it. */
  function fit(node, max, min, maxH) {
    let lo = min, hi = max
    node.style.fontSize = hi + 'px'
    if (!node.offsetParent && !node.getClientRects().length) return hi
    if (node.scrollHeight <= maxH && node.scrollWidth <= node.clientWidth + 1) return hi
    for (let i = 0; i < 8; i++) {
      const mid = (lo + hi) / 2
      node.style.fontSize = mid + 'px'
      if (node.scrollHeight <= maxH && node.scrollWidth <= node.clientWidth + 1) lo = mid; else hi = mid
    }
    node.style.fontSize = Math.floor(lo) + 'px'
    return lo
  }

  let grainUrl = null
  function grain() {
    if (grainUrl) return grainUrl
    const c = document.createElement('canvas'); c.width = c.height = 180
    const g = c.getContext('2d'), d = g.createImageData(180, 180)
    let seed = 20261110
    for (let i = 0; i < d.data.length; i += 4) {
      seed = (seed * 1664525 + 1013904223) >>> 0
      const v = seed >>> 24
      d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255
    }
    g.putImageData(d, 0, 0)
    return (grainUrl = c.toDataURL('image/png'))
  }

  /* ---------- css ---------- */
  const CSS = `
.icp{position:relative;overflow:hidden;background:var(--bg);color:var(--text);font-family:var(--sans);transform-origin:0 0;contain:strict;-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision;font-kerning:normal;user-select:none;line-height:1.2}
.icp *{box-sizing:border-box;margin:0;padding:0}
.icp-layer{position:absolute;inset:0;pointer-events:none}
.icp-grid{background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:96u 96u;opacity:.5;-webkit-mask-image:radial-gradient(ellipse at 50% 45%,#000 0,transparent 72%);mask-image:radial-gradient(ellipse at 50% 45%,#000 0,transparent 72%)}
.icp-grain{opacity:.07;mix-blend-mode:overlay;background-size:180px 180px}
.icp[data-mode=light] .icp-grain{opacity:.05;mix-blend-mode:multiply}
.icp-vig{background:radial-gradient(ellipse at 50% 50%,transparent 55%,rgba(0,0,0,.42) 100%)}
.icp[data-mode=light] .icp-vig{background:radial-gradient(ellipse at 50% 50%,transparent 60%,rgba(60,50,30,.10) 100%)}
.icp-scene{position:absolute;inset:0;display:none;will-change:transform,opacity}
.icp-w{display:inline-block;overflow:hidden;vertical-align:top;padding:.12em .05em .26em;margin:-.12em -.05em -.26em}
.icp-wi{display:inline-block;will-change:transform;padding:.12em .05em .26em;margin:-.12em -.05em -.26em}
.icp-acc{background:linear-gradient(100deg,var(--accent),var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent}
.icp-h{font-family:var(--display);font-weight:680;letter-spacing:-.035em;line-height:1.02;text-wrap:balance}
.icp[data-serif] .icp-h{font-weight:560;letter-spacing:-.025em}
.icp-p{color:var(--muted);font-weight:440;line-height:1.38;letter-spacing:-.01em;text-wrap:pretty}
.icp-kicker{display:inline-flex;align-items:center;gap:14u;font-size:24u;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:var(--text);padding:13u 24u 13u 20u;border-radius:999px;border:1px solid var(--line2);background:var(--glass)}
.icp-kicker i{width:10u;height:10u;border-radius:50%;background:var(--accent);box-shadow:0 0 0 6u var(--accentSoft)}
.icp-brand{position:absolute;left:64u;top:54u;font-size:26u;font-weight:650;letter-spacing:-.01em;display:flex;align-items:center;gap:14u;color:var(--text);opacity:.86}
.icp-brand i{width:14u;height:14u;border-radius:4u;background:linear-gradient(135deg,var(--accent),var(--accent2))}
.icp-bar{position:absolute;left:0;bottom:0;height:5u;width:100%;transform-origin:0 50%;background:linear-gradient(90deg,var(--accent),var(--accent2));opacity:.9}
.icp-cap{position:absolute;left:50%;bottom:38u;max-width:78%;transform:translateX(-50%);padding:13u 28u;border-radius:16u;background:rgba(8,10,16,.8);border:1px solid rgba(255,255,255,.12);color:#fff;font-size:32u;font-weight:560;line-height:1.3;text-align:center;letter-spacing:-.005em;z-index:20;display:flex;flex-wrap:wrap;justify-content:center;align-items:baseline;gap:8u 12u}
.icp-cw{display:inline-block;transition:none;will-change:transform,opacity,color}
.icp-cap[data-style=clean] .icp-cw[data-st=next]{color:rgba(255,255,255,.64)}
.icp-cap[data-style=clean] .icp-cw[data-st=now]{color:#fff;text-shadow:0 0 18u var(--accentGlow)}
.icp-cap[data-style=bold-pop]{background:transparent;border:0;padding:8u 16u;font-family:var(--display);font-size:52u;font-weight:850;letter-spacing:-.015em;line-height:1.22;gap:12u 24u;text-transform:uppercase}
.icp-cap[data-style=bold-pop] .icp-cw{color:#fff;-webkit-text-stroke:3u rgba(6,8,14,.92);paint-order:stroke fill;text-shadow:0 6u 22u rgba(0,0,0,.78);padding:0 3u}
.icp-cap[data-style=bold-pop] .icp-cw[data-st=next]{color:rgba(255,255,255,.78)}
.icp-cap[data-style=bold-pop] .icp-cw[data-st=now]{color:var(--accent);transform:scale(1.1) translateY(-4u);text-shadow:0 8u 28u rgba(0,0,0,.88)}
.icp-cap[data-style=karaoke]{background:rgba(8,10,16,.84);border:1px solid rgba(255,255,255,.14);padding:14u 24u;border-radius:20u;font-size:40u;font-weight:700;gap:6u 8u}
.icp-cap[data-style=karaoke] .icp-cw{padding:4u 12u;border-radius:11u;color:#fff}
.icp-cap[data-style=karaoke] .icp-cw[data-st=next]{color:rgba(255,255,255,.52)}
.icp-cap[data-style=karaoke] .icp-cw[data-st=now]{background:var(--accent);color:var(--onAccent);transform:scale(1.06);box-shadow:0 6u 22u var(--accentGlow)}
.icp[data-ratio="9:16"] .icp-cap{bottom:270u;max-width:82%;left:50%}
.icp[data-ratio="9:16"] .icp-cap[data-style=bold-pop]{font-size:54u}
.icp[data-ratio="4:5"] .icp-cap{bottom:150u;max-width:84%}
.icp[data-ratio="1:1"] .icp-cap{bottom:108u;max-width:84%}
.icp-wipe{position:absolute;top:-10%;left:0;width:130%;height:120%;background:linear-gradient(100deg,var(--accent2),var(--accent));display:none}

/* title + outro */
.icp-title{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 9%}
.icp-title[data-align=left]{align-items:flex-start;text-align:left;padding:0 0 0 8.5%}
.icp-title .icp-h{width:100%;margin-top:36u}
.icp-title[data-align=left] .icp-h{width:74%}
.icp-title .icp-p{font-size:42u;max-width:1180u;margin-top:38u}
.icp-rings{position:absolute;left:50%;top:50%;width:1500u;height:1500u;margin:-750u 0 0 -750u;opacity:.5}
.icp-title[data-align=left]~.icp-rings,.icp-rings[data-side=right]{left:82%}
.icp-rings circle{fill:none;stroke:var(--line2);stroke-width:1.2}
.icp-rings .a{stroke:var(--accent);stroke-width:2.4;stroke-linecap:round}
.icp-logo{max-height:120u;max-width:420u;object-fit:contain;margin-bottom:10u}
.icp-cta{display:inline-flex;align-items:center;gap:18u;margin-top:54u;padding:26u 46u;border-radius:999px;font-size:36u;font-weight:650;letter-spacing:-.01em;color:#fff;background:linear-gradient(100deg,var(--accent),var(--accent2));box-shadow:0 22u 60u var(--accentGlow),inset 0 1px 0 rgba(255,255,255,.35);position:relative;overflow:hidden}
.icp[data-contrast=dark] .icp-cta{color:#0b0b0c}
.icp-cta b{position:absolute;top:0;bottom:0;width:36%;background:linear-gradient(100deg,transparent,rgba(255,255,255,.42),transparent)}
.icp-cta svg{width:34u;height:34u}
.icp-url{margin-top:30u;font-size:30u;color:var(--muted);font-family:var(--mono);letter-spacing:-.01em}

/* showcase */
.icp-show-text{position:absolute;display:flex;flex-direction:column;align-items:flex-start;gap:26u}
.icp-show-text[data-c]{align-items:center;text-align:center}
.icp-show-text .icp-p{font-size:34u}
.icp-step{font-size:22u;font-weight:650;letter-spacing:.18em;text-transform:uppercase;color:var(--accent);display:flex;align-items:center;gap:14u}
.icp-step:before{content:"";width:42u;height:2px;background:var(--accent)}
.icp-stage3d{position:absolute;perspective:2600u;perspective-origin:50% 45%}
.icp-glow{position:absolute;inset:-18%;background:radial-gradient(closest-side,var(--accentGlow),transparent 72%);opacity:.9}
.icp-backdrop{position:absolute;inset:-28u;border-radius:34u;border:1px solid rgba(255,255,255,.12);box-shadow:0 44u 120u rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.16);pointer-events:none}
.icp-backdrop[data-bg=gradient]{background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 42%,var(--surface)),color-mix(in srgb,var(--accent2) 38%,var(--bg)))}
.icp-backdrop[data-bg=studio]{background:radial-gradient(circle at 22% 18%,rgba(255,255,255,.16),transparent 52%),linear-gradient(145deg,color-mix(in srgb,var(--surface) 88%,#fff),var(--bg))}
.icp-backdrop[data-bg=sunset]{background:linear-gradient(135deg,#ff6b4a 0%,#c449b8 52%,#2a2468 100%)}
.icp-backdrop[data-bg=ocean]{background:linear-gradient(135deg,#10b981 0%,#2563eb 55%,#0f172a 100%)}
.icp-frame{position:absolute;inset:0;border-radius:22u;background:var(--chrome);box-shadow:0 70u 150u rgba(0,0,0,.58),0 22u 48u rgba(0,0,0,.38),0 0 0 1px var(--line2),inset 0 1px 0 rgba(255,255,255,.14);overflow:hidden;transform-style:preserve-3d;will-change:transform}
.icp[data-mode=light] .icp-frame{box-shadow:0 70u 140u rgba(40,34,20,.24),0 18u 38u rgba(40,34,20,.15),0 0 0 1px var(--line2),inset 0 1px 0 rgba(255,255,255,.7)}
.icp-frame[data-kind=macos]{border-radius:24u;box-shadow:0 80u 165u rgba(0,0,0,.64),0 26u 54u rgba(0,0,0,.42),0 0 0 1px rgba(255,255,255,.18),inset 0 1px 0 rgba(255,255,255,.22)}
.icp-chrome{position:absolute;left:0;top:0;right:0;display:flex;align-items:center;gap:10u;padding:0 22u;background:linear-gradient(180deg,color-mix(in srgb,var(--chrome) 92%,#fff),var(--chrome));border-bottom:1px solid var(--line)}
.icp-chrome i{width:13u;height:13u;border-radius:50%;background:var(--line2);box-shadow:inset 0 0 0 .8px rgba(0,0,0,.22)}
.icp-chrome i:nth-child(1){background:#ff5f57}.icp-chrome i:nth-child(2){background:#febc2e}.icp-chrome i:nth-child(3){background:#28c840}
.icp-chrome .icp-nav{display:inline-flex;align-items:center;gap:8u;margin-left:10u;color:var(--muted);opacity:.65}
.icp-chrome .icp-nav svg{width:16u;height:16u}
.icp-chrome span{margin:0 auto;transform:translateX(-46u);min-width:38%;max-width:60%;height:58%;border-radius:10u;background:var(--well);border:1px solid var(--line);color:var(--muted);font-size:18u;display:flex;align-items:center;justify-content:center;gap:8u;padding:0 22u;white-space:nowrap;overflow:hidden}
.icp-chrome span svg{width:16u;height:16u;flex:none;opacity:.8}
.icp-view{position:absolute;overflow:hidden;background:var(--well)}
.icp-shot{position:absolute;left:0;top:0;transform-origin:0 0;will-change:transform}
.icp-shot img{display:block;width:100%;height:100%}
.icp-frame[data-kind=phone]{border-radius:74u;background:#0b0b0d;box-shadow:0 70u 150u rgba(0,0,0,.6),0 0 0 2u #2b2b31,inset 0 0 0 3u #000}
.icp-frame[data-kind=phone] .icp-view{border-radius:58u}
.icp-island{position:absolute;left:50%;width:150u;height:38u;margin-left:-75u;border-radius:22u;background:#000;z-index:2}
.icp-hl{position:absolute;border:3px solid var(--accent);border-radius:14px;box-shadow:0 0 0 9999px rgba(4,6,12,.5),0 0 44px var(--accentGlow);opacity:0}
.icp-callout{position:absolute;padding:14u 24u;border-radius:14u;background:linear-gradient(100deg,var(--accent),var(--accent2));color:#fff;font-size:27u;font-weight:640;white-space:nowrap;box-shadow:0 18u 44u rgba(0,0,0,.4);opacity:0;z-index:4}
.icp[data-contrast=dark] .icp-callout{color:#0b0b0c}
.icp-cursor{position:absolute;left:0;top:0;width:44u;height:44u;transform-origin:0 0;z-index:5;filter:drop-shadow(0 6u 10u rgba(0,0,0,.45))}
.icp-cursor svg{width:100%;height:100%;color:#fff;stroke:#111;stroke-width:1.2}
.icp-ripple{position:absolute;left:0;top:0;width:90u;height:90u;margin:-45u 0 0 -45u;border-radius:50%;border:3u solid var(--accent);background:var(--accentSoft);opacity:0;z-index:4}

/* screen recording */
.icp-film{position:absolute;left:0;top:0;transform-origin:0 0;will-change:transform;background:var(--well)}
.icp-film>img,.icp-film>video{position:absolute;left:0;top:0;width:100%;height:100%;display:block;object-fit:fill}
.icp-film .icp-cursor{width:40u;height:40u}
.icp-tap{position:absolute;left:0;top:0;width:70u;height:70u;margin:-35u 0 0 -35u;border-radius:50%;background:rgba(255,255,255,.32);border:3u solid rgba(255,255,255,.95);box-shadow:0 6u 22u rgba(0,0,0,.35);opacity:0;z-index:5}
.icp-shine{position:absolute;inset:0;pointer-events:none;background:linear-gradient(180deg,rgba(255,255,255,.06),transparent 18%);z-index:6}

/* features / steps / stats */
.icp-pad{position:absolute;inset:0;padding:120u 120u 110u;display:flex;flex-direction:column}
.icp-pad>.icp-h{font-size:84u;max-width:1300u}
.icp-pad>.icp-p{font-size:36u;margin-top:22u;max-width:1100u}
.icp-cards{flex:1;display:grid;gap:30u;margin-top:60u;perspective:2000u;align-content:center}
.icp-card{--a:0;position:relative;border-radius:28u;padding:40u 38u;background:var(--card);border:1px solid color-mix(in srgb,var(--accent) calc(var(--a)*100%),var(--line2));box-shadow:0 calc(var(--a)*30u) calc(var(--a)*80u) var(--accentGlow);display:flex;flex-direction:column;gap:18u;will-change:transform,opacity}
.icp-ico{width:76u;height:76u;border-radius:20u;display:grid;place-items:center;background:var(--accentSoft);color:var(--accent);font-size:32u;font-weight:700;margin-bottom:10u}
.icp-ico svg{width:38u;height:38u}
.icp-card h4{font-size:38u;font-weight:650;letter-spacing:-.02em;line-height:1.15}
.icp-card p{font-size:27u;color:var(--muted);line-height:1.4}
.icp-cards[data-big] .icp-card{padding:56u 50u 60u;gap:22u;min-height:430u}
.icp-cards[data-big] .icp-ico{width:98u;height:98u;border-radius:26u;margin-bottom:26u}
.icp-cards[data-big] .icp-ico svg{width:48u;height:48u}
.icp-cards[data-big] h4{font-size:48u}
.icp-cards[data-big] p{font-size:32u}
.icp-steps{position:absolute;display:flex;flex-direction:column;justify-content:center}
.icp-stepline{position:absolute;width:3u;border-radius:3u;background:var(--line2);overflow:hidden}
.icp-stepline b{position:absolute;inset:0;background:linear-gradient(var(--accent),var(--accent2));transform-origin:50% 0}
.icp-srow{--a:0;position:relative;display:flex;gap:36u;align-items:flex-start;padding:22u 0}
.icp-snum{position:relative;z-index:1;flex:none;width:66u;height:66u;border-radius:50%;display:grid;place-items:center;font-size:28u;font-weight:700;background:color-mix(in srgb,var(--accent) calc(var(--a)*100%),var(--surface));color:color-mix(in srgb,var(--onAccent) calc(var(--a)*100%),var(--muted));border:1px solid var(--line2);box-shadow:0 0 0 calc(var(--a)*10u) var(--accentSoft)}
.icp-srow h4{font-size:42u;font-weight:650;letter-spacing:-.02em;line-height:1.15}
.icp-srow p{font-size:29u;color:var(--muted);line-height:1.4;margin-top:8u}
.icp-steps[data-big] .icp-srow{padding:34u 0;gap:46u}
.icp-steps[data-big] .icp-snum{width:88u;height:88u;font-size:36u}
.icp-steps[data-big] h4{font-size:54u}
.icp-steps[data-big] p{font-size:34u;margin-top:12u}
.icp-stats{flex:1;display:flex;align-items:center;justify-content:center;gap:0;margin-top:30u}
.icp-stat{flex:1;display:flex;flex-direction:column;align-items:center;text-align:center;padding:0 40u;position:relative}
.icp-stat+.icp-stat:before{content:"";position:absolute;left:0;top:14%;bottom:14%;width:1px;background:var(--line2)}
.icp-stat b{font-family:var(--display);font-weight:700;letter-spacing:-.05em;line-height:1;font-variant-numeric:tabular-nums}
.icp-stat span{font-size:32u;color:var(--muted);margin-top:26u;max-width:420u;line-height:1.3}

/* quote / statement */
.icp-quote{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:0 12%}
.icp-qmark{font-family:Georgia,serif;font-size:260u;line-height:.7;height:150u;color:var(--accent)}
.icp-quote .icp-h{font-weight:560;letter-spacing:-.028em;line-height:1.14;width:100%}
.icp-author{display:flex;align-items:center;gap:22u;margin-top:54u;font-size:32u}
.icp-author:before{content:"";width:60u;height:2px;background:var(--accent)}
.icp-author span{color:var(--muted)}
.icp-state{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:0 8.5%}
.icp-state .icp-h{width:100%;line-height:1.04;margin-top:34u}

/* code */
.icp-win{position:absolute;border-radius:22u;background:#0d1017;border:1px solid rgba(255,255,255,.1);box-shadow:0 70u 150u rgba(0,0,0,.55);overflow:hidden;will-change:transform}
.icp-win .icp-chrome{position:relative;height:60u;background:#151923;border-bottom:1px solid rgba(255,255,255,.07)}
.icp-win .icp-chrome span{background:transparent;color:#8791a8;font-family:var(--mono)}
.icp-code{position:relative;padding:34u 40u;font-family:var(--mono);color:#d7dcec;line-height:1.62;white-space:pre}
.icp-line{position:relative;width:max-content;min-height:1.62em}
.icp-line .c{color:#6b7591}.icp-line .s{color:#9be28f}.icp-line .k{color:#c59bff}.icp-line .n{color:#ffb86b}.icp-line .f{color:#7fb8ff}.icp-line .pr{color:var(--accent)}
.icp-caret{position:absolute;top:.2em;width:.56em;height:1.2em;background:var(--accent);opacity:.9}

/* photo / gallery */
.icp-photo{position:absolute;inset:0;overflow:hidden}
.icp-photo img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;will-change:transform}
.icp-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.18) 0,transparent 34%,rgba(0,0,0,.82) 100%)}
.icp-photo-text{position:absolute;left:110u;right:110u;bottom:120u;color:#fff;display:flex;flex-direction:column;align-items:flex-start;gap:26u}
.icp-photo-text .icp-p{color:rgba(255,255,255,.82);font-size:38u;max-width:1200u}
.icp-photo-text .icp-kicker{color:#fff;border-color:rgba(255,255,255,.3);background:rgba(0,0,0,.28)}
.icp-wall{position:absolute;left:50%;top:50%;display:flex;gap:34u;transform-style:preserve-3d;will-change:transform}
.icp-col{display:flex;flex-direction:column;gap:34u;will-change:transform}
.icp-tile{border-radius:20u;overflow:hidden;box-shadow:0 40u 80u rgba(0,0,0,.5),0 0 0 1px var(--line2);background:var(--surface)}
.icp-tile img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 0}
.icp-wallscrim{position:absolute;inset:0;background:linear-gradient(90deg,var(--bg) 0,var(--bgA) 46%,transparent 78%)}
.icp-walltext{position:absolute;left:120u;top:0;bottom:0;width:46%;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;gap:28u}
.icp-walltext .icp-p{font-size:36u}

/* broll */
.icp-broll{position:absolute;inset:0;overflow:hidden;background:#05070c}
.icp-broll-media{position:absolute;inset:0;width:100%;height:100%;transform-origin:50% 50%;will-change:transform}
.icp-broll-media>img,.icp-broll-media>video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.icp-scrim-subtle{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.1) 0,transparent 46%,rgba(0,0,0,.64) 100%)}
.icp-broll-text{position:absolute;left:104u;right:104u;bottom:140u;color:#fff;display:flex;flex-direction:column;align-items:flex-start;gap:22u;z-index:2}
.icp-broll-text[data-lifted]{bottom:215u}
.icp-broll-text .icp-p{color:rgba(255,255,255,.84);font-size:36u;max-width:1180u}
.icp-broll-text .icp-kicker{color:#fff;border-color:rgba(255,255,255,.28);background:rgba(0,0,0,.32)}

/* news_card */
.icp-nwrap{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:86u 100u;gap:26u}
.icp-ncard{width:100%;max-width:1460u;border-radius:30u;background:var(--card);border:1px solid var(--line2);box-shadow:0 60u 130u rgba(0,0,0,.5),0 14u 34u rgba(0,0,0,.28);overflow:hidden;display:flex;flex-direction:column;will-change:transform,opacity}
.icp[data-mode=light] .icp-ncard{box-shadow:0 50u 110u rgba(40,34,20,.18),0 12u 28u rgba(40,34,20,.1)}
.icp-nhead{display:flex;align-items:center;gap:14u;padding:24u 36u;border-bottom:1px solid var(--line);background:var(--glass)}
.icp-nsrc{display:inline-flex;align-items:center;gap:12u;font-size:25u;font-weight:680;color:var(--text)}
.icp-nsrc i{width:14u;height:14u;border-radius:50%;background:var(--accent);box-shadow:0 0 0 6u var(--accentSoft)}
.icp-nbadge{padding:7u 16u;border-radius:999px;background:var(--accent);color:var(--onAccent);font-size:19u;font-weight:750;letter-spacing:.1em;text-transform:uppercase}
.icp-ndate{margin-left:auto;font-size:22u;color:var(--muted);font-family:var(--mono)}
.icp-nbody{display:grid;gap:34u;padding:38u 42u;align-items:center}
.icp-nbody[data-img]{grid-template-columns:1.05fr 1fr}
.icp-nshot{position:relative;border-radius:18u;overflow:hidden;border:1px solid var(--line2);background:var(--well);aspect-ratio:16/10}
.icp-nshot img{width:100%;height:100%;object-fit:cover;object-position:50% 0;display:block;will-change:transform}
.icp-ncopy{display:flex;flex-direction:column;gap:22u}
.icp-ncopy .icp-h{font-size:56u;line-height:1.08;letter-spacing:-.028em}
.icp-nexcerpt{font-size:33u;line-height:1.45;color:var(--muted)}
.icp-mark{display:inline;padding:3u 8u;margin:-3u -2u;border-radius:8u;color:var(--text);font-weight:640;background-repeat:no-repeat;background-image:linear-gradient(100deg,var(--accentSoft),color-mix(in srgb,var(--accent) 44%,transparent));background-size:0% 100%;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.icp-nfoot{display:flex;align-items:center;gap:12u;padding:18u 36u;border-top:1px solid var(--line);font-family:var(--mono);font-size:21u;color:var(--muted)}
.icp-nfoot svg{width:20u;height:20u;color:var(--accent);flex:none}

/* split */
.icp-swrap{position:absolute;inset:0;padding:82u 86u 96u;display:flex;flex-direction:column;gap:32u}
.icp-shead{display:flex;flex-direction:column;align-items:center;text-align:center;gap:14u}
.icp-shead .icp-h{font-size:66u}
.icp-split{flex:1;min-height:0;position:relative;display:grid;grid-template-columns:1fr 1fr;gap:28u}
.icp-panel{position:relative;border-radius:26u;overflow:hidden;background:var(--card);border:1px solid var(--line2);box-shadow:0 36u 80u rgba(0,0,0,.38);display:flex;flex-direction:column;justify-content:flex-end;will-change:transform,opacity}
.icp-pmedia{position:absolute;inset:0;overflow:hidden}
.icp-pmedia>img,.icp-pmedia>video{width:100%;height:100%;object-fit:cover;display:block;will-change:transform}
.icp-pmedia-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.18) 0,transparent 35%,rgba(0,0,0,.82) 100%)}
.icp-plabel{position:absolute;left:28u;top:26u;z-index:3;padding:9u 20u;border-radius:999px;background:var(--accent);color:var(--onAccent);font-size:21u;font-weight:720;letter-spacing:.08em;text-transform:uppercase;box-shadow:0 10u 26u rgba(0,0,0,.35)}
.icp-pcontent{position:relative;z-index:2;padding:38u 36u;display:flex;flex-direction:column;gap:18u}
.icp-panel[data-visual] .icp-pcontent{color:#fff}
.icp-panel[data-visual] .icp-pcontent .icp-p{color:rgba(255,255,255,.84)}
.icp-panel:not([data-visual]){justify-content:center;padding-top:78u}
.icp-ptitle{font-family:var(--display);font-size:48u;font-weight:680;letter-spacing:-.025em;line-height:1.1}
.icp-pcontent .icp-p{font-size:29u}
.icp-pitems{display:grid;gap:18u;margin-top:8u}
.icp-pitem{display:flex;align-items:baseline;gap:18u;padding:20u 24u;border-radius:18u;background:var(--glass);border:1px solid var(--line2)}
.icp-pitem b{font-family:var(--display);font-size:48u;font-weight:740;letter-spacing:-.03em;color:var(--accent);white-space:nowrap;font-variant-numeric:tabular-nums}
.icp-pitem div{display:flex;flex-direction:column;gap:4u}
.icp-pitem strong{font-size:30u;font-weight:640}
.icp-pitem span{font-size:25u;color:var(--muted)}
.icp-split-div{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:5;min-width:74u;height:74u;padding:0 20u;border-radius:999px;background:var(--bg);border:2px solid var(--accent);color:var(--text);font-family:var(--display);font-size:26u;font-weight:780;display:grid;place-items:center;box-shadow:0 16u 40u rgba(0,0,0,.5)}

/* portrait canvas */
.icp[data-portrait] .icp-pad{padding:150u 70u 130u}
.icp[data-portrait] .icp-pad>.icp-h{font-size:76u}
.icp[data-portrait] .icp-title{padding:0 8%}
.icp[data-portrait] .icp-title[data-align=left]{padding:0 8%}
.icp[data-portrait] .icp-title[data-align=left] .icp-h{width:100%}
.icp[data-portrait] .icp-stats{flex-direction:column;gap:70u}
.icp[data-portrait] .icp-stat+.icp-stat:before{left:30%;right:30%;top:-35u;bottom:auto;width:auto;height:1px}
.icp[data-portrait] .icp-quote,.icp[data-portrait] .icp-state{padding:0 8%}
.icp[data-portrait] .icp-photo-text{left:70u;right:70u;bottom:230u}
.icp[data-portrait] .icp-broll-text{left:70u;right:70u;bottom:260u}
.icp[data-portrait] .icp-broll-text[data-lifted]{bottom:540u}
.icp[data-portrait] .icp-nwrap{padding:120u 56u 450u}
.icp[data-portrait] .icp-nbody[data-img]{grid-template-columns:1fr}
.icp[data-portrait] .icp-ncopy .icp-h{font-size:50u}
.icp[data-portrait] .icp-swrap{padding:110u 56u 475u}
.icp[data-portrait] .icp-split{grid-template-columns:1fr !important;grid-template-rows:1fr 1fr}
.icp[data-portrait] .icp-walltext{left:70u;width:auto;right:70u;justify-content:flex-end;padding-bottom:230u}
.icp[data-portrait] .icp-wallscrim{background:linear-gradient(0deg,var(--bg) 0,var(--bgA) 38%,transparent 70%)}
`.replace(/(-?\d*\.?\d+)u\b/g, 'calc(var(--u)*$1)')

  function ensureCss(doc) {
    if (doc.querySelector('style[data-icp]')) return
    const s = doc.createElement('style'); s.setAttribute('data-icp', ''); s.textContent = CSS
    doc.head.appendChild(s)
  }

  /* ---------- scenes ---------- */
  const B = {}

  function ringsSvg(root, side) {
    const n = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    n.setAttribute('viewBox', '0 0 1000 1000'); n.setAttribute('class', 'icp-rings'); if (side) n.setAttribute('data-side', side)
    const g = [], add = (r, cls, dash) => {
      const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle')
      c.setAttribute('cx', 500); c.setAttribute('cy', 500); c.setAttribute('r', r)
      if (cls) c.setAttribute('class', cls); if (dash) c.setAttribute('stroke-dasharray', dash)
      n.appendChild(c); g.push(c)
    }
    add(240); add(340, '', '2 14'); add(440); add(340, 'a', '260 1880'); add(440, 'a', '120 2650')
    root.appendChild(n)
    return t => {
      const p = seg(t, 0, 1.6)
      n.style.opacity = String(r3(0.5 * p))
      n.style.transform = `scale(${r3(lerp(0.82, 1, p) + t * 0.006)})`
      g[1].style.transform = `rotate(${r3(t * 5)}deg)`; g[1].style.transformOrigin = '50% 50%'
      g[3].style.transform = `rotate(${r3(-60 + t * 26)}deg)`; g[3].style.transformOrigin = '50% 50%'
      g[4].style.transform = `rotate(${r3(120 - t * 17)}deg)`; g[4].style.transformOrigin = '50% 50%'
    }
  }

  B.title = (root, sc, cx) => {
    const left = sc.align === 'left'
    const box = el('div', 'icp-title', root); if (left) box.dataset.align = 'left'
    const rings = ringsSvg(root, left ? 'right' : '')
    root.insertBefore(root.lastChild, box)
    const logo = sc.logo && cx.asset(sc.logo) ? Object.assign(el('img', 'icp-logo', box), { src: cx.asset(sc.logo).url }) : null
    const kick = sc.kicker ? el('div', 'icp-kicker', box) : null
    if (kick) { el('i', '', kick); kick.appendChild(document.createTextNode(sc.kicker)) }
    const h = el('h1', 'icp-h', box), ws = words(h, sc.headline)
    fit(h, (cx.portrait ? 132 : 176) * cx.u, 56 * cx.u, cx.H * (cx.portrait ? 0.36 : 0.44))
    const sub = sc.text ? el('p', 'icp-p', box, sc.text) : null
    return t => {
      rings(t)
      if (logo) rise(logo, t, 0.1, 30 * cx.u)
      if (kick) rise(kick, t, 0.2, 26 * cx.u)
      const done = reveal(ws, t, 0.4, 0.07, 1.0)
      if (sub) rise(sub, t, Math.min(done, 1.5), 34 * cx.u)
    }
  }

  B.outro = (root, sc, cx) => {
    const box = el('div', 'icp-title', root)
    const rings = ringsSvg(root, '')
    root.insertBefore(root.lastChild, box)
    const logo = sc.logo && cx.asset(sc.logo) ? Object.assign(el('img', 'icp-logo', box), { src: cx.asset(sc.logo).url }) : null
    const h = el('h1', 'icp-h', box), ws = words(h, sc.headline)
    fit(h, (cx.portrait ? 116 : 140) * cx.u, 52 * cx.u, cx.H * 0.34)
    const sub = sc.text ? el('p', 'icp-p', box, sc.text) : null
    let cta = null, shine = null
    if (sc.cta) {
      cta = el('div', 'icp-cta', box); cta.appendChild(document.createTextNode(sc.cta))
      svg('M5 12h14M13 6l6 6-6 6', '', cta); shine = el('b', '', cta)
    }
    const url = sc.url ? el('div', 'icp-url', box, sc.url) : null
    return t => {
      rings(t)
      if (logo) rise(logo, t, 0.1, 30 * cx.u)
      const done = reveal(ws, t, 0.25, 0.07, 1.0)
      if (sub) rise(sub, t, Math.min(done, 1.2), 34 * cx.u)
      if (cta) {
        const at = Math.min(done + 0.25, 1.6), p = seg(t, at, 0.9, E.back)
        put(cta, { o: clamp((t - at) / 0.3), s: lerp(0.7, 1, p) * (1 + 0.012 * Math.sin((t - at) * 2.4)) })
        const k = ((t - at - 0.6) % 2.6) / 0.9
        shine.style.left = r3(-40 + clamp(k) * 150) + '%'
      }
      if (url) rise(url, t, Math.min(done + 0.6, 2.0), 20 * cx.u)
    }
  }

  B.showcase = (root, sc, cx) => {
    const a = cx.asset(sc.image) || { url: '', w: 1600, h: 1000 }
    const { W, H, u, portrait } = cx
    const imgAspect = a.w / a.h
    const kind = sc.frame || (imgAspect < 0.72 && a.w <= 1100 ? 'phone' : 'browser')
    const hasText = !!(sc.headline || sc.text || sc.step)
    let layout = sc.layout || (hasText ? (cx.index % 2 ? 'left' : 'right') : 'center')
    if (portrait && layout !== 'center') layout = 'center'
    if (!hasText) layout = 'center'

    // text block
    let text = null, stepEl = null, ws = [], body = null
    if (hasText) {
      text = el('div', 'icp-show-text', root)
      if (sc.step) stepEl = el('div', 'icp-step', text, /^\d+$/.test(String(sc.step)) ? 'Step ' + String(sc.step).padStart(2, '0') : sc.step)
      const h = sc.headline ? el('h2', 'icp-h', text) : null
      if (h) ws = words(h, sc.headline)
      body = sc.text ? el('p', 'icp-p', text, sc.text) : null
      if (layout === 'center') {
        text.dataset.c = ''
        Object.assign(text.style, { left: W * 0.08 + 'px', width: W * 0.84 + 'px', top: (portrait ? H * 0.085 : H * 0.07) + 'px' })
        if (h) { h.style.width = '100%'; fit(h, (portrait ? 84 : 68) * u, 40 * u, H * (portrait ? 0.14 : 0.1)) }
        if (body) body.style.maxWidth = (portrait ? W * 0.84 : 1100 * u) + 'px'
      } else {
        const tw = W * 0.31
        Object.assign(text.style, { width: tw + 'px', top: '0', bottom: '0', justifyContent: 'center', left: (layout === 'right' ? W * 0.065 : W * (1 - 0.065) - tw) + 'px' })
        if (h) { h.style.width = '100%'; fit(h, 92 * u, 44 * u, H * 0.42) }
      }
    }
    // frame geometry
    const textH = text && layout === 'center' ? text.offsetHeight + (portrait ? H * 0.085 : H * 0.07) + 40 * u : 0
    const isWindow = kind === 'browser' || kind === 'macos'
    const chromeH = isWindow ? 58 * u : 0
    const bezel = kind === 'phone' ? 16 * u : 0
    const viewAspect = kind === 'phone' ? 9 / 19.5 : isWindow ? Math.max(imgAspect, portrait ? 4 / 5 : 16 / 10) : clamp(imgAspect, 0.6, 2.4)
    let availW, availH, cxm, cym
    if (layout === 'center') {
      availW = W * (portrait ? 0.88 : hasText ? 0.66 : 0.8)
      availH = H - textH - H * (portrait ? 0.12 : 0.09)
      cxm = W / 2; cym = textH + availH / 2 + (hasText ? 0 : H * 0.045)
    } else {
      availW = W * 0.535; availH = H * 0.8
      cxm = layout === 'right' ? W * (1 - 0.05) - availW / 2 : W * 0.05 + availW / 2; cym = H / 2
    }
    let vw = availW - bezel * 2, vh = vw / viewAspect
    if (vh + chromeH + bezel * 2 > availH) { vh = availH - chromeH - bezel * 2; vw = vh * viewAspect }
    const fw = vw + bezel * 2, fh = vh + chromeH + bezel * 2
    const stage = el('div', 'icp-stage3d', root)
    Object.assign(stage.style, { left: cxm - fw / 2 + 'px', top: cym - fh / 2 + 'px', width: fw + 'px', height: fh + 'px' })
    const glow = el('div', 'icp-glow', stage)
    const bgMode = sc.backdrop && sc.backdrop !== 'auto' ? sc.backdrop : (kind === 'macos' ? 'gradient' : 'none')
    if (bgMode !== 'none') { const plate = el('div', 'icp-backdrop', stage); plate.dataset.bg = bgMode }
    const frame = el('div', 'icp-frame', stage); frame.dataset.kind = kind
    if (isWindow) {
      const bar = el('div', 'icp-chrome', frame); bar.style.height = chromeH + 'px'
      el('i', '', bar); el('i', '', bar); el('i', '', bar)
      const nav = el('div', 'icp-nav', bar); svg('M15 6l-6 6 6 6', '', nav); svg('M9 6l6 6-6 6', '', nav)
      const pill = el('span', '', bar); svg(ICONS.lock, '', pill); pill.appendChild(document.createTextNode(sc.url || cx.project.url || cx.project.title || ''))
    }
    if (kind === 'none') frame.style.borderRadius = 26 * u + 'px'
    const view = el('div', 'icp-view', frame)
    Object.assign(view.style, { left: bezel + 'px', top: chromeH + bezel + 'px', width: vw + 'px', height: vh + 'px' })
    if (kind === 'phone') { const isl = el('div', 'icp-island', frame); isl.style.top = bezel + 16 * u + 'px' }
    const shotW = vw, shotH = vw / imgAspect
    const shot = el('div', 'icp-shot', view)
    Object.assign(shot.style, { width: shotW + 'px', height: Math.max(shotH, 1) + 'px' })
    if (a.url) el('img', '', shot).src = a.url
    const maxScroll = Math.max(0, shotH - vh)

    const f = sc.focus && sc.focus.w > 0 && sc.focus.h > 0 ? sc.focus : null
    const cur = sc.cursor || null
    const hl = f ? el('div', 'icp-hl', shot) : null
    if (hl) Object.assign(hl.style, { left: f.x * shotW + 'px', top: f.y * shotH + 'px', width: f.w * shotW + 'px', height: f.h * shotH + 'px' })
    const ripple = cur ? el('div', 'icp-ripple', shot) : null
    const pointer = cur ? el('div', 'icp-cursor', shot) : null
    if (pointer) svg(ICONS.cursor, '', pointer, true)
    const callout = f && sc.label ? el('div', 'icp-callout', view, sc.label) : null

    // timing: cursor arrives and clicks, then the camera pushes into the focus area
    const d = sc.duration
    const cAt = 1.25, cDur = 1.0, click = cAt + cDur
    const fAt = cur ? click + 0.2 : Math.min(1.7, d * 0.3)
    const fDur = 1.25
    // target camera
    let k1 = 1, tx1 = 0, ty1 = 0
    const scrollEnd = f ? 0 : maxScroll * clamp(sc.scroll == null ? 1 : sc.scroll)
    const baseY = t => (f || !maxScroll ? 0 : -scrollEnd * seg(t, 1.3, Math.max(1.2, d - 2.5), E.inOut))
    if (f) {
      const fpw = f.w * shotW, fph = f.h * shotH
      k1 = clamp(0.6 * Math.min(vw / fpw, vh / fph), 1.18, 2.8)
      const cxp = (f.x + f.w / 2) * shotW, cyp = (f.y + f.h / 2) * shotH
      tx1 = clamp(vw / 2 - cxp * k1, vw - shotW * k1, 0)
      ty1 = clamp(vh / 2 - cyp * k1, Math.min(0, vh - shotH * k1), 0)
      if (callout) {
        const left = tx1 + f.x * shotW * k1, top = ty1 + f.y * shotH * k1, bottom = top + fph * k1
        callout.style.left = clamp(left, 16 * u, Math.max(16 * u, vw - callout.offsetWidth - 16 * u)) + 'px'
        if (bottom + 90 * u < vh) callout.style.top = bottom + 22 * u + 'px'; else callout.style.top = Math.max(12 * u, top - 84 * u) + 'px'
      }
    }
    const side = layout === 'right' ? -1 : layout === 'left' ? 1 : 0

    return t => {
      if (stepEl) rise(stepEl, t, 0.15, 24 * u)
      const done = ws.length ? reveal(ws, t, 0.3, 0.06, 0.9) : 0.3
      if (body) rise(body, t, Math.min(done, 1.2), 30 * u)
      // camera on the device
      const inP = seg(t, 0.1, 1.5), fp = f ? seg(t, fAt, fDur, E.inOut) : 0
      const drift = Math.sin(t * 0.55)
      if (side) {
        put(frame, { o: clamp(t / 0.35), x: side * -1 * (1 - inP) * 260 * u, ry: side * lerp(lerp(30, 11, inP) + drift * 1.2, 3, fp), rx: lerp(lerp(10, 4, inP), 1, fp), s: lerp(0.9, 1, inP) * lerp(1, 1.035, fp) })
      } else {
        put(frame, { o: clamp(t / 0.35), y: (1 - inP) * 220 * u, rx: lerp(34, 0, inP) + drift * 0.4 * (1 - fp), s: lerp(0.86, 1, inP) * (1 + 0.035 * clamp(t / d)) })
      }
      put(glow, { o: 0.85 * inP, s: 1 + 0.04 * Math.sin(t * 0.9) })
      // camera inside the screenshot
      const k = lerp(1, k1, fp), tx = lerp(0, tx1, fp), ty = lerp(baseY(t), ty1, fp)
      shot.style.transform = `translate3d(${r3(tx)}px,${r3(ty)}px,0) scale(${r3(k)})`
      if (hl) { hl.style.opacity = String(r3(seg(t, fAt + fDur * 0.55, 0.5))); hl.style.borderWidth = r3(3 / k) + 'px' }
      if (callout) rise(callout, t, fAt + fDur * 0.8, 18 * u, 0.6)
      if (pointer) {
        const p = seg(t, cAt, cDur, E.inOut)
        const sx = shotW * 0.78, sy = -baseY(cAt) + vh * 0.86, ex = cur.x * shotW, ey = cur.y * shotH
        const px = lerp(sx, ex, p), py = lerp(sy, ey, p) - Math.sin(p * Math.PI) * vh * 0.07
        const press = 1 - 0.16 * Math.sin(Math.PI * clamp((t - click) / 0.28))
        pointer.style.opacity = String(r3(clamp((t - cAt + 0.2) / 0.25)))
        pointer.style.transform = `translate3d(${r3(px)}px,${r3(py)}px,0) scale(${r3(press / k)})`
        const rp = clamp((t - click) / 0.7)
        ripple.style.opacity = String(r3(rp > 0 && rp < 1 ? 1 - rp : 0))
        ripple.style.transform = `translate3d(${r3(ex)}px,${r3(ey)}px,0) scale(${r3((0.3 + 1.3 * E.out(rp)) / k)})`
      }
    }
  }


  /* A screen recording, directed: the camera reads the recorder's interaction log
   * (clicks, typing, scrolls, page changes) and pushes in on each interaction,
   * pans between nearby ones and pulls back to show scrolls and new pages. The
   * pointer is drawn here from the logged path, so it is always crisp and smooth.
   * Everything is a pure function of clip time, like every other scene. */
  function cameraKeys(events, base, zmax) {
    const keys = [{ t: -1e9, ...base }]
    const focus = events.filter(e => (e.type === 'click' || e.type === 'type' || e.type === 'hover') && e.focus !== false && e.x != null)
    const breaks = events.filter(e => e.type === 'scroll' || e.type === 'navigate').map(e => e.t).sort((a, b) => a - b)
    const nextBreak = t => { const b = breaks.find(v => v > t + 0.05); return b == null ? 1e9 : b }
    const shot = e => {
      const bw = e.box ? e.box[2] : 0.14, bh = e.box ? e.box[3] : 0.08
      const k = clamp(0.36 / Math.max(bw, bh * 1.2, 0.04), 1.45, zmax)
      return { k, x: e.x, y: e.y }
    }
    let i = 0
    while (i < focus.length) {
      const group = [focus[i]]
      // interactions close together share one push-in: the camera pans instead of bouncing
      while (i + 1 < focus.length) {
        const prev = group[group.length - 1], nx = focus[i + 1]
        if (nextBreak(prev.t) > nx.t && nx.t - (prev.t1 || prev.t) < 2.2) { group.push(nx); i++ } else break
      }
      i++
      const last = keys[keys.length - 1]
      keys.push({ t: Math.max(group[0].t - 1.0, last.t + 0.05), ...base })
      let out = 0.95
      group.forEach((e, j) => {
        const s = shot(e), prevKey = keys[keys.length - 1]
        keys.push({ t: Math.max(e.t - 0.12, prevKey.t + 0.45), ...s })
        const isLast = j === group.length - 1
        const hold = (e.t1 || e.t) + (isLast ? (e.type === 'hover' ? 0.9 : 1.15) : 0.25)
        // a scroll or a new page is coming: be wide again by the time it starts
        const nb = nextBreak(e.t)
        let end = hold
        if (nb - 0.3 < hold) { end = nb - 0.3; out = 0.6 }
        keys.push({ t: Math.max(end, keys[keys.length - 1].t + 0.15), ...s })
      })
      keys.push({ t: keys[keys.length - 1].t + out, ...base })
    }
    return keys
  }
  function cameraAt(keys, t) {
    let j = 0
    while (j + 1 < keys.length && keys[j + 1].t <= t) j++
    const a = keys[j], b = keys[j + 1]
    if (!b) return a
    const p = E.inOut(clamp((t - a.t) / Math.max(1e-3, b.t - a.t)))
    return { k: Math.exp(lerp(Math.log(a.k), Math.log(b.k), p)), x: lerp(a.x, b.x, p), y: lerp(a.y, b.y, p) }
  }
  function pathAt(samples, t) {
    if (!samples.length) return null
    let lo = 0, hi = samples.length - 1
    if (t <= samples[0][0]) return samples[0]
    if (t >= samples[hi][0]) return samples[hi]
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (samples[m][0] <= t) lo = m; else hi = m }
    const a = samples[lo], b = samples[hi], p = (t - a[0]) / Math.max(1e-4, b[0] - a[0])
    return [t, lerp(a[1], b[1], p), lerp(a[2], b[2], p)]
  }
  const shortUrl = url => String(url || '').replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')

  B.screen = (root, sc, cx) => {
    const c = cx.clip(sc.clip)
    const { W, H, u, portrait } = cx
    const cw = c ? c.w : 1920, ch = c ? c.h : 1080, aspect = cw / ch
    const log = (c && c.events) || null
    const kind = sc.frame || (log && log.mobile ? 'phone' : 'browser')
    const hasText = !!(sc.headline || sc.text || sc.step)

    let text = null, stepEl = null, ws = [], body = null
    if (hasText) {
      text = el('div', 'icp-show-text', root); text.dataset.c = ''
      if (sc.step) stepEl = el('div', 'icp-step', text, /^\d+$/.test(String(sc.step)) ? 'Step ' + String(sc.step).padStart(2, '0') : sc.step)
      const h = sc.headline ? el('h2', 'icp-h', text) : null
      if (h) ws = words(h, sc.headline)
      body = sc.text ? el('p', 'icp-p', text, sc.text) : null
      Object.assign(text.style, { left: W * 0.08 + 'px', width: W * 0.84 + 'px', top: (portrait ? H * 0.07 : H * 0.055) + 'px', gap: 16 * u + 'px' })
      if (h) { h.style.width = '100%'; fit(h, (portrait ? 76 : 60) * u, 36 * u, H * (portrait ? 0.12 : 0.085)) }
      if (body) { body.style.maxWidth = (portrait ? W * 0.84 : 1200 * u) + 'px'; body.style.fontSize = 30 * u + 'px' }
    }
    const bgMode = sc.backdrop && sc.backdrop !== 'auto' ? sc.backdrop : (kind === 'macos' ? 'gradient' : 'none')
    const platePad = bgMode !== 'none' ? 32 * u : 0
    const capClear = !portrait && captionStyle(cx.project) !== 'off' ? 68 * u : 0
    const textH = text ? text.offsetHeight + (portrait ? H * 0.07 : H * 0.048) + 32 * u + platePad : platePad
    const isWindow = kind === 'browser' || kind === 'macos'
    const chromeH = isWindow ? 50 * u : 0
    const bezel = kind === 'phone' ? 16 * u : 0
    const availW = W * (portrait ? 0.9 : hasText ? 0.78 : 0.855) - platePad * 2
    const availH = H - textH - H * (hasText ? 0.055 : 0.09) - platePad - capClear
    let vw = availW - bezel * 2, vh = vw / aspect
    if (vh + chromeH + bezel * 2 > availH) { vh = availH - chromeH - bezel * 2; vw = vh * aspect }
    const fw = vw + bezel * 2, fh = vh + chromeH + bezel * 2
    const cym = textH + availH / 2 + (hasText ? 0 : H * 0.005)
    const stage = el('div', 'icp-stage3d', root)
    Object.assign(stage.style, { left: W / 2 - fw / 2 + 'px', top: cym - fh / 2 + 'px', width: fw + 'px', height: fh + 'px' })
    const glow = el('div', 'icp-glow', stage)
    if (bgMode !== 'none') { const plate = el('div', 'icp-backdrop', stage); plate.dataset.bg = bgMode }
    const frame = el('div', 'icp-frame', stage); frame.dataset.kind = kind
    let pillText = null
    if (isWindow) {
      const bar = el('div', 'icp-chrome', frame); bar.style.height = chromeH + 'px'
      el('i', '', bar); el('i', '', bar); el('i', '', bar)
      const nav = el('div', 'icp-nav', bar); svg('M15 6l-6 6 6 6', '', nav); svg('M9 6l6 6-6 6', '', nav)
      const pill = el('span', '', bar); svg(ICONS.lock, '', pill)
      pillText = document.createTextNode(shortUrl(sc.url || (log && log.url) || cx.project.url || cx.project.title || ''))
      pill.appendChild(pillText)
    }
    if (kind === 'none') frame.style.borderRadius = 22 * u + 'px'
    const view = el('div', 'icp-view', frame)
    Object.assign(view.style, { left: bezel + 'px', top: chromeH + bezel + 'px', width: vw + 'px', height: vh + 'px' })
    if (kind === 'phone') { view.style.borderRadius = 38 * u + 'px'; const isl = el('div', 'icp-island', frame); isl.style.top = bezel + 14 * u + 'px' }
    const film = el('div', 'icp-film', view)
    Object.assign(film.style, { width: vw + 'px', height: vh + 'px' })
    let media = null
    if (c && c.seq) media = el('img', '', film)
    else if (c && c.video) {
      media = el('video', '', film)
      Object.assign(media, { muted: true, playsInline: true, preload: 'metadata', src: c.video })
      media.setAttribute('muted', ''); media.setAttribute('playsinline', '')
    }
    el('div', 'icp-shine', view)

    const mobile = !!(log && log.mobile)
    const showCursor = sc.cursor !== false && log && log.cursor && log.cursor.length > 1
    const pointer = showCursor && !mobile ? el('div', 'icp-cursor', film) : null
    if (pointer) svg(ICONS.cursor, '', pointer, true)
    const tap = log && (mobile || sc.cursor !== false) ? el('div', mobile ? 'icp-tap' : 'icp-ripple', film) : null
    const callout = el('div', 'icp-callout', view); callout.style.display = 'none'

    const events = (log && log.events) || []
    const clicks = events.filter(e => e.type === 'click' && e.x != null)
    const breakAfter = t => { const b = events.find(e => (e.type === 'scroll' || e.type === 'navigate') && e.t > t + 0.05); return b ? b.t : 1e9 }
    const labelled = events.filter(e => e.label && e.x != null).map(e => ({ ...e, until: Math.min((e.t1 || e.t) + 1.4, breakAfter(e.t) - 0.1) }))
    const navs = events.filter(e => e.type === 'navigate' && e.url)
    const crop = sc.crop && sc.crop.w > 0 && sc.crop.h > 0 ? sc.crop : null
    const base = crop ? { k: clamp(1 / Math.max(crop.w, crop.h), 1, 3), x: crop.x + crop.w / 2, y: crop.y + crop.h / 2 } : { k: 1, x: 0.5, y: 0.5 }
    const zoom = sc.zoom == null ? 'auto' : sc.zoom
    const keys = zoom === 'off' || !events.length ? [{ t: -1e9, ...base }] : cameraKeys(events, base, typeof zoom === 'number' ? Math.max(zoom, 1.05) : 1.9)
    const length = c ? c.duration : sc.duration
    const t0 = Math.min((sc.trim && sc.trim.start) || 0, Math.max(0, length - 0.5))
    const t1 = Math.max(t0 + 0.5, Math.min((sc.trim && sc.trim.end) || length, length))
    const speed = sc.speed || 1
    const tip = 40 * u * (5 / 24), tipY = 40 * u * (3 / 24)

    // live preview: a <video> that plays while the timeline runs and seeks while scrubbing
    let lastWall = 0, lastCt = -1, idle = null, disposed = false
    function pauseVideo() {
      clearTimeout(idle); idle = null
      if (media && c && c.video) media.pause()
    }
    function syncVideo(ct) {
      if (disposed) return
      const now = performance.now(), dc = ct - lastCt, dt = (now - lastWall) / 1000
      const running = lastCt >= 0 && dc > 0 && dc < 0.3 && dt < 0.3
      lastWall = now; lastCt = ct
      if (running) {
        if (Math.abs(media.currentTime - ct) > 0.3) media.currentTime = ct
        media.playbackRate = speed
        if (media.paused) media.play().catch(() => {})
        clearTimeout(idle); idle = setTimeout(() => { if (!disposed) media.pause() }, 200)
      } else {
        media.pause()
        if (Math.abs(media.currentTime - ct) > 0.03) media.currentTime = ct
      }
    }

    const update = t => {
      if (stepEl) rise(stepEl, t, 0.1, 22 * u)
      const done = ws.length ? reveal(ws, t, 0.2, 0.05, 0.85) : 0.2
      if (body) rise(body, t, Math.min(done, 1.0), 26 * u)
      const ct = Math.min(t1 - 1 / 30, t0 + Math.max(0, t) * speed)
      // the device arrives with a short 3D settle, then holds still so the recording reads
      const inP = seg(t, 0, 1.1)
      const cam = cameraAt(keys, ct)
      const k = Math.max(1, cam.k)
      const deep = clamp((k - 1) / 0.8)
      put(frame, { o: clamp(t / 0.3), y: (1 - inP) * 160 * u, rx: lerp(22, 0, inP), s: lerp(0.9, 1, inP) * (1 + 0.025 * deep) })
      put(glow, { o: 0.75 * inP + 0.25 * deep, s: 1 + 0.03 * Math.sin(t * 0.8) })
      const cxp = clamp(cam.x, 0.5 / k, 1 - 0.5 / k), cyp = clamp(cam.y, 0.5 / k, 1 - 0.5 / k)
      const tx = vw / 2 - cxp * vw * k, ty = vh / 2 - cyp * vh * k
      film.style.transform = `translate3d(${r3(tx)}px,${r3(ty)}px,0) scale(${r3(k)})`
      // pixels
      if (media && c.seq) {
        const i = clamp(Math.round(ct * c.fps), 0, c.seq.count - 1)
        if (media.dataset.i !== String(i)) {
          media.dataset.i = String(i)
          media.src = c.seq.base + String(i + 1).padStart(6, '0') + '.jpg'
          if (media.decode) cx.hold(media.decode().catch(() => {}))
        }
      } else if (media && c.video && media.readyState !== undefined) {
        try { syncVideo(ct) } catch (e) { /* not seekable yet */ }
      }
      // url bar follows the pages the recording visits
      if (pillText && navs.length) {
        let url = log.url
        for (const n of navs) if (n.t <= ct + 0.1) url = n.url
        const label = shortUrl(url)
        if (pillText.data !== label) pillText.data = label
      }
      // pointer, press and ripple
      const lastClick = clicks.filter(e => e.t <= ct + 0.06 && breakAfter(e.t) > ct).pop()
      const since = lastClick ? ct - lastClick.t : 99
      if (pointer) {
        const pos = pathAt(log.cursor, ct)
        const press = 1 - 0.18 * Math.sin(Math.PI * clamp((since + 0.06) / 0.3))
        const size = press / Math.pow(k, 0.55)
        pointer.style.opacity = String(r3(clamp(t / 0.5)))
        pointer.style.transform = `translate3d(${r3(pos[1] * vw - tip * size)}px,${r3(pos[2] * vh - tipY * size)}px,0) scale(${r3(size)})`
      }
      if (tap) {
        const rp = clamp(since / (mobile ? 0.55 : 0.7))
        tap.style.opacity = String(r3(lastClick && rp < 1 ? (mobile ? 1 - rp * rp : 1 - rp) : 0))
        if (lastClick) tap.style.transform = `translate3d(${r3(lastClick.x * vw)}px,${r3(lastClick.y * vh)}px,0) scale(${r3((mobile ? 0.8 + 0.4 * rp : 0.3 + 1.2 * E.out(rp)) / Math.pow(k, 0.5))})`
      }
      // an optional label from the script appears beside the thing it names
      const lab = labelled.filter(e => e.t - 0.3 <= ct && ct <= e.until).pop()
      if (lab) {
        if (callout.textContent !== lab.label) callout.textContent = lab.label
        callout.style.display = 'block'
        const sx = tx + lab.x * vw * k, sy = ty + (lab.box ? lab.box[1] + lab.box[3] : lab.y) * vh * k
        callout.style.left = r3(clamp(sx - callout.offsetWidth / 2, 14 * u, vw - callout.offsetWidth - 14 * u)) + 'px'
        callout.style.top = r3(sy + 24 * u + callout.offsetHeight < vh ? sy + 24 * u : Math.max(12 * u, ty + (lab.box ? lab.box[1] : lab.y) * vh * k - callout.offsetHeight - 24 * u)) + 'px'
        const a = seg(ct, lab.t - 0.3, 0.45, E.out), b = 1 - seg(ct, lab.until - 0.3, 0.3, E.in)
        callout.style.opacity = String(r3(Math.min(a, b)))
        callout.style.transform = `translate3d(0,${r3((1 - a) * 14 * u)}px,0)`
      } else callout.style.display = 'none'
    }
    update.pauseVideo = pauseVideo
    update.dispose = () => { disposed = true; pauseVideo(); if (media && c && c.video) { media.removeAttribute('src'); media.load() } }
    return update
  }

  function gridFor(n, portrait) {
    if (portrait) return n <= 4 ? 1 : 2
    return n <= 3 ? n : n === 4 ? 2 : 3
  }

  B.features = (root, sc, cx) => {
    const { u, portrait } = cx
    const pad = el('div', 'icp-pad', root)
    if (!portrait && captionStyle(cx.project) !== 'off') pad.style.padding = `${92 * u}px ${120 * u}px ${138 * u}px`
    const h = sc.headline ? el('h2', 'icp-h', pad) : null, ws = h ? words(h, sc.headline) : []
    const sub = sc.text ? el('p', 'icp-p', pad, sc.text) : null
    const items = (sc.items || []).slice(0, 6), n = items.length
    const grid = el('div', 'icp-cards', pad)
    const cols = gridFor(n, portrait)
    grid.style.gridTemplateColumns = `repeat(${cols},minmax(0,1fr))`
    if (n <= 3 && !portrait) grid.dataset.big = ''
    const compact = portrait && n > 4
    const cards = items.map((it, i) => {
      const c = el('div', 'icp-card', grid)
      const ico = el('div', 'icp-ico', c)
      if (ICONS[it.icon]) svg(ICONS[it.icon], '', ico); else ico.textContent = String(i + 1).padStart(2, '0')
      el('h4', '', c, it.title || '')
      if (it.text) el('p', '', c, it.text)
      if (compact) c.style.padding = `${28 * u}px ${26 * u}px`
      return c
    })
    const allIn = 0.7 + n * 0.13 + 0.7
    return t => {
      const done = ws.length ? reveal(ws, t, 0.2, 0.05, 0.85) : 0
      if (sub) rise(sub, t, Math.min(done, 0.9), 26 * u)
      const span = Math.max(0.6, (sc.duration - allIn - 0.7) / Math.max(1, n))
      const pos = (t - allIn) / span
      cards.forEach((c, i) => {
        const at = 0.7 + i * 0.13, p = seg(t, at, 1.0)
        const active = t < allIn ? 0 : E.inOut(clamp(1 - Math.abs(pos - 0.5 - i) * 1.25 + 0.4))
        c.style.setProperty('--a', String(r3(active)))
        put(c, { o: clamp((t - at) / 0.4) * lerp(t < allIn ? 1 : 0.78, 1, active), y: (1 - p) * 70 * u - active * 8 * u, rx: (1 - p) * 22, s: lerp(1, 1.025, active) })
      })
    }
  }

  B.steps = (root, sc, cx) => {
    const { W, H, u, portrait } = cx
    const items = (sc.items || []).slice(0, 6), n = items.length
    const head = el('div', 'icp-show-text', root)
    const kick = sc.kicker ? el('div', 'icp-step', head, sc.kicker) : null
    const h = sc.headline ? el('h2', 'icp-h', head) : null, ws = h ? words(h, sc.headline) : []
    const sub = sc.text ? el('p', 'icp-p', head, sc.text) : null
    const list = el('div', 'icp-steps', root)
    if (portrait) {
      Object.assign(head.style, { left: W * 0.08 + 'px', width: W * 0.84 + 'px', top: H * 0.09 + 'px' })
      if (h) { h.style.width = '100%'; fit(h, 82 * u, 44 * u, H * 0.16) }
      Object.assign(list.style, { left: W * 0.08 + 'px', width: W * 0.84 + 'px', top: H * 0.3 + 'px', height: H * 0.56 + 'px' })
    } else {
      Object.assign(head.style, { left: W * 0.065 + 'px', width: W * 0.34 + 'px', top: '0', bottom: '0', justifyContent: 'center' })
      if (h) { h.style.width = '100%'; fit(h, 92 * u, 44 * u, H * 0.44) }
      Object.assign(list.style, { left: W * 0.48 + 'px', width: W * 0.45 + 'px', top: H * 0.1 + 'px', height: H * 0.8 + 'px' })
    }
    if (n <= 4) list.dataset.big = ''
    const line = el('div', 'icp-stepline', list), fill = el('b', '', line)
    const rows = items.map((it, i) => {
      const r = el('div', 'icp-srow', list)
      el('div', 'icp-snum', r, String(i + 1))
      const b = el('div', '', r); el('h4', '', b, it.title || ''); if (it.text) el('p', '', b, it.text)
      return r
    })
    if (n > 4) rows.forEach(r => { r.style.padding = `${12 * u}px 0` })
    // rail runs through the centres of the first and last number
    const mid = r => r.offsetTop + r.firstChild.offsetTop + r.firstChild.offsetHeight / 2
    const top = rows.length ? mid(rows[0]) : 0, bottom = rows.length ? mid(rows[n - 1]) : 0
    const numW = rows.length ? rows[0].firstChild.offsetWidth : 0
    Object.assign(line.style, { left: numW / 2 - 1.5 * u + 'px', top: top + 'px', height: Math.max(0, bottom - top) + 'px' })
    const first = 0.9, span = Math.max(0.7, (sc.duration - first - 1.0) / Math.max(1, n))
    return t => {
      if (kick) rise(kick, t, 0.15, 22 * u)
      const done = ws.length ? reveal(ws, t, 0.25, 0.055, 0.9) : 0
      if (sub) rise(sub, t, Math.min(done, 1.1), 26 * u)
      const prog = clamp((t - first) / (span * Math.max(1, n - 1) || 1))
      fill.style.transform = `scaleY(${r3(E.inOut(prog))})`
      rows.forEach((r, i) => {
        const at = first + i * span - 0.25, p = seg(t, at, 0.9)
        r.style.setProperty('--a', String(r3(seg(t, at + 0.15, 0.5, E.out))))
        put(r, { o: clamp((t - at) / 0.4), x: (1 - p) * 60 * u })
      })
    }
  }

  B.stats = (root, sc, cx) => {
    const { u, portrait } = cx
    const pad = el('div', 'icp-pad', root)
    if (!portrait && captionStyle(cx.project) !== 'off') pad.style.padding = `${92 * u}px ${120 * u}px ${138 * u}px`
    pad.style.alignItems = 'center'; pad.style.textAlign = 'center'
    const kick = sc.kicker ? el('div', 'icp-kicker', pad) : null
    if (kick) { el('i', '', kick); kick.appendChild(document.createTextNode(sc.kicker)) }
    const h = sc.headline ? el('h2', 'icp-h', pad) : null, ws = h ? words(h, sc.headline) : []
    if (h && kick) h.style.marginTop = 30 * u + 'px'
    const wrap = el('div', 'icp-stats', pad)
    const items = (sc.items || []).slice(0, 4)
    const size = (portrait ? 190 : items.length > 3 ? 150 : items.length > 2 ? 190 : 240) * u
    const nums = items.map(it => {
      const box = el('div', 'icp-stat', wrap), b = el('b', 'icp-acc', box)
      b.style.fontSize = size + 'px'
      const m = /^(\D*?)(\d[\d.,]*)(.*)$/.exec(String(it.value || ''))
      const raw = m ? m[2].replace(/,/g, '') : null, num = raw != null ? parseFloat(raw) : NaN
      const dec = raw && raw.includes('.') ? raw.split('.')[1].length : 0
      const fmt = v => (m[2].includes(',') ? Number(v.toFixed(dec)).toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }) : v.toFixed(dec))
      b.textContent = String(it.value || '')
      const label = el('span', '', box, it.label || '')
      return { box, b, label, set: p => { b.textContent = isFinite(num) ? m[1] + fmt(num * p) + m[3] : String(it.value || '') } }
    })
    return t => {
      if (kick) rise(kick, t, 0.15, 22 * u)
      if (ws.length) reveal(ws, t, 0.25, 0.05, 0.85)
      nums.forEach((nu, i) => {
        const at = 0.7 + i * 0.22
        put(nu.box, { o: clamp((t - at) / 0.4), y: (1 - seg(t, at, 1.0)) * 60 * u })
        nu.set(seg(t, at + 0.1, 1.7, E.expo))
        nu.label.style.opacity = String(r3(seg(t, at + 0.5, 0.6, E.out)))
      })
    }
  }

  B.quote = (root, sc, cx) => {
    const { u, H, portrait } = cx
    const box = el('div', 'icp-quote', root)
    const mark = el('div', 'icp-qmark', box, '“')
    const h = el('blockquote', 'icp-h', box), ws = words(h, sc.quote || sc.headline)
    fit(h, (portrait ? 92 : 124) * u, 40 * u, H * (portrait ? 0.42 : 0.46))
    const who = sc.author ? el('div', 'icp-author', box) : null
    if (who) { el('b', '', who, sc.author); if (sc.role) el('span', '', who, sc.role) }
    return t => {
      put(mark, { o: seg(t, 0.1, 0.6, E.out), s: lerp(0.6, 1, seg(t, 0.1, 1.0, E.back)), y: 0 })
      mark.style.transformOrigin = '0 100%'
      const done = reveal(ws, t, 0.35, 0.045, 0.85)
      if (who) rise(who, t, Math.min(done, 2.2), 24 * u)
    }
  }

  B.statement = (root, sc, cx) => {
    const { u, H, portrait } = cx
    const box = el('div', 'icp-state', root)
    const kick = sc.kicker ? el('div', 'icp-step', box, sc.kicker) : null
    const h = el('h2', 'icp-h', box), ws = words(h, sc.headline)
    fit(h, (portrait ? 150 : 200) * u, 60 * u, H * (portrait ? 0.5 : 0.6))
    const sub = sc.text ? el('p', 'icp-p', box, sc.text) : null
    if (sub) { sub.style.fontSize = 40 * u + 'px'; sub.style.marginTop = 40 * u + 'px'; sub.style.maxWidth = 1250 * u + 'px' }
    return t => {
      if (kick) rise(kick, t, 0.15, 22 * u)
      const done = reveal(ws, t, 0.3, 0.085, 1.0)
      if (sub) rise(sub, t, Math.min(done, 1.8), 30 * u)
    }
  }

  function highlightLine(line, parent) {
    const node = el('div', 'icp-line', parent)
    const rules = [['c', /^(#|\/\/).*$/], ['s', /^("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)/],
      ['k', /^(?:const|let|var|function|return|import|from|export|default|async|await|if|else|for|while|class|new|def|in|of|try|catch|with|as|pip|npm|npx|git|cd|curl|hermes)\b/],
      ['n', /^\d[\d._]*/], ['f', /^[A-Za-z_$][\w$]*(?=\()/]]
    let rest = line, plain = ''
    const flush = () => { if (plain) { node.appendChild(document.createTextNode(plain)); plain = '' } }
    if (/^\$ /.test(rest)) { el('span', 'pr', node, '$ '); rest = rest.slice(2) }
    while (rest) {
      let hit = null
      for (const [cls, re] of rules) { const m = re.exec(rest); if (m) { hit = [cls, m[0]]; break } }
      if (hit) { flush(); el('span', hit[0], node, hit[1]); rest = rest.slice(hit[1].length) }
      else { const m = /^[A-Za-z_$][\w$]*|^\s+|^./.exec(rest); plain += m[0]; rest = rest.slice(m[0].length) }
    }
    flush()
    return node
  }

  B.code = (root, sc, cx) => {
    const { W, H, u, portrait } = cx
    const lines = String(sc.code || '').replace(/\t/g, '  ').split('\n').slice(0, 18)
    const hasText = !!(sc.headline || sc.text)
    let head = null, ws = [], sub = null
    if (hasText) {
      head = el('div', 'icp-show-text', root)
      const h = sc.headline ? el('h2', 'icp-h', head) : null
      if (h) ws = words(h, sc.headline)
      sub = sc.text ? el('p', 'icp-p', head, sc.text) : null
      if (portrait) {
        head.dataset.c = ''
        Object.assign(head.style, { left: W * 0.08 + 'px', width: W * 0.84 + 'px', top: H * 0.09 + 'px' })
        if (h) { h.style.width = '100%'; fit(h, 80 * u, 42 * u, H * 0.14) }
      } else {
        Object.assign(head.style, { left: W * 0.065 + 'px', width: W * 0.3 + 'px', top: '0', bottom: '0', justifyContent: 'center' })
        if (h) { h.style.width = '100%'; fit(h, 88 * u, 44 * u, H * 0.42) }
      }
    }
    const longest = Math.max(20, ...lines.map(l => l.length))
    const room = portrait ? W * 0.88 : hasText ? W * 0.54 : W * 0.76
    const fs = clamp((room - 90 * u) / (longest * 0.602), 18 * u, (portrait ? 32 : 42) * u)
    const ww = clamp(longest * fs * 0.602 + 110 * u, Math.min(room, W * 0.4), room)
    const wh = 60 * u + 68 * u + lines.length * fs * 1.62
    const win = el('div', 'icp-win', root)
    const left = portrait || !hasText ? (W - ww) / 2 : W * 0.41 + (room - ww) / 2
    const top = portrait && hasText ? H * 0.34 : (H - wh) / 2
    Object.assign(win.style, { left: left + 'px', top: top + 'px', width: ww + 'px', height: wh + 'px' })
    const bar = el('div', 'icp-chrome', win); el('i', '', bar); el('i', '', bar); el('i', '', bar); el('span', '', bar, sc.title || 'terminal')
    const body = el('div', 'icp-code', win); body.style.fontSize = fs + 'px'
    const terminal = lines.some(l => /^\$ /.test(l))
    const nodes = lines.map(l => highlightLine(l, body))
    const caret = el('div', 'icp-caret', body)
    // schedule: typed lines take time per character; terminal output lines land at once
    const typed = lines.map(l => !terminal || /^\$ /.test(l))
    const cost = lines.map((l, i) => (typed[i] ? Math.max(4, l.length) : 5))
    const total = cost.reduce((s, c) => s + c, 0) || 1
    const budget = Math.max(1.2, sc.duration - 2.2)
    let acc = 0
    const sched = cost.map(c => { const at = 0.8 + (acc / total) * budget; acc += c; return [at, (c / total) * budget] })
    return t => {
      const done = ws.length ? reveal(ws, t, 0.25, 0.055, 0.9) : 0
      if (sub) rise(sub, t, Math.min(done, 1.1), 26 * u)
      const p = seg(t, 0.1, 1.3)
      put(win, { o: clamp(t / 0.35), y: (1 - p) * 120 * u, s: lerp(0.94, 1, p) * (1 + 0.02 * clamp(t / sc.duration)) })
      let ci = 0, cch = 0
      nodes.forEach((n, i) => {
        const [at, dur] = sched[i], len = lines[i].length
        const q = clamp((t - at) / dur)
        if (typed[i]) {
          const chars = Math.floor(q * len + 1e-6)
          n.style.clipPath = `inset(0 calc(100% - ${chars}ch) 0 0)`
          n.style.opacity = t >= at ? '1' : '0'
          if (t >= at) { ci = i; cch = chars }
        } else {
          n.style.clipPath = 'none'; n.style.opacity = String(r3(seg(t, at, 0.25, E.out)))
          if (t >= at) { ci = i; cch = len }
        }
      })
      caret.style.transform = `translate3d(calc(${40 * u}px + ${cch}ch),${r3(34 * u + ci * fs * 1.62)}px,0)`
      caret.style.left = '0'; caret.style.top = fs * 0.2 + 'px'
      caret.style.opacity = t < 0.8 ? '0' : (Math.floor(t * 2.2) % 2 ? '0.25' : '0.9')
    }
  }

  B.photo = (root, sc, cx) => {
    const { u } = cx
    const a = cx.asset(sc.image)
    const box = el('div', 'icp-photo', root)
    const img = a ? Object.assign(el('img', '', box), { src: a.url }) : null
    if (img && sc.position) img.style.objectPosition = sc.position
    el('div', 'icp-scrim', box)
    const text = el('div', 'icp-photo-text', box)
    const kick = sc.kicker ? el('div', 'icp-kicker', text) : null
    if (kick) { el('i', '', kick); kick.appendChild(document.createTextNode(sc.kicker)) }
    const h = sc.headline ? el('h2', 'icp-h', text) : null, ws = h ? words(h, sc.headline) : []
    if (h) { h.style.width = '100%'; fit(h, 128 * u, 52 * u, cx.H * 0.34) }
    const sub = sc.text ? el('p', 'icp-p', text, sc.text) : null
    return t => {
      const q = clamp(t / sc.duration)
      box.style.opacity = String(r3(seg(t, 0, 0.7, E.out)))
      if (img) img.style.transform = `scale(${r3(1.16 - 0.1 * E.out(q))}) translate3d(${r3(-1.2 * q)}%,${r3(-0.8 * q)}%,0)`
      if (kick) rise(kick, t, 0.4, 24 * u)
      const done = ws.length ? reveal(ws, t, 0.55, 0.06, 0.95) : 0.6
      if (sub) rise(sub, t, Math.min(done, 1.5), 28 * u)
    }
  }

  B.gallery = (root, sc, cx) => {
    const { W, H, u, portrait } = cx
    const imgs = (sc.images || []).map(n => cx.asset(n)).filter(Boolean)
    const hasText = !!(sc.headline || sc.text)
    const wall = el('div', 'icp-wall', root)
    const tw = (portrait ? 430 : 600) * u, th = tw * 0.64, cols = portrait ? 3 : 4, per = 5
    const colEls = []
    for (let c = 0; c < cols; c++) {
      const col = el('div', 'icp-col', wall)
      for (let r = 0; r < per; r++) {
        const a = imgs.length ? imgs[(c * 2 + r) % imgs.length] : null
        const tile = el('div', 'icp-tile', col)
        Object.assign(tile.style, { width: tw + 'px', height: th + 'px' })
        if (a) el('img', '', tile).src = a.url
      }
      colEls.push(col)
    }
    const wallW = cols * tw + (cols - 1) * 34 * u, wallH = per * th + (per - 1) * 34 * u
    wall.style.margin = `${-wallH / 2}px 0 0 ${-wallW / 2}px`
    let text = null, ws = [], sub = null
    if (hasText) {
      el('div', 'icp-wallscrim', root)
      text = el('div', 'icp-walltext', root)
      const kick = sc.kicker ? el('div', 'icp-step', text, sc.kicker) : null
      const h = sc.headline ? el('h2', 'icp-h', text) : null
      if (h) { ws = words(h, sc.headline); h.style.width = '100%'; fit(h, 104 * u, 48 * u, H * 0.4) }
      sub = sc.text ? el('p', 'icp-p', text, sc.text) : null
      text._kick = kick
    }
    const shift = hasText && !portrait ? W * 0.2 : 0
    return t => {
      const p = seg(t, 0, 1.8)
      wall.style.opacity = String(r3(seg(t, 0, 0.8, E.out)))
      wall.style.transform = `translate3d(${r3(shift)}px,${r3(portrait && hasText ? -H * 0.12 : 0)}px,0) perspective(${r3(3000 * u)}px) rotateX(${r3(lerp(62, 46, p))}deg) rotateZ(${r3(lerp(-34, -24, p))}deg) scale(${r3(lerp(1.3, 1.08, p))})`
      colEls.forEach((col, i) => { col.style.transform = `translate3d(0,${r3((i % 2 ? -1 : 1) * (60 * u + t * 26 * u) - (i % 2 ? 0 : 120 * u))}px,0)` })
      if (text && text._kick) rise(text._kick, t, 0.3, 22 * u)
      const done = ws.length ? reveal(ws, t, 0.45, 0.06, 0.95) : 0
      if (sub) rise(sub, t, Math.min(done, 1.4), 28 * u)
    }
  }

  /* ---------- kinetic captions helpers ---------- */
  function captionStyle(project) {
    const raw = project && project.captions
    if (!raw || raw === 'off' || raw === 'none') return 'off'
    if (raw === true || raw === 'on') return 'clean'
    if (typeof raw === 'object') return captionStyle({ captions: raw.style || (raw.enabled === false ? 'off' : 'clean') })
    return CAPTION_STYLES.includes(raw) ? raw : 'clean'
  }
  function estimateWords(text, dur) {
    const tokens = String(text || '').replace(/\*/g, '').trim().split(/\s+/).filter(Boolean)
    if (!tokens.length || dur <= 0) return []
    const weights = tokens.map(tok => {
      const al = (tok.match(/[A-Za-z0-9]/g) || []).length
      let w = Math.max(2, al)
      if (/[,;:]$/.test(tok)) w += 1.6
      else if (/[.!?]$/.test(tok)) w += 3.0
      return w
    })
    const totalW = weights.reduce((a, b) => a + b, 0) || 1
    const pad = Math.min(0.04, dur * 0.05), usable = Math.max(0.02, dur - 2 * pad)
    let cur = pad
    return tokens.map((word, i) => {
      const span = usable * (weights[i] / totalW)
      const start = r3(cur), end = r3(Math.min(dur, Math.max(start + 0.01, cur + span)))
      cur += span
      return { word, start, end }
    })
  }
  function buildCaptionChunks(project, sc, portrait) {
    const line = sc && sc.narration ? String(sc.narration).trim() : ''
    if (!line) return []
    const audioMeta = project && project.narration_audio && project.narration_audio[sc.id]
    const rawWords = (audioMeta && Array.isArray(audioMeta.words) && audioMeta.words.length)
      ? audioMeta.words
      : estimateWords(line, Math.max(0.8, (sc.duration || 3) - 0.7))
    const offset = (audioMeta && typeof audioMeta.offset === 'number') ? audioMeta.offset : 0.35
    const shifted = rawWords.map(w => ({ word: String(w.word || ''), start: Number(w.start || 0) + offset, end: Number(w.end || 0) + offset })).filter(w => w.word)
    const maxWords = portrait ? 4 : 7, maxChars = portrait ? 26 : 46
    const chunks = []
    let cur = [], chars = 0
    for (const w of shifted) {
      const nextChars = chars + (cur.length ? 1 : 0) + w.word.length
      if (cur.length && (cur.length >= maxWords || nextChars > maxChars)) {
        chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end })
        cur = []; chars = 0
      }
      cur.push(w); chars += (cur.length > 1 ? 1 : 0) + w.word.length
      if (/[.!?]$/.test(w.word) && cur.length >= 2) {
        chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end })
        cur = []; chars = 0
      }
    }
    if (cur.length) chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end })
    return chunks
  }

  /* ---------- reusable clip/image player helper (broll + split) ---------- */
  function createMediaDriver(parent, c, imgAsset, holder, cx) {
    let media = null
    if (c && c.seq) media = el('img', '', parent)
    else if (c && c.video) {
      media = el('video', '', parent)
      Object.assign(media, { muted: true, playsInline: true, preload: 'metadata', src: c.video, loop: true })
      media.setAttribute('muted', ''); media.setAttribute('playsinline', '')
    } else if (imgAsset && imgAsset.url) {
      media = el('img', '', parent)
      media.src = imgAsset.url
      if (holder && holder.position) media.style.objectPosition = holder.position
    }
    const length = c ? Math.max(0.5, c.duration || 4) : 0
    const t0 = c ? Math.min((holder && holder.trim && holder.trim.start) || 0, Math.max(0, length - 0.5)) : 0
    const t1 = c ? Math.max(t0 + 0.5, Math.min((holder && holder.trim && holder.trim.end) || length, length)) : 0
    const span = Math.max(0.5, t1 - t0)
    const speed = (holder && holder.speed) || 1
    let lastWall = 0, lastCt = -1, idle = null, disposed = false
    function pauseVideo() {
      clearTimeout(idle); idle = null
      if (media && c && c.video) media.pause()
    }
    function seek(t) {
      if (!media || !c) return
      const ct = t0 + ((Math.max(0, t) * speed) % span)
      if (c.seq) {
        const i = clamp(Math.round(ct * c.fps), 0, c.seq.count - 1)
        if (media.dataset.i !== String(i)) {
          media.dataset.i = String(i)
          media.src = c.seq.base + String(i + 1).padStart(6, '0') + '.jpg'
          if (media.decode) cx.hold(media.decode().catch(() => {}))
        }
      } else if (c.video && media.readyState !== undefined) {
        if (disposed) return
        try {
          const now = performance.now(), dc = ct - lastCt, dt = (now - lastWall) / 1000
          const running = lastCt >= 0 && dc > 0 && dc < 0.3 && dt < 0.3
          lastWall = now; lastCt = ct
          if (running) {
            if (Math.abs(media.currentTime - ct) > 0.3) media.currentTime = ct
            media.playbackRate = speed
            if (media.paused) media.play().catch(() => {})
            clearTimeout(idle); idle = setTimeout(() => { if (!disposed) media.pause() }, 200)
          } else {
            media.pause()
            if (Math.abs(media.currentTime - ct) > 0.03) media.currentTime = ct
          }
        } catch (e) { /* not seekable yet */ }
      }
    }
    function dispose() {
      disposed = true; pauseVideo()
      if (media && c && c.video) { media.removeAttribute('src'); media.load() }
    }
    return { media, seek, pauseVideo, dispose }
  }

  B.broll = (root, sc, cx) => {
    const { u, H, portrait } = cx
    const box = el('div', 'icp-broll', root)
    const wrap = el('div', 'icp-broll-media', box)
    const c = sc.clip ? cx.clip(sc.clip) : null
    const a = !c && sc.image ? cx.asset(sc.image) : null
    const driver = createMediaDriver(wrap, c, a, sc, cx)
    const scrim = sc.scrim || 'dark'
    if (scrim === 'dark') el('div', 'icp-scrim', box)
    else if (scrim === 'subtle') el('div', 'icp-scrim-subtle', box)
    const hasText = !!(sc.kicker || sc.headline || sc.text)
    let kick = null, ws = [], sub = null
    if (hasText) {
      const text = el('div', 'icp-broll-text', box)
      if (captionStyle(cx.project) !== 'off' && sc.narration) text.dataset.lifted = ''
      if (sc.kicker) { kick = el('div', 'icp-kicker', text); el('i', '', kick); kick.appendChild(document.createTextNode(sc.kicker)) }
      if (sc.headline) { const h = el('h2', 'icp-h', text); ws = words(h, sc.headline); h.style.width = '100%'; fit(h, (portrait ? 96 : 118) * u, 46 * u, H * 0.3) }
      if (sc.text) sub = el('p', 'icp-p', text, sc.text)
    }
    const motion = sc.motion || 'ken-burns'
    const update = t => {
      const q = clamp(t / Math.max(0.5, sc.duration))
      box.style.opacity = String(r3(seg(t, 0, 0.55, E.out)))
      driver.seek(t)
      let s = 1, dx = 0, dy = 0
      if (motion === 'ken-burns') { s = lerp(1.04, 1.14, E.inOut(q)); dx = lerp(-1.2, 1.2, q); dy = lerp(-0.8, 0.8, q) }
      else if (motion === 'zoom-in') { s = lerp(1.0, 1.14, E.out(q)) }
      else if (motion === 'zoom-out') { s = lerp(1.14, 1.01, E.out(q)) }
      else if (motion === 'drift-left') { s = 1.09; dx = lerp(2.2, -2.2, q) }
      else if (motion === 'drift-right') { s = 1.09; dx = lerp(-2.2, 2.2, q) }
      wrap.style.transform = `scale(${r3(s)}) translate3d(${r3(dx)}%,${r3(dy)}%,0)`
      if (kick) rise(kick, t, 0.25, 22 * u)
      const done = ws.length ? reveal(ws, t, 0.38, 0.055, 0.9) : 0.45
      if (sub) rise(sub, t, Math.min(done, 1.3), 26 * u)
    }
    update.pauseVideo = driver.pauseVideo
    update.dispose = driver.dispose
    return update
  }

  function renderMarkedText(parent, text, needle) {
    parent.textContent = ''
    const marks = []
    const raw = String(text || '')
    if (needle && raw.toLowerCase().includes(String(needle).toLowerCase())) {
      const low = raw.toLowerCase(), nlow = String(needle).toLowerCase()
      const idx = low.indexOf(nlow), end = idx + nlow.length
      if (idx > 0) parent.appendChild(document.createTextNode(raw.slice(0, idx)))
      marks.push(el('span', 'icp-mark', parent, raw.slice(idx, end)))
      if (end < raw.length) parent.appendChild(document.createTextNode(raw.slice(end)))
      return marks
    }
    if (/\*[^*\n]+\*/.test(raw)) {
      raw.split(/(\*[^*\n]+\*)/).forEach(part => {
        if (/^\*[^*]+\*$/.test(part)) marks.push(el('span', 'icp-mark', parent, part.slice(1, -1)))
        else if (part) parent.appendChild(document.createTextNode(part))
      })
      return marks
    }
    parent.appendChild(document.createTextNode(raw))
    return marks
  }

  B.news_card = (root, sc, cx) => {
    const { u } = cx
    const wrap = el('div', 'icp-nwrap', root)
    const kick = sc.kicker ? el('div', 'icp-kicker', wrap) : null
    if (kick) { el('i', '', kick); kick.appendChild(document.createTextNode(sc.kicker)) }
    const card = el('div', 'icp-ncard', wrap)
    const head = el('div', 'icp-nhead', card)
    const src = el('div', 'icp-nsrc', head)
    el('i', '', src)
    src.appendChild(document.createTextNode(sc.source || shortUrl(sc.url) || cx.project.brand || 'Source'))
    if (sc.badge) el('span', 'icp-nbadge', head, sc.badge)
    if (sc.date) el('span', 'icp-ndate', head, sc.date)
    const imgAsset = sc.image ? cx.asset(sc.image) : null
    const body = el('div', 'icp-nbody', card)
    if (imgAsset) body.dataset.img = ''
    let shotImg = null
    if (imgAsset) {
      const shot = el('div', 'icp-nshot', body)
      shotImg = Object.assign(el('img', '', shot), { src: imgAsset.url })
    }
    const copy = el('div', 'icp-ncopy', body)
    let marks = []
    const h = sc.headline ? el('h2', 'icp-h', copy) : null
    if (h) {
      if (!sc.excerpt && (sc.highlight || /\*[^*\n]+\*/.test(sc.headline))) {
        marks = marks.concat(renderMarkedText(h, sc.headline, sc.highlight))
      } else {
        words(h, sc.headline)
      }
    }
    const ex = sc.excerpt ? el('p', 'icp-nexcerpt', copy) : null
    if (ex) {
      marks = marks.concat(renderMarkedText(ex, sc.excerpt, sc.highlight))
    }
    if (!marks.length && h && sc.highlight) {
      marks = marks.concat(renderMarkedText(h, sc.headline, sc.highlight))
    }
    const foot = sc.url ? el('div', 'icp-nfoot', card) : null
    if (foot) { svg(ICONS.link, '', foot); foot.appendChild(document.createTextNode(shortUrl(sc.url))) }
    return t => {
      if (kick) rise(kick, t, 0.1, 20 * u)
      const p = seg(t, 0.12, 1.1)
      put(card, { o: clamp(t / 0.35), y: (1 - p) * 70 * u, s: lerp(0.94, 1, p) })
      if (shotImg) {
        const q = clamp(t / Math.max(1, sc.duration))
        shotImg.style.transform = `scale(${r3(lerp(1.02, 1.09, q))})`
      }
      const sweep = seg(t, 0.85, 0.9, E.inOut)
      marks.forEach((m, i) => {
        const mp = seg(t, 0.85 + i * 0.25, 0.85, E.inOut)
        m.style.backgroundSize = `${r3(mp * 100)}% 100%`
      })
      void sweep
    }
  }

  B.split = (root, sc, cx) => {
    const { u, portrait } = cx
    const wrap = el('div', 'icp-swrap', root)
    let kick = null, ws = []
    if (sc.kicker || sc.headline) {
      const head = el('div', 'icp-shead', wrap)
      if (sc.kicker) { kick = el('div', 'icp-kicker', head); el('i', '', kick); kick.appendChild(document.createTextNode(sc.kicker)) }
      if (sc.headline) { const h = el('h2', 'icp-h', head); ws = words(h, sc.headline) }
    }
    const grid = el('div', 'icp-split', wrap)
    if (!portrait && typeof sc.ratio === 'number') {
      grid.style.gridTemplateColumns = `${r3(sc.ratio)}fr ${r3(1 - sc.ratio)}fr`
    }
    const drivers = []
    const buildPanel = (panel, idx) => {
      const box = el('div', 'icp-panel', grid)
      if (panel.accent && /^#[0-9a-f]{6}$/i.test(panel.accent)) {
        box.style.setProperty('--accent', panel.accent)
      }
      const c = panel.clip ? cx.clip(panel.clip) : null
      const a = !c && panel.image ? cx.asset(panel.image) : null
      const hasVisual = !!(c || a)
      let driver = null
      if (hasVisual) {
        box.dataset.visual = ''
        const pm = el('div', 'icp-pmedia', box)
        driver = createMediaDriver(pm, c, a, panel, cx)
        drivers.push(driver)
        el('div', 'icp-pmedia-scrim', box)
      }
      if (panel.label) el('div', 'icp-plabel', box, panel.label)
      const content = el('div', 'icp-pcontent', box)
      if (panel.title) el('div', 'icp-ptitle', content, panel.title)
      if (panel.text) el('p', 'icp-p', content, panel.text)
      const metricNodes = []
      if (panel.items && panel.items.length) {
        const list = el('div', 'icp-pitems', content)
        panel.items.slice(0, 4).forEach(it => {
          const row = el('div', 'icp-pitem', list)
          if (it.value) el('b', '', row, it.value)
          const txt = el('div', '', row)
          if (it.title || it.label) el('strong', '', txt, it.title || it.label)
          if (it.text) el('span', '', txt, it.text)
          metricNodes.push(row)
        })
      }
      return { box, driver, metricNodes, idx }
    }
    const p1 = buildPanel(sc.left || {}, 0)
    const p2 = buildPanel(sc.right || {}, 1)
    const divEl = sc.divider ? el('div', 'icp-split-div', grid, sc.divider) : null

    const update = t => {
      if (kick) rise(kick, t, 0.1, 20 * u)
      if (ws.length) reveal(ws, t, 0.18, 0.055, 0.85)
      const q = clamp(t / Math.max(0.5, sc.duration))
      ;[p1, p2].forEach((p, i) => {
        const at = 0.2 + i * 0.22, ep = seg(t, at, 1.0)
        const off = (i === 0 ? -1 : 1) * (1 - ep) * 56 * u
        put(p.box, { o: clamp((t - at) / 0.35), x: portrait ? 0 : off, y: portrait ? off : 0, s: lerp(0.96, 1, ep) })
        if (p.driver) {
          p.driver.seek(t)
          if (p.driver.media) p.driver.media.style.transform = `scale(${r3(lerp(1.02, 1.1, q))})`
        }
        p.metricNodes.forEach((row, mi) => {
          const mat = at + 0.35 + mi * 0.16, mp = seg(t, mat, 0.75)
          put(row, { o: clamp((t - mat) / 0.3), y: (1 - mp) * 24 * u })
        })
      })
      if (divEl) {
        const dp = seg(t, 0.52, 0.7, E.back)
        divEl.style.opacity = String(r3(clamp((t - 0.52) / 0.25)))
        divEl.style.transform = `translate(-50%,-50%) scale(${r3(lerp(0.5, 1, dp))})`
      }
    }
    update.pauseVideo = () => drivers.forEach(d => d.pauseVideo())
    update.dispose = () => drivers.forEach(d => d.dispose())
    return update
  }

  /* ---------- mount ---------- */
  function mount(container, project, opts = {}) {
    const doc = container.ownerDocument
    ensureCss(doc)
    const [W, H] = SIZES[project.ratio] || SIZES['16:9']
    const pal = palette(project)
    const u = Math.min(W, H) / 1080
    const portrait = H > W
    const light = pal.mode === 'light'
    const stage = el('div', 'icp', null)
    stage.dataset.mode = pal.mode
    stage.dataset.ratio = project.ratio || '16:9'
    if (portrait) stage.dataset.portrait = ''
    if (pal.display === SERIF) stage.dataset.serif = ''
    // dark text on very bright accents (yellow, mint) keeps buttons readable
    const n = parseInt(pal.accent.slice(1), 16), lum = (0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255
    if (lum > 0.62) stage.dataset.contrast = 'dark'
    const vars = {
      '--u': u + 'px', '--bg': pal.bg, '--bgA': hexA(pal.bg, 0.86), '--surface': pal.surface, '--text': pal.text, '--muted': pal.muted,
      '--accent': pal.accent, '--accent2': pal.accent2, '--accentSoft': hexA(pal.accent, light ? 0.13 : 0.17), '--accentGlow': hexA(pal.accent, light ? 0.26 : 0.34),
      '--onAccent': lum > 0.62 ? '#0b0b0c' : '#ffffff',
      '--line': light ? 'rgba(20,18,10,.07)' : 'rgba(255,255,255,.06)', '--line2': light ? 'rgba(20,18,10,.13)' : 'rgba(255,255,255,.13)',
      '--glass': light ? 'rgba(255,255,255,.6)' : 'rgba(255,255,255,.05)', '--card': light ? hexA(pal.surface, 0.9) : hexA(pal.surface, 0.78),
      '--chrome': light ? '#eceef2' : '#1b1f2b', '--well': light ? '#ffffff' : '#0c0f17',
      '--sans': SANS, '--display': pal.display, '--mono': MONO
    }
    for (const k in vars) stage.style.setProperty(k, vars[k])
    Object.assign(stage.style, { width: W + 'px', height: H + 'px' })
    container.appendChild(stage)

    const blobs = el('div', 'icp-layer', stage)
    const grid = el('div', 'icp-layer icp-grid', stage)
    const scenesRoot = el('div', 'icp-layer', stage)
    const wipe = el('div', 'icp-wipe', stage)
    const vig = el('div', 'icp-layer icp-vig', stage)
    const grainEl = el('div', 'icp-layer icp-grain', stage)
    try { grainEl.style.backgroundImage = `url(${grain()})` } catch (e) { grainEl.remove() }
    void vig
    const brand = project.brand ? el('div', 'icp-brand', stage) : null
    if (brand) { el('i', '', brand); brand.appendChild(document.createTextNode(project.brand)) }
    const capMode = captionStyle(project)
    const cap = el('div', 'icp-cap', stage); cap.style.display = 'none'; cap.dataset.style = capMode
    const bar = project.progress === false ? null : el('div', 'icp-bar', stage)

    const assets = opts.assets || {}
    const meta = project.assets || {}
    const asset = name => (name && assets[name] ? { url: assets[name], w: (meta[name] || {}).width || 1600, h: (meta[name] || {}).height || 1000 } : null)
    // a clip is either a frame sequence on disk (export: exact frames) or a video URL (live preview)
    const clip = name => {
      const m = meta[name], src = assets[name]
      if (!name || !m || !src) return null
      return { w: m.width || 1920, h: m.height || 1080, duration: m.duration || 0, fps: m.fps || 30, events: m.events || null,
               seq: typeof src === 'object' ? src : null, video: typeof src === 'string' ? src : null }
    }
    // frames that are still decoding; export waits for them before each screenshot
    const busy = new Set()
    const hold = p => { if (p && p.then) { busy.add(p); p.then(() => busy.delete(p), () => busy.delete(p)) } }
    const st = starts(project), total = duration(project)
    const scenes = project.scenes.map((sc, index) => {
      const root = el('div', 'icp-scene', scenesRoot)
      root.style.display = 'block'
      const g = sc.design || {}
      // a scene may carry its own accent, so one video can change mood without changing theme
      if (/^#[0-9a-f]{6}$/i.test(g.accent || '')) {
        root.style.setProperty('--accent', g.accent)
        root.style.setProperty('--accent2', shiftHue(g.accent, 38))
        const n = parseInt(g.accent.slice(1), 16), lum = (0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255
        if (lum > 0.62) root.style.setProperty('--onAccent', '#0b0b0c')
      }
      let update = () => {}
      try { update = (B[sc.type] || B.statement)(root, sc, { W, H, u, portrait, asset, clip, hold, project, index }) || update }
      catch (err) { root.textContent = ''; if (opts.onError) opts.onError(err, index) }
      root.style.display = 'none'
      const chunks = capMode !== 'off' ? buildCaptionChunks(project, sc, portrait) : []
      return { root, update, sc, chunks }
    })

    const c1 = hexA(pal.accent, light ? 0.2 : 0.3), c2 = hexA(pal.accent2, light ? 0.16 : 0.24), c3 = hexA(pal.accent, light ? 0.1 : 0.14)
    function background(t, idx) {
      const a = t * 0.16 + idx * 0.9
      const x1 = 26 + 16 * Math.sin(a * 1.1), y1 = 24 + 13 * Math.cos(a * 0.9)
      const x2 = 76 + 14 * Math.cos(a * 0.8 + 1), y2 = 74 + 14 * Math.sin(a * 1.2 + 2)
      const x3 = 58 + 22 * Math.sin(a * 0.6 + 4), y3 = 16 + 10 * Math.cos(a * 0.7)
      blobs.style.background = `radial-gradient(circle at ${r3(x1)}% ${r3(y1)}%,${c1} 0,transparent 44%),radial-gradient(circle at ${r3(x2)}% ${r3(y2)}%,${c2} 0,transparent 46%),radial-gradient(circle at ${r3(x3)}% ${r3(y3)}%,${c3} 0,transparent 36%)`
      grid.style.backgroundPosition = `${r3((t * 7 * u) % (96 * u))}px ${r3((t * 4 * u) % (96 * u))}px`
    }

    const OUT = 0.45
    let current = -1
    function seek(time) {
      const t = clamp(time, 0, Math.max(0, total - 1e-4))
      const { index, local } = sceneAt(project, t)
      const blend = index + E.inOut(clamp(local / 1.2)) - 1
      background(t, blend)
      if (index !== current) {
        if (current >= 0 && scenes[current].update.pauseVideo) scenes[current].update.pauseVideo()
        scenes.forEach((s, i) => { s.root.style.display = i === index ? 'block' : 'none' })
        current = index
      }
      const s = scenes[index], d = s.sc.duration
      const tin = s.sc.transition || 'fade'
      const next = scenes[index + 1], tout = next ? next.sc.transition || 'fade' : 'end'
      s.update(local, d)
      let o = 1, x = 0, y = 0, k = 1
      if (index > 0 && local < 0.9) {
        const p = seg(local, 0, 0.9)
        if (tin === 'slide') { x += (1 - p) * W * 0.07; o *= clamp(local / 0.3) }
        else if (tin === 'zoom') { k *= lerp(0.9, 1, p); o *= clamp(local / 0.3) }
      }
      const q = E.in(clamp((local - (d - OUT)) / OUT))
      if (q > 0) {
        if (tout === 'fade') { o *= 1 - q; y -= 34 * u * q; k *= 1 + 0.015 * q }
        else if (tout === 'slide') { o *= 1 - q; x -= W * 0.09 * q }
        else if (tout === 'zoom') { o *= 1 - q; k *= 1 + 0.22 * q }
        else if (tout === 'end') { o *= 1 - q }
      }
      s.root.style.opacity = String(r3(o))
      s.root.style.transform = x || y || k !== 1 ? `translate3d(${r3(x)}px,${r3(y)}px,0) scale(${r3(k)})` : 'none'
      // per-scene art direction: offset, scale, tilt and an optional entrance
      const g = s.sc.design || {}
      if (g.x || g.y || g.scale || g.rotate || g.motion) {
        const ease = g.easing === 'linear' ? E.linear : g.easing === 'snappy' ? E.out : E.inOut
        let mx = 0, my = 0, mo = 1, ms = 1
        const motion = g.motion || 'auto'
        if (motion !== 'still' && motion !== 'auto' && local < 1.3) {
          const p = seg(local, 0.04, 1.15, ease)
          if (motion === 'rise') { my += (1 - p) * 46 * u; mo *= 0.45 + 0.55 * p }
          else if (motion === 'fade') mo *= p
          else if (motion === 'zoom') ms *= lerp(0.94, 1, p)
          else if (motion === 'drift') { my += (1 - p) * 30 * u; mx -= (1 - p) * 22 * u }
        }
        const dx = (g.x || 0) * W + mx, dy = (g.y || 0) * H + my
        s.root.style.opacity = String(r3(o * mo))
        s.root.style.transform = `translate3d(${r3(x + dx)}px,${r3(y + dy)}px,0) scale(${r3(k * (g.scale || 1) * ms)})` +
          (g.rotate ? ` rotate(${r3(g.rotate)}deg)` : '')
      }
      // accent panel sweeps across a "wipe" boundary and hides the cut
      let wp = -1
      const half = 0.5
      if (tin === 'wipe' && index > 0 && local < half) wp = 0.5 + (local / half) * 0.5
      else if (tout === 'wipe' && local > d - half) wp = ((local - (d - half)) / half) * 0.5
      if (wp >= 0) {
        wipe.style.display = 'block'
        wipe.style.transform = `translate3d(${r3(lerp(-135, 105, E.inOut(wp)))}%,0,0) skewX(-12deg)`
      } else wipe.style.display = 'none'
      if (bar) bar.style.transform = `scaleX(${r3(t / total)})`
      if (capMode !== 'off' && s.chunks && s.chunks.length) {
        let activeChunk = -1
        for (let ci = 0; ci < s.chunks.length; ci++) {
          const ch = s.chunks[ci]
          const nextStart = ci + 1 < s.chunks.length ? s.chunks[ci + 1].start : d - 0.15
          if (local >= ch.start - 0.12 && local < Math.max(ch.end + 0.18, nextStart - 0.02)) {
            activeChunk = ci; break
          }
        }
        if (activeChunk === -1 && local >= 0.25 && local <= d - 0.35) {
          // keep last spoken chunk briefly until exit
          for (let ci = s.chunks.length - 1; ci >= 0; ci--) {
            if (local >= s.chunks[ci].start - 0.12) { activeChunk = ci; break }
          }
        }
        if (activeChunk >= 0) {
          const ch = s.chunks[activeChunk]
          const ckey = `${index}:${activeChunk}`
          if (cap.dataset.ckey !== ckey) {
            cap.dataset.ckey = ckey
            cap.textContent = ''
            ch.words.forEach(w => el('span', 'icp-cw', cap, w.word))
          }
          const nodes = cap.children
          for (let wi = 0; wi < ch.words.length; wi++) {
            const w = ch.words[wi]
            const st = local >= w.start && local <= w.end + 0.04 ? 'now' : local > w.end + 0.04 ? 'past' : 'next'
            if (nodes[wi] && nodes[wi].dataset.st !== st) nodes[wi].dataset.st = st
          }
          cap.style.display = 'flex'
          const fadeIn = seg(local, ch.start - 0.12, 0.18, E.out)
          const fadeOut = 1 - seg(local, d - 0.38, 0.28, E.in)
          cap.style.opacity = String(r3(Math.min(fadeIn, fadeOut)))
        } else {
          cap.style.display = 'none'
        }
      } else cap.style.display = 'none'
    }

    let ro = null
    function layout() {
      const w = container.clientWidth, h = container.clientHeight
      if (!w || !h) return
      const k = Math.min(w / W, h / H)
      stage.style.position = 'absolute'
      stage.style.left = (w - W * k) / 2 + 'px'; stage.style.top = (h - H * k) / 2 + 'px'
      stage.style.transform = `scale(${k})`
    }
    if (opts.fit !== false) {
      layout()
      if (typeof ResizeObserver !== 'undefined') { ro = new ResizeObserver(layout); ro.observe(container) }
    }
    const pending = Array.from(stage.querySelectorAll('img')).map(img => (img.decode ? img.decode().catch(() => {}) : Promise.resolve()))
    if (doc.fonts && doc.fonts.ready) pending.push(doc.fonts.ready.catch(() => {}))
    seek(opts.time || 0)
    return {
      width: W, height: H, duration: total, starts: st, seek, ready: Promise.all(pending).then(() => true),
      settle: () => Promise.all(Array.from(busy)).then(() => true),
      destroy() { if (ro) ro.disconnect(); scenes.forEach(s => { if (s.update.dispose) s.update.dispose() }); stage.remove() }
    }
  }

  return { mount, duration, starts, sceneAt, posterTime, palette, captionStyle, THEMES, SIZES, TRANSITIONS, CAPTION_STYLES, MUSIC_MOODS, VOICE_PRESETS, ICONS: Object.keys(ICONS), TYPES: Object.keys(B) }
})()
if (typeof window !== 'undefined') window.IdeaCut = IdeaCut
