// The Insights tab: data use, slowest hours, provider report, security check, Wi-Fi channels.
const size = b => b >= 1e12 ? (b / 1e12).toFixed(2) + ' TB' : b >= 1e9 ? (b / 1e9).toFixed(b < 1e10 ? 2 : 1) + ' GB' : b >= 1e6 ? Math.round(b / 1e6) + ' MB' : Math.round(b / 1e3) + ' KB';
const hourName = h => `${h % 12 || 12} ${h < 12 ? 'AM' : 'PM'}`;
const PAPER = `<svg class="paper-art" viewBox="0 0 150 130" aria-hidden="true"><g class="sheet s2"><rect x="38" y="16" width="78" height="104" rx="6" fill="#c9d6ff"/></g><g class="sheet"><path d="M26 14A6 6 0 0 1 32 8H84L106 30V112A6 6 0 0 1 100 118H32A6 6 0 0 1 26 112Z" fill="#fff"/><path d="M84 8V24A6 6 0 0 0 90 30H106Z" fill="#c9d6ff"/><path d="M38 28H70M38 38H90" stroke="#0b1f73" stroke-width="4" stroke-linecap="round"/>${[16, 30, 22, 38, 12, 27].map((h, i) => `<rect class="grow" style="animation-delay:${i * .12}s" x="${38 + i * 9.6}" y="${92 - h}" width="6" height="${h}" rx="1" fill="${i === 3 ? '#e5322d' : '#1846e0'}"/>`).join('')}<path d="M38 102H78" stroke="#9fb0e8" stroke-width="3" stroke-linecap="round"/></g><g class="stamp"><circle cx="112" cy="94" r="21" fill="#ffc71f"/><path d="M102 94 109 102 122 86" fill="none" stroke="#10161d" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></g></svg>`;

/* ---------- data use ---------- */
function usage() {
  const u = S.usage, house = u.source === 'router', days = Object.entries(house ? u.house : u.pc), now = days.at(-1)?.[1] || [0, 0], linked = u.link.status === 'on';
  $('u-from').textContent = house ? 'Whole house, counted by your router' : 'This PC only. Your router does not share house totals' + (u.router.upnp ? '' : ' (turning on UPnP in it may help)');
  $('u-now').innerHTML = `<div><b>${size(now[0])}</b><span>downloaded today</span></div><div><b>${size(now[1])}</b><span>uploaded today</span></div>${house && u.rate ? `<div><b>${mb(u.rate[0])}</b><span>Mbps right now</span></div>` : ''}`;
  const top = Math.max(1, ...days.map(d => d[1] ? d[1][0] + d[1][1] : 0));
  $('u-days').innerHTML = days.map(([k, v], i) => { const d = new Date(k + 'T12:00'); return `<div title="${d.toLocaleDateString()}: ${v ? size(v[0]) + ' down, ' + size(v[1]) + ' up' : 'not counted'}"><i class="up" style="height:${v ? v[1] / top * 100 : 0}%"></i><i style="height:${v ? Math.max(1.5, v[0] / top * 100) : 0}%"></i><span>${i % 2 ? d.getDate() : ''}</span></div>` }).join('');
  const rows = Object.entries(u.devices).map(([mac, v]) => ({ d: S.devices.find(d => d.mac === mac), mac, v })), me = S.devices.find(d => d.self);
  if (!linked && !rows.length) rows.push({ d: me || { type: 'laptop', name: 'This PC' }, v: u.pc[days.at(-1)?.[0]] || [0, 0] });
  rows.sort((a, b) => b.v[0] + b.v[1] - a.v[0] - a.v[1]); const most = rows[0] ? rows[0].v[0] + rows[0].v[1] || 1 : 1;
  $('u-list').innerHTML = rows.slice(0, 6).map(r => `<div class="ur">${art(r.d?.type || 'unknown')}<div><p><b>${esc(r.d ? title(r.d) : r.mac)}</b><span>${size(r.v[0] + r.v[1])}</span></p><i style="width:${Math.max(1, (r.v[0] + r.v[1]) / most * 100)}%"></i><small>${size(r.v[0])} down, ${size(r.v[1])} up</small></div></div>`).join('') || '<p class="empty">Connected. Numbers appear as devices use data.</p>';
  link(u);
}
let linkState = '';
function link(u) {
  const l = u.link, sig = JSON.stringify([l, u.router.maker, u.router.model]); if (sig === linkState) return; linkState = sig; // never redraw while someone is typing
  const r = u.router, who = [r.maker, r.model].filter(Boolean).join(', ') || 'not identified', box = $('u-link');
  if (l.status === 'on') { box.innerHTML = `<p>Reading every device from ${esc(l.kind)}. Login is forgotten when you close Home NOC.</p><button class="small" id="u-off">Disconnect</button>`; $('u-off').onclick = () => post('/api/router', { off: true }); return }
  box.innerHTML = `<h4>See every device</h4><p>Only the router knows this. Home NOC can read OpenWrt with nlbwmon, and MikroTik with RouterOS 7.9 or newer. Yours: <b>${esc(who)}</b>.</p>
    ${l.status === 'failed' ? `<p class="warnp">${esc(l.text)}</p>` : ''}
    <form id="u-form"><select name="kind" aria-label="Router type"><option value="auto">Find the type for me</option><option value="openwrt">OpenWrt</option><option value="mikrotik">MikroTik</option></select><input name="user" placeholder="Router user name" autocomplete="off" aria-label="Router user name"><input name="password" type="password" placeholder="Router password" autocomplete="off" aria-label="Router password"><button class="go" ${l.status === 'trying' ? 'disabled' : ''}>${l.status === 'trying' ? 'Connecting' : 'Connect'}</button></form>
    <p class="fine">Sent only to your router at ${esc(r.ip || 'its address')}, over your home network, and never saved. <button class="lk" id="u-copy">Copy router details</button></p>`;
  $('u-form').onsubmit = e => { e.preventDefault(); const f = e.target.elements; post('/api/router', { kind: f.kind.value, user: f.user.value, password: f.password.value }) };
  $('u-copy').onclick = async e => { const d = S.devices.find(x => x.gateway) || {}; const b = e.target; try { await navigator.clipboard.writeText(`Router maker: ${r.maker}\nModel: ${r.model}\nWeb page title: ${d.title || ''}\nWeb server: ${r.server}\nUPnP: ${r.upnp ? 'yes' : 'no'}\nHouse totals: ${u.source === 'router' ? 'yes' : 'no'}`); b.textContent = 'Copied' } catch { b.textContent = 'Could not copy' } };
}

