// Game ping: which server is best for me, live.
const FEEL = [[45, 'great', 'Great', 'Feels instant'], [80, 'good', 'Good', 'Fine for ranked games'], [120, 'play', 'Playable', 'You may lose close fights'], [1e9, 'lag', 'Laggy', 'You will notice the delay']];
const feel = ms => FEEL.find(f => ms <= f[0]);
let game = store.get('game') || 'valorant';
const watching = () => !document.hidden && !$('web').hidden && !$('s-game').hidden;
window.watchGame = () => { if (watching()) post('/api/games', { game }) };
setInterval(watchGame, 8000); document.addEventListener('visibilitychange', watchGame);
$('g-pick').onclick = e => { const b = e.target.closest('[data-game]'); if (!b) return; game = b.dataset.game; store.set('game', game); games(); watchGame() };

function games() {
  if (!S.games) return;
  const list = S.games.list; if (!list.some(x => x.id === game)) game = 'valorant';
  const g = S.games.on[game] || {};
  $('g-pick').innerHTML = list.map(x => `<button data-game="${x.id}" aria-pressed="${x.id === game}">${esc(x.name)}</button>`).join('');
  const mine = !!g.game, all = g.sites || [], up = all.filter(s => s.ms != null).sort((a, b) => a.ms - b.ms), no = all.filter(s => s.ms == null && s.tries > 2), best = up[0];
  $('g-kind').className = 'kind ' + (g.kind || ''); $('g-kind').textContent = !mine ? '' : g.kind === 'real' ? 'Real game servers' : 'Estimate, same city';
  $('g-note').textContent = mine ? g.note || '' : '';
  const box = $('g-best');
  if (!best) {
    box.className = 'g-best wait'; box.dataset.k = ''; box.innerHTML = `<h3>${mine && g.status === 'failed' ? 'Could not get the server list' : S.net?.online === false ? 'Your internet is down' : 'Looking for your best server'}</h3><p>${mine && g.status === 'failed' ? 'The list did not load. It tries again by itself.' : 'This takes a few seconds.'}</p>`;
    $('g-rows').innerHTML = mine && g.status !== 'finding' && no.length === all.length && all.length ? '<li class="empty">No server answered. Your network may be blocking pings.</li>' : '<li class="empty">Measuring each server.</li>'; return;
  }
  const f = feel(best.ms), shaky = best.jitter > 15, drops = best.tries > 14 && best.loss >= 5, near = up.filter(s => s !== best && s.ms <= best.ms + 12);
  if (box.dataset.k !== best.name + game) { // keep the moving dot running while the numbers change
    box.dataset.k = best.name + game; box.className = 'g-best';
    box.innerHTML = `<p class="g-l">Best server for you</p><h3>${esc(best.name)}</h3><p class="g-w">${esc([best.label, best.place !== best.name ? best.place : ''].filter(Boolean).join(', '))}</p><div class="g-ms"><b id="gb-ms"></b><span>ms<em id="gb-f"></em></span></div>
      <svg class="lane" viewBox="0 0 320 70" aria-hidden="true"><path d="M70 40H250" class="ln-w"/><g transform="translate(6 2) scale(.7)">${ART.laptop}</g><g transform="translate(248 2) scale(.7)">${ART.nas}</g><circle r="6" class="ye" id="gb-dot"><animateMotion repeatCount="indefinite" path="M76 40H244H76" dur="1s"/></circle></svg><p id="gb-say"></p>`;
  }
  $('gb-ms').textContent = best.ms; $('gb-f').textContent = f[2];
  const mo = box.querySelector('animateMotion'), dur = Math.max(.5, best.ms / 60).toFixed(1) + 's'; if (Math.abs(parseFloat(mo.getAttribute('dur')) - parseFloat(dur)) > .4) mo.setAttribute('dur', dur);
  $('gb-say').textContent = drops ? `${best.loss}% of tries got no answer. That causes skips in a game, even with low ping.` : shaky ? 'The ping jumps up and down. Use a cable or sit closer to the router.' : `${f[3]}${near.length ? `. ${near[0].name} is almost as good` : ''}.`;
  const row = s => {
    const f = feel(s.ms), top = Math.max(160, ...s.hist.filter(Boolean)), steady = s.jitter == null ? 'Checking' : s.tries > 14 && s.loss >= 5 ? `${s.loss}% lost` : s.jitter > 15 ? 'Jumpy' : 'Steady';
    return `<li><div class="g-n"><b>${esc(s.name)}</b><small>${esc([s.place !== s.name ? s.place : '', s.label].filter(Boolean).join(', '))}</small></div><div class="g-h" aria-hidden="true">${[...Array(30)].map((_, i) => { const v = s.hist[s.hist.length - 30 + i]; return v === undefined ? '<i class="none"></i>' : v === null ? '<i class="x"></i>' : `<i class="v-${feel(v)[1]}" style="height:${Math.max(8, v / top * 100)}%"></i>` }).join('')}</div><div class="g-s">${steady}<small class="tech">${s.jitter == null ? '' : `jitter ${s.jitter} ms, ${s.loss}% lost`}</small></div><div class="g-v"><b>${s.ms}</b> ms</div><span class="pillv v-${f[1]}">${f[2]}</span></li>`;
  }, open = $('g-rows').querySelector('details')?.open, far = up.slice(8);
  $('g-rows').innerHTML = up.slice(0, 8).map(row).join('') + (far.length ? `<li class="more"><details ${open ? 'open' : ''}><summary>${far.length} more, farther away</summary><ol>${far.map(row).join('')}</ol></details></li>` : '') + no.map(s => `<li class="off"><div class="g-n"><b>${esc(s.name)}</b><small>${esc([s.place !== s.name ? s.place : '', s.label].filter(Boolean).join(', '))}</small></div><p>No answer${/Bahrain|Dubai|Middle East/.test(s.name) && g.kind === 'near' ? '. The machine used for this test may be down. The game\u2019s own server can still work' : g.kind === 'real' ? '. Some servers ignore pings, so it may still work in the game' : ''}.</p></li>`).join('');
}
DRAW.games = games;
