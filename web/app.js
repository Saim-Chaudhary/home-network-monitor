const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const LABEL = { router: 'Router', repeater: 'Repeater', phone: 'Phone', tablet: 'Tablet', laptop: 'Laptop', desktop: 'Desktop PC', computer: 'Computer', tv: 'TV', speaker: 'Speaker', printer: 'Printer', camera: 'Camera', console: 'Game console', smart: 'Smart device', nas: 'Network storage', unknown: 'Unknown device' };
const store = { get(k) { try { return localStorage[k] } catch { return null } }, set(k, v) { try { localStorage[k] = v } catch { } } };
const clock = t => new Date(t * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
const ago = t => { const s = Date.now() / 1000 - t; return s < 60 ? 'just now' : s < 3600 ? Math.floor(s / 60) + ' min ago' : s < 86400 ? Math.floor(s / 3600) + ' h ago' : (s < 172800 ? 'yesterday' : Math.floor(s / 86400) + ' days ago') };
const span = s => s < 3600 ? Math.max(1, Math.floor(s / 60)) + ' min' : s < 86400 ? Math.floor(s / 3600) + ' h ' + Math.floor(s % 3600 / 60) + ' min' : (s < 172800 ? '1 day ' : Math.floor(s / 86400) + ' days ') + Math.floor(s % 86400 / 3600) + ' h';
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
const post = (path, body) => fetch(path, { method: 'POST', headers: { 'X-HomeNOC': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
const S = {};

/* ---------- top bar ---------- */
const PAGES = ['home', 'things', 'web', 'safe', 'learn'];
function go(page, sub) {
  for (const id of PAGES) $(id).hidden = id !== page;
  document.querySelectorAll('[data-tab]').forEach(b => { const on = b.dataset.tab === page; b.classList.toggle('on', on); on ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current') });
  if (sub) for (const b of document.querySelectorAll(`#${page} [data-sub]`)) { b.classList.toggle('on', b.dataset.sub === sub); $(b.dataset.sub).hidden = b.dataset.sub !== sub }
  if (page === 'web' && window.watchGame) watchGame();
  if (page === 'learn') learn();
  if (page === 'things') { wires(); setTimeout(wires, 800); if (S.usage) insightsAll() }
  scrollTo(0, 0);
}
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => go(b.dataset.tab));
document.querySelectorAll('[data-sub]').forEach(b => b.onclick = () => go(b.closest('main').id, b.dataset.sub));
$('b-scan').onclick = () => post('/api/scan');

/* ---------- settings ---------- */
$('b-set').innerHTML = icon('gear') + 'Settings';
const root = document.documentElement, simple = () => root.classList.contains('simple');
root.classList.toggle('dark', store.get('theme') === 'dark'); root.classList.toggle('simple', store.get('tech') !== '1');
let sound = store.get('sound') === '1', bell = store.get('bell') === '1' && window.Notification?.permission === 'granted', audio;
const marks = () => { for (const [id, on] of [['b-tech', !simple()], ['b-theme', root.classList.contains('dark')], ['b-sound', sound], ['b-bell', bell], ['b-full', !!document.fullscreenElement]]) $(id).setAttribute('aria-checked', on) };
$('b-tech').onclick = () => { store.set('tech', root.classList.toggle('simple') ? '0' : '1'); marks(); wires() };
$('b-theme').onclick = () => { store.set('theme', root.classList.toggle('dark') ? 'dark' : 'day'); marks() };
$('b-full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : root.requestFullscreen();
document.addEventListener('fullscreenchange', marks);
$('b-sound').onclick = () => { sound = !sound; store.set('sound', sound ? '1' : '0'); marks(); if (sound) beep('good') };
$('b-bell').onclick = async () => { bell = !bell && window.Notification && await Notification.requestPermission() === 'granted'; store.set('bell', bell ? '1' : '0'); marks() };
marks();
function beep(level) {
  try {
    audio ||= new AudioContext(); audio.resume();
    (level === 'bad' ? [440, 330, 440, 330] : level === 'warn' ? [520, 660] : [660, 880]).forEach((f, i) => {
      const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + i * .16;
      o.frequency.value = f; g.gain.setValueAtTime(.12, t); g.gain.exponentialRampToValueAtTime(.001, t + .15); o.connect(g).connect(audio.destination); o.start(t); o.stop(t + .16);
    });
  } catch { }
}

/* ---------- status ---------- */
$('house').innerHTML = HOUSE;
function net() {
  const n = S.net, down = n.online === false;
  document.body.classList.toggle('down', down);
  $('s-word').textContent = n.online == null ? 'Checking' : down ? 'Offline' : 'Online';
  $('s-sub').textContent = down ? n.diagnosis : n.online ? 'Your internet works. No break for ' + span(Date.now() / 1000 - n.since).replace(/ /g, '\u00a0') : 'Testing your connection';
}

/* ---------- world map ---------- */
const NSV = 'http://www.w3.org/2000/svg';
const sv = (tag, at, to, text) => { const e = document.createElementNS(NSV, tag); for (const k in at) e.setAttribute(k, at[k]); if (text != null) e.textContent = text; to?.append(e); return e };
const X = lon => lon + 180, Y = lat => 84 - lat;
const home = TZ[Intl.DateTimeFormat().resolvedOptions().timeZone] || [20, 0];
const PLACE = { Mumbai: [4, 7], UAE: [-4, 1, 'end'], Singapore: [4, 2], Tokyo: [4, 2], Seoul: [-4, 0, 'end'], Sydney: [-4, 2, 'end'], Frankfurt: [4, 0], London: [-4, 1, 'end'], Virginia: [4, 2], California: [-4, 2, 'end'], 'São Paulo': [4, 2], 'Cape Town': [4, 2] };
const arcs = {}; let mapReady = false;
function buildMap() {
  mapReady = true; const m = $('map'); sv('path', { d: LAND, class: 'land' }, m);
  const hx = X(home[1]), hy = Y(home[0]);
  for (const [name, r] of Object.entries(S.regions)) {
    const x = X(r.lon), y = Y(r.lat), lift = Math.min(34, Math.hypot(x - hx, y - hy) * .3) + 3;
    arcs[name] = { x, y, path: sv('path', { class: 'arc', d: `M${hx} ${hy}Q${(x + hx) / 2} ${Math.max(5, (y + hy) / 2 - lift)} ${x} ${y}` }, m) };
    arcs[name].dot = sv('circle', { class: 'city', cx: x, cy: y, r: 1.7 }, m);
    const [dx, dy, a] = PLACE[name] || [4, 2]; sv('text', { x: x + dx, y: y + dy, 'text-anchor': a || 'start' }, m, name);
  }
  sv('circle', { class: 'ring', cx: hx, cy: hy, r: 2.4 }, m); sv('circle', { class: 'home', cx: hx, cy: hy, r: 2.4 }, m); sv('text', { x: hx, y: hy - 5, 'text-anchor': 'middle' }, m, 'You');
}
// A request flies out and the answer flies back. Slower servers really do move slower.
function fly(name, ms, ok) {
  const a = arcs[name]; if (!a || calm || document.hidden || $('home').hidden) return;
  const len = a.path.getTotalLength(), dot = sv('circle', { r: 1.9, fill: '#fff' }, $('map')), time = 350 + (ms || 400) * 3.2, t0 = performance.now();
  (function step(t) {
    const p = Math.min(1, (t - t0) / time), q = p < .5 ? p * 2 : 2 - p * 2, at = a.path.getPointAtLength(len * (ok ? q : Math.min(q, p < .5 ? q : 1)));
    dot.setAttribute('cx', at.x); dot.setAttribute('cy', at.y); dot.setAttribute('fill', p < .5 ? '#fff' : ok ? '#ffc71f' : '#ff6b5e');
    if (p < 1) return requestAnimationFrame(step);
    dot.remove(); const n = sv('text', { class: 'pop', x: a.x, y: a.y + (name === 'UAE' ? 9 : -4), 'text-anchor': 'middle' }, $('map'), ok ? ms + ' ms' : 'no answer'); setTimeout(() => n.remove(), 1500);
  })(t0);
}
const tone = ms => ms == null ? '#5b6872' : ms < 100 ? '#3ecf95' : ms < 250 ? '#ffc71f' : '#ff8a5c';
function regions() {
  if (!mapReady) buildMap();
  $('cities').innerHTML = Object.entries(S.regions).sort((a, b) => (a[1].ms ?? 1e4) - (b[1].ms ?? 1e4)).map(([n, r]) => `<div class="ct" style="--w:${r.ms ? Math.min(100, r.ms / 4) : 0}%;--c:${tone(r.ms)}"><span>${esc(n)}</span><b>${r.ms ? r.ms : r.ok === false ? 'none' : '–'}</b></div>`).join('');
  for (const n in S.regions) arcs[n]?.dot.classList.toggle('bad', S.regions[n].ok === false);
}

const how = (v, a, b) => v == null ? '' : v <= a ? 'Quick' : v <= b ? 'OK' : 'Slow';
/* ---------- live responses ---------- */
let lastFeed = 0;
function feed() {
  const list = $('feed'), fresh = S.feed.filter(f => f.id > lastFeed).reverse();
  for (const f of fresh) {
    const li = document.createElement('li');
    li.innerHTML = `<b>${esc(f.name)}</b><span class="v ${f.ok ? '' : 'no'}">${f.ok ? (f.kind === 'region' ? f.ms : f.total) + ' ms' : 'failed'}</span><small class="plain">${f.ok ? how(f.kind === 'region' ? f.ms : f.total, f.kind === 'region' ? 100 : 700, f.kind === 'region' ? 250 : 1500) : esc(f.text)}</small><small class="tech">${clock(f.t)} <span class="${f.ok ? 'yes' : 'no'}">${f.status || ''}</span> ${esc(f.text)}</small>`;
    li.title = `${f.host}  ${f.ip}\nName lookup ${f.dns ?? '-'} ms, connect ${f.ms ?? '-'} ms, full reply ${f.total ?? '-'} ms`;
    list.prepend(li); if (f.kind === 'region' && fresh.length < 6) fly(f.name, f.ms, f.ok);
  }
  if (fresh.length) lastFeed = fresh.at(-1).id;
  while (list.children.length > 14) list.lastChild.remove();
}

/* ---------- traffic ---------- */
const mb = v => v >= 100 ? Math.round(v) : v.toFixed(v < 10 ? 2 : 1);
function traffic() {
  const h = S.traffic.hist; $('t-down').textContent = mb(S.traffic.down); $('t-up').textContent = mb(S.traffic.up);
  if (h.length < 2) return;
  const top = Math.max(1, ...h.map(p => Math.max(p[0], p[1]))), step = 300 / 88, x = i => 300 - (h.length - 1 - i) * step + step;
  const area = k => `M${x(0)} 80 ${h.map((p, i) => `L${x(i).toFixed(1)} ${(79 - p[k] / top * 70).toFixed(1)}`).join(' ')} L${x(h.length - 1)} 80Z`;
  $('chart').innerHTML = `<g><path class="d" d="${area(0)}"/><path class="u" d="${area(1)}"/></g>`;
}

/* ---------- network ---------- */
const isBox = d => d.type === 'router' || d.type === 'repeater';
const title = d => d.name || (d.sure >= 60 || d.type === 'unknown' ? LABEL[d.type] : LABEL[d.type] + '?');
const stat = d => d.self ? 'This PC' : d.missing ? 'Not answering' : d.online ? simple() ? 'Connected' : d.ms ? d.ms + ' ms' : 'Connected' : 'Left ' + ago(d.seen);
let shape = '', known = null;
function card(d) {
  const ask = !d.trusted && !d.self && !d.gateway;
  return `<button class="dev ${isBox(d) ? 'box' : ''} ${d.online ? '' : 'off'} ${ask && d.online && Date.now() / 1000 - d.first < 86400 && S.trusting ? 'ask' : ''} ${known && !known.has(d.key) ? 'fresh' : ''}" data-key="${esc(d.key)}">${ask ? '<span class="q">Yours?</span>' : ''}${art(d.type)}<b>${esc(title(d))}</b><small class="tech">${esc(d.ip || 'Hidden address')}</small><small class="st">${stat(d)}</small></button>`;
}
function devices() {
  const all = S.devices, on = all.filter(d => d.online), quiet = simple();
  // Once you have trusted something, newcomers stand out in yellow.
  S.trusting = all.some(d => d.trusted && !d.inferred && !d.self);
  $('n-sum').textContent = all.length ? `${on.length} connected` + (all.length > on.length ? `, ${all.length - on.length} left recently` : '') : '';
  const sig = JSON.stringify([all.map(d => [d.key, d.online, d.type, d.name, d.trusted, d.ip, d.via, d.sure, d.brand]), quiet, S.scan.status === 'problem']);
  if (sig === shape) { // nothing moved: refresh the numbers only, so animations keep running
    for (const d of all) { const s = $('net').querySelector(`[data-key="${CSS.escape(d.key)}"] small.st`); if (s) s.textContent = stat(d) }
    return;
  }
  shape = sig;
  const gw = all.find(d => d.gateway), kids = {}; for (const d of all) if (d.via) (kids[d.via] ??= []).push(d);
  const flat = all.filter(d => d !== gw && !d.via && !kids[d.key]), subs = all.filter(d => d !== gw && kids[d.key]);
  $('net').innerHTML = `<svg id="wires" aria-hidden="true"></svg><div class="core"><div class="cloud" id="w-cloud">${CLOUD}Internet</div>${gw ? card(gw) : `<div class="dev box">${art('router')}<b>Router</b><small>${esc(S.scan.gateway || 'looking for it')}</small></div>`}</div>
    <div class="rest">${flat.length ? `<div class="cards">${flat.map(card).join('')}</div>` : all.length > 1 || subs.length ? '' : '<p class="empty">Devices appear here as they answer. The first scan takes about 15 seconds.</p>'}
    ${subs.map(b => `<div class="sub">${card(b)}<div class="cards">${kids[b.key].map(card).join('')}</div></div>`).join('')}</div>`;
  if (S.usage) usage();
  if (all.length) known = new Set(all.map(d => d.key));
  wires(); setTimeout(wires, 800); // again once a new card has finished popping in
}
function wires() {
  const w = $('wires'); if (!w || $('things').hidden) return;
  const o = w.getBoundingClientRect(), box = e => { const r = e.getBoundingClientRect(); return { l: r.left - o.left, r: r.right - o.left, t: r.top - o.top, b: r.bottom - o.top, x: (r.left + r.right) / 2 - o.left, y: (r.top + r.bottom) / 2 - o.top } };
  let out = ''; const line = (d, live, i) => {
    out += `<path d="${d}"/>`;
    if (live && !calm) { const s = (1.8 + (i * 37 % 20) / 10).toFixed(1); out += `<circle r="4"><animateMotion dur="${s}s" begin="-${(i * .37 % 2).toFixed(2)}s" repeatCount="indefinite" path="${d}"/></circle>` + (i % 2 ? `<circle class="in" r="3.4"><animateMotion dur="${s}s" begin="-${(i * .61 % 2).toFixed(2)}s" repeatCount="indefinite" keyPoints="1;0" keyTimes="0;1" calcMode="linear" path="${d}"/></circle>` : '') }
  };
  const live = e => !e.classList.contains('off'), core = $('net').querySelector('.core .dev'), c = box(core), cl = box($('w-cloud'));
  line(`M${cl.x} ${cl.b}V${c.t}`, S.net?.online, 1);
  const hang = (from, list, tx) => list.forEach((e, i) => { const b = box(e), top = b.t - 13; line(`M${from.r} ${from.y}H${tx}V${top}H${b.x}V${b.t}`, live(e), i + 2) });
  hang(c, [...$('net').querySelectorAll('.rest>.cards>.dev')], c.r + 22);
  $('net').querySelectorAll('.sub').forEach((s, i) => {
    const head = s.querySelector('.dev'), h = box(head); line(`M${c.r} ${c.y}H${c.r + 22}V${h.y}H${h.l}`, live(head), i + 3);
    hang(h, [...s.querySelectorAll('.cards .dev')], h.r + 17);
  });
  w.innerHTML = out;
}
let rz; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(wires, 120) }); document.fonts?.ready.then(wires);
function scanInfo() { const s = S.scan, p = $('n-scan'), run = s.status !== 'done' && s.status !== 'problem'; p.innerHTML = s.status === 'problem' ? esc(s.text) : `<span class="plain">${run ? 'Looking for devices' : `Checked at ${new Date(s.last * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}. Each one is checked again every few seconds.`}</span><span class="tech">${esc(s.text)}${run ? '' : `. Last scan ${clock(s.last)}`}</span>`; p.className = s.status === 'problem' ? 'bad' : run ? 'run' : ''; $('b-scan').disabled = run }
$('net').onclick = e => { const k = e.target.closest('[data-key]')?.dataset.key; if (k) openDevice(S.devices.find(d => d.key === k)) };

function openDevice(d) {
  if (!d) return;
  const g = $('dev'), web = d.ports?.find(p => p[0] === 80 || p[0] === 443);
  const facts = [['Address', d.ip, 1], ['Is it here?', d.self ? '' : d.online ? d.proxy ? 'Probably. A repeater answers for it, so it can still show for a while after it leaves' : d.missing ? 'Not answering, checking again' : 'Yes, checked a few seconds ago' : `No, last answer ${ago(d.seen)}`], [d.hidden ? 'Repeater\u2019s hardware address' : 'Hardware address', d.mac, 1], ['Maker', d.hidden ? 'Hidden by the repeater' : d.private_mac ? 'Hidden by the device for privacy' : d.vendor || 'Not in the maker list'], ['System', d.os], ['Model', d.model], ['Its web page says', d.title, 1], ['Reply time', d.ms && d.ms + ' ms', 1], ['Open services', d.ports?.map(p => `${p[1]} (${p[0]})`).join(', ') || (d.checked ? 'None found' : 'Still checking'), 1], ['First seen', d.first && new Date(d.first * 1000).toLocaleString()], ['Connected through', d.via && title(S.devices.find(x => x.key === d.via) || {})]].filter(f => f[1]);
  g.innerHTML = `<button class="d-x" aria-label="Close">${icon('close')}</button><div class="d-top">${art(d.type)}<div><h2>${esc(title(d))}</h2><p>${esc(LABEL[d.type])}${d.sure && d.sure < 100 ? `, ${d.sure}% sure` : ''}. ${esc(d.why)}.</p></div></div>
    <dl class="facts">${facts.map(f => `<dt${f[2] ? ' class="tech"' : ''}>${f[0]}</dt><dd${f[2] ? ' class="tech"' : ''}>${esc(f[1])}</dd>`).join('')}</dl>
    ${!d.inferred && !d.self && !d.gateway && d.sure < 80 && S.scan.listening !== false ? '<p class="tip">Not sure what this is? Turn Wi-Fi off and on again on the device while Home NOC is open. Many devices say what they are when they join.</p>' : ''}${d.inferred ? '' : `<form class="form" method="dialog"><label>Name<input name="name" maxlength="40" value="${esc(d.name)}"></label><label>What is it?<select name="type"><option value="">Decide for me</option>${Object.entries(LABEL).map(([k, v]) => `<option value="${k}" ${d.why === 'You set this' && k === d.type ? 'selected' : ''}>${v}</option>`).join('')}</select></label><button class="go" value="save">Save and trust</button>${isBox(d) && web ? `<a class="go alt" style="text-align:center;text-decoration:none" href="http${web[0] === 443 ? 's' : ''}://${esc(d.ip)}/" target="_blank" rel="noreferrer noopener">Open its settings page</a>` : d.trusted ? '<button class="go alt" value="un">Stop trusting</button>' : ''}</form>`}`;
  g.querySelector('.d-x').onclick = () => g.close();
  const f = g.querySelector('form'); if (f) f.onsubmit = e => {
    const un = e.submitter?.value === 'un', name = f.elements.name.value;
    post('/api/device', un ? { key: d.key, trusted: false } : { key: d.key, trusted: true, type: f.elements.type.value, ...(name !== d.name || d.named ? { name } : {}) });
  };
  g.showModal();
}
$('dev').onclick = e => { if (e.target === $('dev')) $('dev').close() };

/* ---------- alerts ---------- */
let seenAlert = null;
function alerts() {
  const a = S.alerts, now = Date.now() / 1000, fresh = seenAlert === null ? [] : a.filter(x => x.id > seenAlert);
  seenAlert = Math.max(seenAlert ?? 0, ...a.map(x => x.id));
  for (const x of fresh.reverse()) if (x.level !== 'info') { if (sound) beep(x.level); if (bell) new Notification(x.title, { body: x.detail, tag: 'noc' + x.id }) }
  $('t-alerts').classList.toggle('hot', a.some(x => (x.level === 'bad' || x.level === 'warn') && now - x.t < 600));
  // Things that happened together are told together.
  const G = [], kind = x => (x.title.match(/ (went offline|is back online)$/) || [])[1];
  for (const x of a) { const k = kind(x), g = G.at(-1); if (k && g?.k === k && Math.abs(g.t - x.t) < 90) g.all.push(x); else G.push({ ...x, k, all: [x] }) }
  const plain = x => x.title.startsWith('New ') ? 'Open Devices to say if it is yours.' : x.detail.replace(/\b\d+\.\d+\.\d+\.\d+\b|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b/gi, '').trim();
  $('alerts').innerHTML = G.length ? G.slice(0, 40).map(g => { const many = g.all.length > 1, names = g.all.map(x => x.title.replace(/ (went offline|is back online)$/, '')); return `<li class="${g.level} ${fresh.some(f => g.all.some(x => x.id === f.id)) ? 'fresh' : ''}"><b>${many ? `${names.length} devices ${g.k.replace('is ', 'are ')}` : esc(g.title)}</b>${many ? `<small>${esc(names.join(', '))}</small>` : `<small class="plain">${esc(plain(g))}</small><small class="tech">${esc(g.detail)}</small>`}<small>${ago(g.t)}<span class="tech">, ${clock(g.t)}</span></small></li>` }).join('') : '<li class="good"><b>All quiet</b><small>New devices, outages and slow internet show up here.</small></li>';
}
$('b-clear').onclick = () => post('/api/alerts/clear');

/* ---------- lower tiles ---------- */
function services() {
  const up = Object.values(S.services).filter(s => s.ok != null), dead = up.filter(s => !s.ok).length;
  $('v-sum').textContent = !up.length ? 'Checking' : (dead ? `${dead} not answering. ` : 'All answering. ') + 'Bars show the time each reply took: shorter is better.';
  $('services').innerHTML = Object.entries(S.services).map(([n, s]) => { const top = Math.max(200, ...s.hist.filter(Boolean)); return `<div class="sv" title="${esc(s.host)}"><b>${esc(n)}</b><span class="v ${s.ok === false ? 'no' : ''}">${s.ok == null ? '–' : s.ok ? `<span class="plain">${how(s.total, 700, 1500)}</span> <em>${s.total} ms</em>` : 'No answer'}</span><div class="bars">${[...Array(24)].map((_, i) => { const v = s.hist[s.hist.length - 24 + i]; return v === undefined ? '<i style="opacity:.12"></i>' : v === null ? '<i class="x" style="height:100%"></i>' : `<i style="height:${v / top * 100}%"></i>` }).join('')}</div></div>` }).join('');
}
const G = [0, 5, 10, 25, 50, 100, 250, 500, 1000];
const frac = v => { for (let i = 1; i < G.length; i++) if (v <= G[i]) return (i - 1 + (v - G[i - 1]) / (G[i] - G[i - 1])) / (G.length - 1); return 1 };
$('gauge').innerHTML = `<svg viewBox="0 0 260 180"><path class="g-t" d="M30 128A100 100 0 0 1 230 128"/><path class="g-v" pathLength="100" stroke-dasharray="100 200" stroke-dashoffset="100" d="M30 128A100 100 0 0 1 230 128"/>${G.map((v, i) => { const a = Math.PI * (1 - i / 8); return `<text x="${130 + 78 * Math.cos(a)}" y="${132 - 78 * Math.sin(a)}" text-anchor="middle">${v}</text>` }).join('')}<g class="g-n"><path d="M130 122 68 128 130 134Z" fill="currentColor"/></g><circle cx="130" cy="128" r="9" fill="currentColor"/><text class="big" x="130" y="176" text-anchor="middle" id="g-num"></text></svg>`;
function speed() {
  const s = S.speed, last = S.speed_log?.at(-1), run = s.status === 'running', v = run ? (s.phase === 'upload' ? s.up : s.down) || 0 : s.status === 'done' ? s.down : 0;
  $('gauge').querySelector('.g-v').style.strokeDashoffset = 100 - frac(v) * 100; $('gauge').querySelector('.g-n').style.transform = `rotate(${frac(v) * 180}deg)`;
  $('g-num').textContent = v ? v : ''; $('b-speed').disabled = run; $('b-speed').textContent = run ? s.phase === 'upload' ? 'Testing upload' : s.phase === 'download' ? 'Testing download' : 'Connecting' : 'Run speed test';
  $('sp-log').textContent = s.status === 'failed' ? 'Test failed: ' + s.text : last ? `${last[1]} Mbps download, ${last[2]} Mbps upload, ${ago(last[0])}` : 'Takes about 20 seconds and up to 60 MB of data.';
}
$('b-speed').onclick = () => post('/api/speed');
function wifi() {
  const w = S.wifi; if (!w.ssid) { $('wifi').innerHTML = `<div class="wf"><p>${S.windows === false ? 'Shown on Windows only.' : 'This PC is on a cable, or Windows is hiding Wi-Fi details. On Windows 11, turn on Location for desktop apps in Privacy settings.'}</p></div>`; return }
  const lit = Math.ceil(w.signal / 25), arc = (r, i) => `<path class="wa ${lit > i ? 'on' : ''}" style="animation-delay:${i * .2}s" d="M${60 - r * .71} ${84 - r * .71}A${r} ${r} 0 0 1 ${60 + r * .71} ${84 - r * .71}"/>`;
  const boxes = []; for (const a of w.aps) { const p = a.bssid.split(':').slice(1, 5).join(); if (!boxes.includes(p)) boxes.push(p) }
  $('wifi').innerHTML = `<svg viewBox="0 0 120 96" aria-hidden="true">${[24, 42, 60].map((r, i) => arc(r, i + 1)).join('')}<circle cx="60" cy="82" r="8" fill="var(--blue)"/></svg><div class="wf"><div class="n">${esc(w.ssid)}</div><p>${w.signal >= 70 ? 'Strong' : w.signal >= 50 ? 'Fair' : 'Weak'} signal at this PC, ${w.signal}%.</p><p class="tech">Channel ${esc(w.channel)}, ${esc(w.radio)}${w.rate ? `, ${esc(w.rate)} Mbps link` : ''}</p><p>${boxes.length > 1 ? `It comes from your router and ${boxes.length - 1} repeater${boxes.length > 2 ? 's' : ''}.` : 'It comes from one box, your router or a repeater.'}</p></div>`;
}
function uptime() {
  const now = Date.now() / 1000, slots = [...Array(96)].map(() => []); for (const [t, ms] of S.history) { const i = 95 - Math.floor((now - t) / 900); if (i >= 0 && i < 96) slots[i].push(ms) }
  const top = Math.max(80, ...S.history.map(h => h[1] || 0)); let good = 0; S.history.forEach(h => h[1] && good++);
  $('u-sum').textContent = S.history.length ? `Online ${(good / S.history.length * 100).toFixed(1).replace('.0', '')}% of the time it was watched` : 'Fills in as it runs';
  $('uptime').innerHTML = slots.map((s, i) => { const ok = s.filter(Boolean), at = new Date((now - (95 - i) * 900) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); return !s.length ? `<i class="none"></i>` : ok.length < s.length ? `<i class="x" title="${at}: internet was down"></i>` : `<i title="${at}: ${Math.round(ok.reduce((a, b) => a + b) / ok.length)} ms" style="height:${ok.reduce((a, b) => a + b) / ok.length / top * 100}%"></i>` }).join('');
}
// The country a company is registered in, in plain words.
const lands = new Intl.DisplayNames(['en'], { type: 'region' });
const land = c => { if (!c) return ''; let n; try { n = lands.of(c) } catch { return '' } return (['US', 'GB', 'NL', 'AE', 'PH'].includes(c) ? 'the ' : '') + n };
const km = (a, b) => { const r = Math.PI / 180, h = Math.sin((b[0] - a[0]) * r / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin((b[1] - a[1]) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)) };
// Light in a cable covers about 200 km per ms, so a reply in 10 ms means 1,000 km away at most.
const reach = ms => { const d = Math.max(1, ms) * 100; return (d < 1000 ? Math.ceil(d / 100) * 100 : Math.round(d / 100) * 100).toLocaleString('en') + ' km' };
const tooFast = (ms, c) => ms != null && CC[c] && home[0] !== 20 && Math.min(...CC[c].map(p => km(home, p))) * .7 > ms * 100;
const hopSpan = g => g.length === 1 ? `hop ${g[0].n}` : `hops ${g[0].n} to ${g.at(-1).n}`;
function hopWords(x, t, worst) {
  if (!x.n) return 'This is your PC. It sends a small test message and waits for each machine on the way to answer.';
  const who = x.org ? `${x.likely ? 'It most likely belongs to' : 'It belongs to'} ${x.org}${x.cc ? `, registered in ${land(x.cc)}` : ''}.` : '';
  let s = `Hop ${x.n}: `;
  if (x.where === 'Your router') s += 'your own router. Everything you send leaves your home through it.';
  else if (x.where === 'Destination') s += `the end of the journey, the machine you asked for. ${who}`;
  else if (!x.ip) s += `this machine passed your data on but does not answer questions about itself. That is normal and not a fault. ${who}`;
  else if (x.where.startsWith('Second router')) s += 'either a second router in your home or the first machine of your internet provider.';
  else s += `a router that passes your data to the next machine. ${who || 'Its owner is not listed.'}${x.likely ? ' Its address is private, so it is not in the public list. The networks around it give it away.' : ''}`;
  if (x.ms != null) s += ` It answered in ${x.ms} ms.`;
  if (tooFast(x.ms, x.cc)) s += ` That is too quick for a machine in ${land(x.cc)}, so it stands closer to you.`;
  if (worst?.n === x.n) s += ` The trip gets ${worst.up} ms longer here. Usually that means a long cable to another city or country, sometimes a busy machine.`;
  return s;
}
function story(t, h, hit, end) {
  const router = h.find(x => x.where === 'Your router'), groups = [];
  for (const x of h) {
    if (x === router || (!x.org && x.where.startsWith('Second'))) continue;
    const g = groups.at(-1); if (g && (g.org === x.org || !x.org && x.where !== 'Destination')) g.hops.push(x); else groups.push({ org: x.org || '', cc: x.cc, hops: [x] });
  }
  // A named site can sit in the last network, or never answer at all.
  let goal = groups.at(-1); const d = t.dest || {};
  if (!hit) { while (groups.length > 1 && !groups.at(-1).org) groups.pop(); groups.push(goal = { org: d.org || t.host, cc: d.cc, hops: [], silent: true }) }
  const cards = [`<div class="stage"><span>Start</span>${art('router')}<b>Your home</b><p>This PC hands your data to your router, the door between your home and the internet.</p><small>${router?.ms != null ? `Takes ${router.ms} ms` : ''}</small></div>`];
  groups.forEach((g, i) => {
    const last = g === goal, n = g.hops.length, ms = g.hops.filter(x => x.ms != null).map(x => x.ms), from = g.cc ? `Registered in ${land(g.cc)}. ` : '';
    let p, foot = '';
    if (last && g.silent) p = `${from}It did not answer the test. Many sites ignore it on purpose, so this does not mean the site is down.`;
    else {
      if (last) p = `${from}${n > 1 ? `Your data enters its network and reaches the machine you asked for.` : 'This is the machine you asked for.'}${end.ms == null ? '' : tooFast(end.ms, g.cc) ? ` The reply was too quick to come from ${land(g.cc)}. It came from a copy near you, at most ${reach(end.ms)} away.` : ` It is at most ${reach(end.ms)} away from you.`}`;
      else p = `${from}${n} ${n === 1 ? 'machine passes' : 'machines pass'} your data along, like sorting offices for post.`;
      foot = `${hopSpan(g.hops)[0].toUpperCase() + hopSpan(g.hops).slice(1)}${last && end.ms != null ? `, ${end.ms} ms in total` : ms.length ? `, up to ${Math.max(...ms)} ms from you` : ''}`;
    }
    cards.push(`<div class="stage ${last ? 'goal' : ''}"><span>${last ? 'Arrives at' : i ? 'Then through' : 'Your internet provider'}</span>${last ? art('nas') : '<svg class="art" viewBox="0 0 96 80" aria-hidden="true"><path class="ln" d="M48 14V68M30 68H66M48 24 34 68M48 24 62 68M38 54H58M42 40H54"/><circle class="ac" cx="48" cy="14" r="5"/><path class="ln" d="M34 24A18 18 0 0 1 34 4M62 24A18 18 0 0 0 62 4"/></svg>'}<b>${esc(g.org || (last ? t.host : 'Networks on the way'))}</b><p>${esc(p)}</p><small>${esc(foot)}</small></div>`);
  });
  const via = groups.filter(g => g !== goal && g.org).map(g => g.org), ms = hit ? end.ms : null;
  const lead = `Your data left your home${via.length ? `, went through ${via.join(', then ')}` : ''} and ${hit ? `reached ${goal?.org || t.host}` : `headed for ${goal?.org || t.host}`}.`
    + (ms != null ? ` There and back took ${ms} ms${ms < 150 ? `, about ${Math.max(2, Math.round(300 / Math.max(ms, 1)))} times faster than a blink` : ''}. ${ms <= 50 ? 'That is quick: good for calls and games.' : ms <= 100 ? 'That is good for calls and most games.' : ms <= 200 ? 'Fine for videos and browsing. Fast games may feel slow.' : 'That is slow. The machine is probably far away.'}` : '');
  return `<p class="lead">${esc(lead)}</p><div class="stages">${cards.join('')}</div>`;
}
function route() {
  const t = S.trace, h = t.hops, run = t.status === 'running'; $('b-trace').disabled = run;
  if (document.activeElement !== $('r-host') && !$('r-host').value) $('r-host').value = t.host || '';
  // Where does the delay come from? Compare each hop with the last one that answered.
  let last = 0, worst = null; for (const x of h) if (x.ms != null) { const up = x.ms - last; if (up >= 15 && (!worst || up > worst.up)) worst = { n: x.n, up }; last = x.ms }
  const end = h.at(-1), hit = end?.where === 'Destination', done = t.status === 'done' && h.length;
  $('r-sum').textContent = run ? `Following your data to ${t.host}, hop ${h.length + 1}` : t.status === 'failed' ? 'Could not trace: ' + t.text : h.length ? `to ${t.host}. A hop is one machine (a router) that passes your data to the next` : '';
  $('r-story').innerHTML = done ? story(t, h, hit, end) : ''; $('r-cap').hidden = !h.length;
  const li = x => { const mine = x.where === 'Your router', goal = x.where === 'Destination', head = mine ? x.where + (S.devices?.find(d => d.gateway)?.brand ? ` (${S.devices.find(d => d.gateway).brand})` : '') : x.org ? (x.likely ? 'Probably ' : '') + x.org.split(' (')[0] : goal ? t.host : x.where;
    return `<li data-n="${x.n}" class="${x.ip ? '' : 'mute'} ${!run && worst?.n === x.n ? 'slow' : ''}"><div class="ms">${x.ms != null ? x.ms + ' ms' : ''}</div><button class="nd" aria-label="Explain hop ${x.n}">${mine ? art('router') : goal ? art('nas') : `<i>${x.n}</i>`}</button>${head ? `<b>${esc(head)}</b>` : ''}${x.cc && !mine ? `<em>${esc(land(x.cc).replace(/^the /, ''))}${tooFast(x.ms, x.cc) ? ' company' : ''}</em>` : ''}<span class="${x.ip ? 'tech' : ''}">${esc(x.ip || 'No reply, which is normal')}</span>${x.name ? `<span class="tech">${esc(x.name)}</span>` : ''}${!run && worst?.n === x.n ? `<div class="tag">+${worst.up} ms here</div>` : ''}</li>` };
  const list = $('route'), all = [{ n: 0 }, ...h].map((x, i) => i ? li(x) : `<li data-n="0"><button class="nd" aria-label="Explain this PC">${art('laptop')}</button><b>This PC</b><span class="tech">${esc(S.scan?.my_ip || '')}</span></li>`);
  if (run && list.children.length && list.children.length < all.length) list.insertAdjacentHTML('beforeend', all.slice(list.children.length).join('')); else list.innerHTML = all.join('');
  if (run) { list.scrollLeft = 1e5; $('r-say').hidden = true }
  list.onclick = e => { const n = e.target.closest('li')?.dataset.n; if (n == null || run) return; list.querySelector('.on')?.classList.remove('on'); e.target.closest('li').classList.add('on'); $('r-say').hidden = false; $('r-say').textContent = hopWords(+n ? h.find(x => x.n === +n) : { n: 0 }, t, worst) };
}
$('r-form').onsubmit = async e => { e.preventDefault(); const host = $('r-host').value.trim().replace(/^https?:\/\//i, '').replace(/[/:?#].*$/, ''); $('r-host').value = host; const r = await post('/api/trace', { host }); if (!r.ok) $('r-sum').textContent = 'That is not a valid site name or address' };
const PROG = { svchost: 'Windows itself', system: 'Windows itself', msedge: 'Microsoft Edge', msedgewebview2: 'Apps with built-in web pages', chrome: 'Google Chrome', firefox: 'Firefox', python: 'Home NOC', pythonw: 'Home NOC', py: 'Home NOC', onedrive: 'OneDrive', teams: 'Microsoft Teams', 'ms-teams': 'Microsoft Teams', explorer: 'Windows Explorer', searchhost: 'Windows search', code: 'Visual Studio Code', msmpeng: 'Windows Defender', lsass: 'Windows sign-in', wininit: 'Windows itself', services: 'Windows itself', 'whatsapp.root': 'WhatsApp', claude: 'Claude', photoshop: 'Photoshop', 'adobe desktop service': 'Adobe', 'creative cloud': 'Adobe Creative Cloud' };
function programs() {
  const p = S.programs, top = p[0]?.connections || 1;
  $('programs').innerHTML = p.length ? p.slice(0, 8).map(x => { const nice = PROG[x.name.toLowerCase().replace(/\.exe$/, '')]; return `<div class="pg" title="${x.servers} servers"><b>${esc(nice || x.name)}${nice ? `<em class="tech"> ${esc(x.name)}</em>` : ''}</b><span>${x.connections} connection${x.connections === 1 ? '' : 's'}</span><i style="width:${x.connections / top * 100}%"></i></div>` }).join('') : `<p class="empty">${S.windows === false ? 'Shown on Windows only.' : 'No program has an open connection yet.'}</p>`;
}
function security() {
  const rows = [...(S.security.antivirus || []), ...(S.security.firewall || []).map(f => ({ name: ({ Domain: 'Firewall on office networks', Private: 'Firewall at home', Public: 'Firewall on public Wi-Fi' })[f.name] || f.name + ' firewall', on: f.on }))], risk = rows.some(r => !r.on);
  $('security').innerHTML = `<div class="${risk ? 'risk' : ''}">${SHIELD}</div><div class="sec-l">${rows.length ? rows.map(r => `<p><span>${esc(r.name)}</span><b class="${r.on ? 'yes' : 'no'}">${r.on ? 'On' : 'Off'}</b></p>`).join('') : S.windows === false ? 'Shown on Windows only.' : 'Asking Windows'}</div>`;
}

/* ---------- learn ---------- */
const WORDS = [['Mbps', 'How much data moves each second. A 4K film needs about 25, an HD film about 5.'], ['ms', 'A thousandth of a second. It tells how long a reply takes, so lower is better.'], ['Router', 'The box that connects your home to the internet and makes your Wi-Fi.'], ['Repeater', 'A box that catches your Wi-Fi and sends it further. Also called an extender.'], ['Provider', 'The company you pay for internet, such as StormFiber, PTCL or Nayatel.'], ['Download and upload', 'Download comes to you, like a film. Upload goes out, like your camera in a call.'], ['Firewall', 'A guard on your PC that blocks strangers from connecting to it.'], ['Channel', 'The radio lane your Wi-Fi uses. A crowded lane is slower.']];
function learn() {
  const ip = S.scan?.my_ip || '192.168.1.7', gw = S.scan?.gateway || '192.168.1.1', n = S.devices?.length || 0;
  const L = [['ip', 'IP address', `A house number for every device. This PC is ${ip} and your router is ${gw}.${n ? ` Right now ${n} devices have a number on your network.` : ''}`, 'ipconfig'], ['mac', 'Hardware address', 'A name burned into each network chip. The first half gives away the maker, which is how the dashboard guesses what a device is. Phones often invent one for privacy.', 'arp -a'], ['ping', 'Ping and latency', `Shout "are you there?" and time the echo. ${S.net?.router_ms ? `Your router echoes in ${S.net.router_ms} ms. ` : ''}If the router answers but 8.8.8.8 does not, the fault is outside your home.`, `ping ${gw}`], ['dns', 'DNS', 'The phone book of the internet. It turns a name into a number. If numbers work but names do not, DNS is broken.', 'nslookup google.com'], ['ports', 'Ports', 'Numbered doors on one device. 443 is secure web, 53 is DNS, 3389 is Remote Desktop. A door you did not open on purpose is worth checking.', 'netstat -ano'], ['trace', 'Traceroute', `Every router your data passes on the way.${S.trace?.hops?.length ? ` Yours takes ${S.trace.hops.length} hops to reach ${S.trace.host}.` : ''}`, 'tracert -d 8.8.8.8']];
  $('l-words').innerHTML = '<div class="cards-l">' + L.map(([k, t, x, c]) => `<section class="tile"><div class="pic">${scene(k, ip)}</div><div class="tx"><h3>${t}</h3><p>${esc(x)}</p><p class="tech">Try it in Command Prompt: <code>${esc(c)}</code></p></div></section>`).join('') + `</div><section class="tile words"><h3>More words you will see</h3><dl>${WORDS.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join('')}</dl></section>`;
}

/* ---------- drill ---------- */
const FAULTS = [
  { a: 'This PC', why: 'The phone works on the same Wi-Fi, and a 169.254 address means this PC never got one from the router.', ev: ['Address is 169.254.31.7', 'Lights normal, ping fails from PC only', 'Internet works fine', 'No outage reported'] },
  { a: 'Router', why: 'Nothing in the house can reach the router and its lights are off.', ev: ['Address is old, ping to router fails', 'All lights are off', 'Cannot see the Wi-Fi name', 'No outage reported'] },
  { a: 'Provider', why: 'The home network is healthy. The router has no signal from outside and the provider reports a fault.', ev: ['Address fine, router pings in 2 ms', 'Internet light is red', 'On Wi-Fi, but no internet', 'Outage reported in your area'] },
  { a: 'DNS', why: 'Numbers work but names do not, on every device. That is always a name lookup problem.', ev: ['ping 8.8.8.8 works, google.com fails', 'All lights normal', 'WhatsApp works, new sites fail', 'No outage reported'] }];
const SPOTS = [['laptop', 'This PC'], ['router', 'Router'], ['phone', 'Your phone'], ['cloud', 'Provider\u2019s status page']], HINT = { 'This PC': 'If the PC were at fault, your phone would still be fine.', Router: 'Look at the router lights and whether it answers.', Provider: 'With a provider fault, the router light and status page would show it.', DNS: 'With a DNS fault, 8.8.8.8 still answers.' };
function drill() {
  const f = FAULTS[Math.floor(Math.random() * 4)], seen = [], t0 = Date.now(), d = $('drill');
  d.innerHTML = `<section class="tile dr"><h2>The internet is down. Find out where.</h2><p>Practice only. Nothing on your real network changes. Click things to inspect them, then choose what is broken.</p><div class="chain">${SPOTS.map(([a, n], i) => `<button data-i="${i}">${a === 'cloud' ? CLOUD : art(a)}<b>${n}</b><span>Click to inspect</span></button>`).join('')}</div><div><h3>What is broken?</h3><div class="pick">${FAULTS.map(x => `<button class="go" data-a="${x.a}">${x.a === 'DNS' ? 'Name lookup (DNS)' : x.a}</button>`).join('')}</div></div><div id="d-out" role="status"></div></section>`;
  d.querySelectorAll('[data-i]').forEach(b => b.onclick = () => { const i = +b.dataset.i; b.className = 'seen'; b.querySelector('span').textContent = f.ev[i]; const s = `${SPOTS[i][1]}: ${f.ev[i]}`; if (!seen.includes(s)) seen.push(s) });
  d.querySelectorAll('[data-a]').forEach(b => b.onclick = () => {
    const o = $('d-out'); if (seen.length < 2) return o.textContent = 'Inspect at least two things before you decide.';
    if (b.dataset.a !== f.a) return o.textContent = 'Not this time. ' + HINT[b.dataset.a];
    o.innerHTML = `<div class="rep"><b>Correct: ${f.a}.</b> ${f.why}\n\n<b>Incident report</b>\nOpened: ${new Date(t0).toLocaleString()}\nSymptom: no internet\n${seen.map(esc).join('\n')}\nCause: ${f.a}\nTime to find: ${Math.round((Date.now() - t0) / 1000)} seconds</div><br><button class="go" id="d-new">New incident</button>`; $('d-new').onclick = drill;
  });
}
drill();

/* ---------- live connection to the server ---------- */
const DRAW = { net, regions, feed, traffic, scan: scanInfo, devices, alerts, services, speed, speed_log: speed, wifi, history: uptime, trace: route, programs, security, demo: () => $('demo').hidden = !S.demo };
const gone = t => { $('gone').hidden = !t; $('gone').textContent = t };
if (location.protocol === 'file:') gone('You opened the page file directly, so it has no data. Close this and double-click START.bat instead.');
else addEventListener('load', () => { // after insights.js has added its parts
  const es = new EventSource('/api/stream');
  let beat = Date.now(); setInterval(() => { const old = (Date.now() - beat) / 1000; $('live').className = old > 8 ? 'late' : ''; $('live-t').textContent = old > 8 ? 'Not updating' : 'Live' }, 1000);
  es.onmessage = e => { beat = Date.now(); gone(''); const d = JSON.parse(e.data); Object.assign(S, d); for (const k of Object.keys(DRAW)) if (k in d) try { DRAW[k]() } catch (err) { console.error(k, err) } };
  es.onerror = () => gone('Home NOC has stopped. Double-click START.bat to start it again. This page reconnects by itself.');
  setInterval(() => { if (S.net) net() }, 20000);
});