/* ---------- slowest hours ---------- */
function hours() {
  const h = S.hours || {}, keys = Object.keys(h).map(Number), plan = +S.settings?.plan_down || 0, enough = keys.length >= 6, rank = [...keys].sort((a, b) => h[a][0] - h[b][0]), slow = enough ? rank.slice(0, 3) : [], top = Math.max(plan, ...keys.map(k => h[k][0]), 1) * 1.05;
  $('h-say').innerHTML = !keys.length ? 'No speed tests yet. The first automatic one runs within a few hours.' : !enough ? `Measured ${keys.length} of 24 hours so far. Your slowest hours show after 6.` : `Slowest around <b>${hourName(rank[0])}</b> at ${h[rank[0]][0]} Mbps. Fastest around <b>${hourName(rank.at(-1))}</b> at ${h[rank.at(-1)][0]} Mbps.`;
  $('h-bars').innerHTML = (plan ? `<div class="plan" style="bottom:calc(${plan / top} * (100% - 22px) + 22px)"><span>Your plan, ${plan} Mbps</span></div>` : '') + [...Array(24)].map((_, i) => `<div title="${hourName(i)}: ${h[i] ? h[i][0] + ' Mbps, ' + h[i][1] + (h[i][1] === 1 ? ' test' : ' tests') : 'not measured yet'}">${h[i] ? `<i class="${slow.includes(i) ? 'slow' : ''}" style="height:${h[i][0] / top * 100}%"></i>` : '<i class="none"></i>'}<span>${i % 3 ? '' : hourName(i)}</span></div>`).join('');
}
$('h-auto').onchange = e => post('/api/settings', { auto: +e.target.value });

