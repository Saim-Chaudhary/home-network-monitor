// The Home page answers three questions: is it working, what should I do, and what is it good for?
const MARK = { ok: '<path d="M5 12.500 10 17.500 19 7"/>', mid: '<path d="M5 12H19"/>', bad: '<path d="M7 7 17 17M17 7 7 17"/>', wait: '<path d="M12 7V12L15 14"/><circle cx="12" cy="12" r="8"/>' };
const mark = k => `<svg class="mk ${k}" viewBox="0 0 24 24" aria-hidden="true">${MARK[k]}</svg>`;
const strangers = () => (S.devices || []).filter(d => d.online && !d.trusted && !d.self && !d.gateway && !d.inferred);
const risks = () => (S.secure?.findings || []).filter(f => !f.ok && f.level > 1);
const appList = () => Object.entries(S.services || {}).filter(([, s]) => s.ok != null);

/* ---------- the path from PC to apps ---------- */
function path() {
  const n = S.net; if (!n) return;
  const apps = appList(), ok = apps.filter(([, s]) => s.ok).length, off = n.online === false, wait = n.online == null;
  const rows = [
    [wait ? 'wait' : n.router_ms ? 'ok' : off ? 'bad' : 'ok', 'Your router', wait ? 'Checking' : n.router_ms ? 'Answers' : off ? 'No answer' : 'Passing data', n.router_ms],
    [wait ? 'wait' : off ? 'bad' : n.ms > 200 ? 'mid' : 'ok', 'Your internet', wait ? 'Checking' : off ? 'Not working' : n.ms > 200 ? 'Slow to answer' : 'Working', n.ms],
    [!apps.length ? 'wait' : off || !ok ? 'bad' : ok < apps.length ? 'mid' : 'ok', 'Apps and sites', !apps.length ? 'Checking' : off ? 'Cannot be reached' : ok === apps.length ? `All ${ok} answer` : `${ok} of ${apps.length} answer`, null]];
  $('s-path').innerHTML = rows.map(([k, a, b, ms]) => `<li>${mark(k)}<b>${a}</b><span>${b}${ms ? `<em class="tech">, ${ms} ms</em>` : ''}</span></li>`).join('');
}