/* ---------- provider report ---------- */
$('p-art').innerHTML = PAPER;
function reportTile() {
  const r = S.report, s = S.settings; if (!r || !s) return;
  const name = m => new Date(m + '-15').toLocaleDateString('en', { month: 'long', year: 'numeric' });
  $('p-say').innerHTML = !r.watched ? 'Collecting. The report fills in as Home NOC runs.' : `<b>${r.count}</b> provider outage${r.count === 1 ? '' : 's'} this month${r.count ? `, ${span(r.down).replace(/ /g, '\u00a0')} in total` : ''}. ${r.tests ? `Average <b>${r.avg_down} Mbps</b>${+s.plan_down ? ` of ${esc(s.plan_down)} promised` : ''}.` : 'No speed tests yet.'}`;
  const f = $('p-form').elements; for (const k of ['provider', 'account', 'plan_down']) if (document.activeElement !== f[k] && f[k].dataset.sent !== 'no') f[k].value = s[k] || '';
  const list = S.months?.length ? S.months : [r.month], sel = $('p-month'); if (sel.dataset.m !== list.join()) { sel.dataset.m = list.join(); sel.innerHTML = list.map(m => `<option value="${m}">${name(m)}</option>`).join('') } pick();
  if (document.activeElement !== $('h-auto')) $('h-auto').value = s.auto;
}
const pick = () => $('p-get').href = '/api/report.pdf?month=' + $('p-month').value;
$('p-month').onchange = pick;
$('p-form').oninput = e => e.target.dataset.sent = 'no';
$('p-form').onsubmit = e => e.preventDefault();
$('p-form').onchange = async e => { await post('/api/settings', { [e.target.name]: e.target.value }); e.target.dataset.sent = '' };

/* ---------- security check ---------- */
// The same finding in everyday words. The exact title stays in technical details.
const easy = t => ({ 'Telnet is open': 'An old, unsafe remote login is on', 'Video stream is reachable': 'Others on your Wi-Fi may be able to see this camera', 'Camera control port is open': 'The camera\u2019s control door is open', 'Settings page is not encrypted': 'Its settings page is not private', 'UPnP is on': 'Apps can open doors in your router by themselves', 'Provider remote control port': 'Your provider can manage this router', 'Android debug is open': 'Anyone on your Wi-Fi may control this device' })[t] || (/open to the whole internet/.test(t) ? 'Strangers can reach this from the internet' : t);
const LEVEL = { 3: 'Fix now', 2: 'Should fix', 1: 'Good to know' };
function secure() {
  const s = S.secure, open = s.findings.filter(f => !f.ok), bad = open.filter(f => f.level > 1);
  $('b-sec').disabled = s.status === 'running'; $('b-sec').textContent = s.status === 'running' ? 'Checking' : 'Check now';
  $('sec-say').textContent = s.status === 'waiting' ? 'Waiting for the first scan' : s.status === 'running' && !s.findings.length ? 'Checking your cameras and routers' : `${bad.length ? `${bad.length} to fix` : 'Nothing urgent'}${s.t ? `. ${s.targets} checked ${ago(s.t)}` : ''}`;
  const row = f => { const d = S.devices.find(x => x.ip === f.ip); return `<li class="l${f.ok ? 0 : f.level}">${art(d?.type || 'unknown')}<div><p class="lv"><span>${f.ok ? 'You accepted this' : LEVEL[f.level]}</span></p><h4>${esc(easy(f.title))}<span class="tech"> (${esc(f.title)})</span></h4><p>${esc(d ? title(d) : f.ip)}<span class="tech">, ${esc(f.ip)}, port ${f.port}</span>. ${esc(f.why)}</p>${f.ok ? '' : `<p class="fx"><b>How to fix it:</b> ${esc(f.fix)}</p>`}<button class="lk" data-id="${esc(f.id)}" data-ok="${f.ok ? '' : 1}">${f.ok ? 'Warn me again' : 'I know, stop warning me'}</button></div></li>` }, rest = [...open.filter(f => f.level < 2), ...s.findings.filter(f => f.ok)], was = $('sec-list').querySelector('details')?.open;
  $('sec-list').innerHTML = s.findings.length ? (bad.length ? bad.map(row).join('') : `<li class="l0">${SHIELD}<div><h4>Nothing urgent</h4><p>No risky open doors on your routers and cameras. Strong passwords still matter.</p></div></li>`) + (rest.length ? `<details ${was ? 'open' : ''}><summary>${rest.length} more, not urgent</summary>${rest.map(row).join('')}</details>` : '') : s.status === 'done' ? `<li class="l0">${SHIELD}<div><h4>${s.targets ? 'No risky ports found' : 'No router or camera to check yet'}</h4><p>This checks open ports only. Strong passwords and firmware updates still matter.</p></div></li>` : '';
}
$('b-sec').onclick = () => post('/api/secure');
$('sec-list').onclick = e => { const b = e.target.closest('[data-id]'); if (b) post('/api/secure', { id: b.dataset.id, ok: !!b.dataset.ok }) };

/* ---------- Wi-Fi channels ---------- */
function channels() {
  const c = S.channels, nets = S.wifi?.nets || [], el = $('ch');
  if (!c.bands) { el.innerHTML = `<p class="empty">${S.windows === false ? 'Shown on Windows only.' : 'This needs Wi-Fi on this PC. On Windows 11, also turn on Location for desktop apps in Privacy settings.'}</p>`; $('ch-sum').textContent = ''; return }
  $('ch-sum').textContent = `${c.heard} Wi-Fi signals heard from this PC`;
  el.innerHTML = c.bands.map(b => `<div class="band"><h4>${b.band} GHz</h4><p class="say ${b.move ? 'mv' : ''}">${esc(b.text)}</p>${b.band === '2.4' ? humps(b, nets) : blocks(b)}<p class="fine">${b.others} neighbour signal${b.others === 1 ? '' : 's'}. ${b.band === '2.4' ? 'Humps that overlap yours slow you down.' : 'Shorter is quieter. Striped blocks are shared with radar, so routers may leave them suddenly.'}</p></div>`).join('') + (c.bands.some(b => b.move) && S.scan?.gateway ? `<p class="how">To change it, open <a href="http://${esc(S.scan.gateway)}/" target="_blank" rel="noreferrer noopener">your router's page</a>, find Wireless or WLAN, and set Channel from Auto to the number above. Wi-Fi drops for a few seconds.</p>` : '');
}
function humps(b, nets) {
  const x = ch => 24 + (ch - 1) * 34, mine = S.wifi.ssid, list = nets.filter(n => n.band === '2.4').sort((a, c) => (a.ssid === mine) - (c.ssid === mine));
  const hump = (n, i) => { const h = 14 + n.signal * 1.15, c = x(n.channel), own = n.ssid === mine; return `<path class="hump ${own ? 'own' : ''}" style="animation-delay:-${(i * .7 % 3).toFixed(1)}s" d="M${c - 72} 150C${c - 46} ${150 - h * 1.3} ${c + 46} ${150 - h * 1.3} ${c + 72} 150Z"><title>${esc(n.ssid)}, channel ${n.channel}, ${n.signal}%</title></path>${own ? `<text class="on" x="${c}" y="${142 - h * .97}" text-anchor="middle">${esc(n.ssid)}</text>` : ''}` };
  return `<svg class="spec" viewBox="-20 0 500 176" role="img" aria-label="Networks on each 2.4 GHz channel"><clipPath id="cp"><rect x="-20" y="0" width="500" height="150"/></clipPath><g clip-path="url(#cp)">${list.map(hump).join('')}</g><path class="axis" d="M-20 150H480"/>${[...Array(13)].map((_, i) => `${b.move && String(i + 1) === b.best ? `<circle class="best" cx="${x(i + 1)}" cy="164" r="11"/>` : ''}<text class="${b.move && String(i + 1) === b.best ? 'bt' : ''}" x="${x(i + 1)}" y="168" text-anchor="middle">${i + 1}</text>`).join('')}</svg>`;
}
function blocks(b) {
  const top = Math.max(.3, ...b.spots.map(s => s.score)), inIt = s => b.now >= s.first && b.now <= s.first + 15;
  return `<div class="blocks">${b.spots.map(s => `<div class="${inIt(s) ? 'me' : ''} ${b.move && s.name === b.best ? 'win' : ''}" title="${s.count} neighbours"><i class="${s.easy ? '' : 'rad'}" style="height:${Math.max(3, s.score / top * 100)}%"></i><span>${s.name.replace(' to ', '–')}</span><small>${inIt(s) ? 'You' : b.move && s.name === b.best ? 'Best' : s.count}</small></div>`).join('')}</div>`;
}

const insightsAll = () => { for (const [f, k] of [[usage, 'usage'], [hours, 'hours'], [reportTile, 'report'], [secure, 'secure'], [channels, 'channels']]) if (S[k]) f() };
Object.assign(DRAW, { usage, hours, report: reportTile, months: reportTile, settings: () => { reportTile(); hours() }, secure, channels });