/* ---------- what to do ---------- */
function todo() {
  if (!S.net) return;
  const T = [], add = (level, title, text, label, act) => T.push({ level, title, text, label, act }), new_ = strangers(), risk = risks(), n = S.net, w = S.wifi || {};
  if (n.online === false) {
    if (n.router_ms) add(3, 'Call your internet provider', 'Your router works, so the fault is outside your home. First unplug the router for 30 seconds and plug it back in.');
    else add(3, 'Restart your router', 'This PC cannot reach it. Unplug it for 30 seconds, plug it back in and wait 3 minutes. Check that Wi-Fi is on.');
  }
  const pc = [...(S.security?.antivirus || []), ...(S.security?.firewall || []).map(f => ({ name: f.name + ' firewall', on: f.on }))].filter(x => !x.on);
  if (pc.length) add(3, `Turn on ${pc[0].name}`, 'This PC is less protected without it. Search Windows for "Windows Security".', 'See it', () => go('safe'));
  if (risk.length) { const hot = risk.filter(f => f.level > 2).length, d = S.devices.find(x => x.ip === risk[0].ip); add(hot ? 3 : 2, risk.length === 1 ? 'Fix 1 security problem' : `Fix ${risk.length} security problems`, `${hot ? `${hot} ${hot === 1 ? 'is' : 'are'} urgent. ` : ''}Start with ${d ? title(d) : 'the first one'}.`, 'Show me how', () => go('safe')) }
  if (new_.length) add(2, new_.length === 1 ? 'Do you know this device?' : `Do you know these ${new_.length} devices?`, new_.length === 1 ? new_[0].name ? `${new_[0].name} is using your internet.` : new_[0].type === 'unknown' ? 'It is using your internet and gave no name.' : `It looks like a ${LABEL[new_[0].type].toLowerCase().replace('tv', 'TV')}.` : 'They are using your internet. Say which ones are yours.', 'Check', () => go('things'));
  const dead = appList().filter(([, s]) => !s.ok).map(([k]) => k);
  if (n.online && dead.length) add(1, `${dead.slice(0, 2).join(' and ')}${dead.length > 2 ? ` and ${dead.length - 2} more` : ''} not answering`, dead.length > 4 ? 'Many at once can mean a problem at your provider.' : 'Your internet works, so the fault is probably theirs. Try again later.');
  if (w.ssid && w.signal < 50) add(1, 'Move closer to your Wi-Fi', `The signal at this PC is weak (${w.signal}%). Fewer walls between you and the router helps.`);
  const move = S.channels?.bands?.find(b => b.move);
  if (move) add(1, 'Switch to a quieter Wi-Fi channel', 'Your neighbours crowd the one you use now.', 'Show me how', () => go('web', 's-chan'));
  if (S.settings && !+S.settings.plan_down) add(0, 'Tell us the speed you pay for', 'Then you can see if you really get it.', 'Add it', () => { go('web', 's-hist'); $('p-form').elements.plan_down.focus() });
  T.sort((a, b) => b.level - a.level);
  $('td-sum').textContent = T.length ? T.length === 1 ? '1 thing' : `${T.length} things, most important first` : '';
  const sig = JSON.stringify(T); if (sig === todo.sig) return; todo.sig = sig;
  $('todo').innerHTML = T.length ? T.map((t, i) => `<li class="l${t.level}"><div><b>${esc(t.title)}</b><p>${esc(t.text)}</p></div>${t.label ? `<button class="go" data-i="${i}">${t.label}</button>` : ''}</li>`).join('') : `<li class="calm">${SHIELD}<div><b>Nothing. All is well.</b><p>If a new device joins or something breaks, it shows here.</p></div></li>`;
  $('todo').onclick = e => { const b = e.target.closest('[data-i]'); if (b) T[b.dataset.i].act() };
}

/* ---------- good for right now ---------- */
function fit() {
  const n = S.net; if (!n) return;
  const last = S.speed_log?.at(-1), fresh = last && Date.now() / 1000 - last[0] < 86400 ? last : null, apps = appList().filter(([, s]) => s.ok), avg = apps.length ? apps.reduce((a, [, s]) => a + s.total, 0) / apps.length : null;
  const rate = (v, good, fine) => v == null ? 'wait' : v <= good ? 'ok' : v <= fine ? 'mid' : 'bad', W = { ok: 'Good', mid: 'OK', bad: 'Poor', wait: 'Not known yet' };
  const film = !fresh ? 'wait' : fresh[1] >= 25 ? 'ok' : fresh[1] >= 5 ? 'mid' : 'bad';
  const call = rate(n.ms, 150, 300), rows = [
    ['laptop', 'Browsing', rate(avg, 900, 2000), avg == null ? 'Checking sites' : avg <= 900 ? 'Sites open quickly' : 'Sites are slow to answer'],
    ['phone', 'Video calls', fresh && fresh[2] < 1.5 && call !== 'bad' ? 'mid' : call, n.ms == null ? 'Checking' : fresh && fresh[2] < 1.5 ? 'Low upload speed' : n.ms <= 150 ? 'Little delay' : 'You may talk over each other'],
    ['console', 'Online games', rate(n.ms, 60, 120), n.ms == null ? 'Checking' : n.ms <= 60 ? 'Quick reactions' : n.ms <= 120 ? 'Fine for most games' : 'You may notice lag'],
    ['tv', 'Films', film, !fresh ? 'Run a speed test to see' : fresh[1] >= 25 ? 'Fast enough for 4K' : fresh[1] >= 5 ? 'HD works, 4K may pause' : 'May stop to load']];
  $('fit').innerHTML = rows.map(([a, name, k, why]) => { if (n.online === false) k = 'bad', why = 'The internet is down'; return `<li>${art(a)}<div><b>${name}</b><small>${why}${name === 'Online games' ? '. <button class="lk" data-game-link>See game ping</button>' : ''}</small></div><span class="rate ${k}">${mark(k)}${n.online === false ? 'Not now' : W[k]}</span></li>` }).join('');
}

/* ---------- do you know this device? ---------- */
let skip = new Set();
function review() {
  const all = strangers(), left = all.filter(d => !skip.has(d.key)), d = left[0] || (skip.clear(), all[0]), box = $('review');
  $('n-things').hidden = !all.length; $('n-things').textContent = all.length; $('n-things').title = `${all.length} not confirmed`;
  box.hidden = !all.length; if (!d) return;
  const sig = JSON.stringify([d.key, d.type, title(d), d.why, all.length]); if (sig === review.sig) return; review.sig = sig;
  const facts = [d.brand && `Made by ${d.brand}`, d.first && `First seen ${ago(d.first)}`, `Address ${d.ip}`].filter(Boolean).join('. ');
  box.innerHTML = `${art(d.type)}<div class="rv"><h3>${all.length > 1 ? `Is this yours? ${all.length} to check` : 'Is this yours?'}</h3><p><b>${esc(title(d))}</b>. ${esc(facts)}.</p><p class="fine tech">${esc(d.why)}.</p></div>
    <div class="rv-b"><button class="go" data-r="yes">Yes, it is mine</button><button class="go alt" data-r="no">No, or not sure</button>${all.length > 1 ? '<button class="lk" data-r="skip">Skip</button><button class="lk" data-r="all">They are all mine</button>' : ''}</div>`;
  box.onclick = async e => {
    const r = e.target.dataset.r; if (!r) return;
    if (r === 'yes') await post('/api/device', { key: d.key, trusted: true });
    if (r === 'skip') { skip.add(d.key); review.sig = ''; review() }
    if (r === 'all') { if (confirm(`Mark all ${all.length} devices as yours? Do this only if you recognise every one.`)) for (const x of all) await post('/api/device', { key: x.key, trusted: true }) }
    if (r === 'no') stranger(d);
  };
}
function stranger(d) {
  const g = $('dev'), gw = S.scan?.gateway;
  g.innerHTML = `<button class="d-x" aria-label="Close">${icon('close')}</button><div class="d-top">${art(d.type)}<div><h2>Not sure about ${esc(title(d))}?</h2><p>It is usually something you own. Check in this order.</p></div></div>
    <ol class="steps"><li><b>Find it.</b> Turn Wi-Fi off on your phones, TV and other things one at a time. If this device goes offline here, you found it. That can take 2 minutes.</li><li><b>Ask at home.</b> Guests and family may have joined.</li><li><b>Still unknown? Change your Wi-Fi password.</b> ${gw ? `Open <a href="http://${esc(gw)}/" target="_blank" rel="noreferrer noopener">your router's page</a>, find Wireless, and set a new password.` : 'Do it on your router\u2019s page, under Wireless.'} Everyone has to join again, and strangers cannot.</li></ol><button class="go" id="st-ok">Got it</button>`;
  g.querySelector('.d-x').onclick = $('st-ok').onclick = () => { g.close(); skip.add(d.key); review.sig = ''; review() };
  g.showModal();
}

/* ---------- keep the page in step with the data ---------- */
const after = (keys, ...fns) => keys.forEach(k => { const old = DRAW[k]; DRAW[k] = () => { old?.(); fns.forEach(f => f()) } });
const safeBadge = () => { const r = risks().length; $('n-safe').hidden = !r; $('n-safe').textContent = r; $('n-safe').title = `${r} to fix` };
after(['net'], path, todo, fit); after(['services'], path, todo, fit); after(['speed_log'], fit); after(['devices'], review, todo);
after(['secure'], safeBadge, todo); after(['channels', 'settings', 'security', 'wifi'], todo);
setInterval(() => { if (S.alerts) alerts() }, 30000);
$('fit').onclick = e => { if (e.target.closest('[data-game-link]')) go('web', 's-game') };
