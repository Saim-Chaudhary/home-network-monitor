// Hand-drawn device illustrations. Every drawing is 96 x 80. Classes led, scr, wave, eq and spin are animated in app.css.
const waves = (x, y, n = 3) => `<g class="wv" transform="translate(${x} ${y})">${[6, 11, 16].slice(0, n).map((r, i) => `<path class="wave w${i}" d="M${-r * .75} ${-r * .66}A${r} ${r} 0 0 1 ${r * .75} ${-r * .66}"/>`).join('')}</g>`;
const shadow = '<ellipse class="sh" cx="48" cy="73" rx="34" ry="3.5"/>';
const ART = {
  router: `${shadow}<path class="ln" d="M24 46V20M72 46V20M48 46V26"/><circle class="ac" cx="24" cy="18" r="3"/><circle class="ac" cx="72" cy="18" r="3"/><circle class="ac" cx="48" cy="24" r="3"/>
    ${waves(48, 18)}<rect class="bd" x="12" y="46" width="72" height="24" rx="7"/><path class="ln th" d="M56 58H74"/><circle class="led l0" cx="24" cy="58" r="2.8"/><circle class="led l1" cx="33" cy="58" r="2.8"/><circle class="led l2" cx="42" cy="58" r="2.8"/>`,
  repeater: `${shadow}<path class="ln" d="M34 26 24 9M62 26 72 9"/><circle class="ac" cx="23.500" cy="8" r="3"/><circle class="ac" cx="72.500" cy="8" r="3"/>${waves(48, 20)}<rect class="bd" x="28" y="24" width="40" height="42" rx="9"/>
    <path class="ln" d="M41 66V73M55 66V73"/><rect class="led l0" x="37" y="52" width="4" height="6" rx="1"/><rect class="led l1" x="46" y="48" width="4" height="10" rx="1"/><rect class="led l2" x="55" y="43" width="4" height="15" rx="1"/><circle class="ac" cx="48" cy="34" r="3.500"/>`,
  phone: `${shadow}<rect class="dk" x="32" y="6" width="32" height="64" rx="7"/><rect class="sc" x="35.500" y="10" width="25" height="56" rx="4"/><g class="scr"><rect class="ac" x="39" y="19" width="14" height="6" rx="3"/><rect class="pa" x="44" y="28" width="13" height="6" rx="3"/><rect class="ac" x="39" y="37" width="17" height="6" rx="3"/><rect class="pa" x="47" y="46" width="10" height="6" rx="3"/></g><rect class="dkf" x="43" y="11.500" width="10" height="2.600" rx="1.300"/>`,
  tablet: `${shadow}<rect class="dk" x="14" y="14" width="68" height="54" rx="7"/><rect class="sc" x="19" y="19" width="58" height="44" rx="3"/><circle class="ye spin-slow" cx="64" cy="31" r="5"/><path class="ac" d="M19 63V52L34 38 48 52 57 45 77 60V60A3 3 0 0 1 74 63Z"/>`,
  laptop: `${shadow}<rect class="dk" x="19" y="12" width="58" height="44" rx="5"/><rect class="sc" x="23" y="16" width="50" height="36" rx="2"/><path class="gr" d="M29 40 37 34 44 38 53 27 60 32 67 23"/><path class="bd" d="M10 58H86L82 67A4 4 0 0 1 78 69.500H18A4 4 0 0 1 14 67Z"/><path class="ln th" d="M40 62H56"/>`,
  desktop: `${shadow}<rect class="dk" x="8" y="12" width="54" height="40" rx="5"/><rect class="sc" x="12" y="16" width="46" height="32" rx="2"/><path class="gr" d="M17 40 25 32 32 36 40 25 47 31 53 22"/><path class="ln" d="M35 52V66M24 68H46"/><rect class="bd" x="68" y="18" width="20" height="51" rx="4"/><path class="ln th" d="M73 26H83M73 32H83"/><circle class="led l0" cx="78" cy="59" r="3"/>`,
  tv: `${shadow}<rect class="dk" x="7" y="10" width="82" height="50" rx="5"/><rect class="sc" x="11" y="14" width="74" height="42" rx="2"/><g class="play"><circle class="ac" cx="48" cy="33" r="11"/><path class="wh" d="M45 27.500 54 33 45 38.500Z"/></g><rect class="pa" x="17" y="49" width="62" height="2.600" rx="1.300"/><rect class="ac bar" x="17" y="49" width="62" height="2.600" rx="1.300"/><path class="ln" d="M30 60 25 70M66 60 71 70"/>`,
  speaker: `${shadow}<rect class="bd" x="28" y="8" width="40" height="62" rx="12"/><circle class="dk" cx="48" cy="47" r="13"/><circle class="ac eq" cx="48" cy="47" r="7"/><circle class="dk" cx="48" cy="22" r="6"/><circle class="led l0" cx="48" cy="22" r="2"/>`,
  printer: `${shadow}<rect class="wh ln" x="27" y="8" width="42" height="26" rx="2"/><rect class="bd" x="12" y="28" width="72" height="30" rx="7"/><circle class="led l0" cx="73" cy="38" r="2.800"/><path class="ln th" d="M22 38H40"/><g class="paper"><rect class="wh ln" x="27" y="48" width="42" height="22" rx="2"/><path class="ln th" d="M34 56H62M34 62H54"/></g>`,
  camera: `${shadow}<path class="ln" d="M48 50V62"/><rect class="bd" x="30" y="61" width="36" height="9" rx="4"/><g class="pan"><rect class="bd" x="20" y="16" width="56" height="34" rx="15"/><circle class="dk" cx="48" cy="33" r="12"/><circle class="ac" cx="48" cy="33" r="6"/><circle class="wh" cx="50.500" cy="30.500" r="1.800"/><circle class="rec" cx="67" cy="26" r="2.600"/></g>`,
  console: `${shadow}<path class="bd" d="M28 24H68C82 24 88 42 87 58 86 70 75 70 69 60L66 55H30L27 60C21 70 10 70 9 58 8 42 14 24 28 24Z"/><path class="ln" d="M29 33V45M23 39H35"/><circle class="ac press" cx="69" cy="33" r="3.200"/><circle class="ye press p1" cx="75" cy="39" r="3.200"/><circle class="ac press p2" cx="69" cy="45" r="3.200"/><circle class="ye press p3" cx="63" cy="39" r="3.200"/>`,
  smart: `${shadow}<g class="rays"><path class="ln th" d="M48 3V8M22 14 26 18M74 14 70 18M13 36H19M83 36H77"/></g><path class="ye ln" d="M48 14A20 20 0 0 0 36 50C39 52 40 54 40 57H56C56 54 57 52 60 50A20 20 0 0 0 48 14Z"/><path class="ln th" d="M42 36 48 42 54 36M48 42V56"/><rect class="bd" x="40" y="57" width="16" height="12" rx="3"/><path class="ln th" d="M41 63H55"/>`,
  nas: `${shadow}<rect class="bd" x="18" y="10" width="60" height="60" rx="7"/><rect class="dk" x="25" y="17" width="46" height="12" rx="3"/><rect class="dk" x="25" y="33" width="46" height="12" rx="3"/><rect class="dk" x="25" y="49" width="46" height="12" rx="3"/><circle class="led l0" cx="65" cy="23" r="2.400"/><circle class="led l1" cx="65" cy="39" r="2.400"/><circle class="led l2" cx="65" cy="55" r="2.400"/>`,
  unknown: `${shadow}<rect class="bd dash" x="20" y="12" width="56" height="56" rx="12"/><path class="ln" d="M39 32A9 9 0 1 1 51 40.500C49 41.500 48 43 48 46"/><circle class="ink" cx="48" cy="54" r="2.500"/>`,
};
ART.computer = ART.laptop;
const art = (t, cls = '') => `<svg class="art ${cls}" viewBox="0 0 96 80" aria-hidden="true">${ART[t] || ART.unknown}</svg>`;

const CLOUD = `<svg class="art" viewBox="0 0 120 70" aria-hidden="true"><path class="bd" d="M30 58A17 17 0 0 1 29 24 25 25 0 0 1 77 18 20 20 0 0 1 93 58Z"/><g class="pk"><circle class="ac" cx="44" cy="40" r="3.500"/><circle class="ye" cx="60" cy="40" r="3.500"/><circle class="ac" cx="76" cy="40" r="3.500"/></g></svg>`;

// The house on the status tile. "off" swaps the signal for an unplugged cable.
const HOUSE = `<svg class="house" viewBox="0 0 230 150" aria-hidden="true">
  <g class="sig"><path d="M121 34A20 20 0 0 1 155 34"/><path d="M111 25A33 33 0 0 1 165 25"/><path d="M101 16A46 46 0 0 1 175 16"/></g>
  <path class="h-dark" d="M0 146H230V150H0Z"/><path class="h-roof" d="M74 84 138 44 202 84Z"/><rect class="h-wall" x="86" y="82" width="104" height="65"/>
  <rect class="h-win w1" x="98" y="96" width="24" height="20" rx="2"/><rect class="h-win w2" x="154" y="96" width="24" height="20" rx="2"/><rect class="h-door" x="127" y="108" width="22" height="39" rx="2"/><circle class="h-win" cx="144" cy="128" r="1.600"/>
  <path class="h-tree" d="M208 146V126"/><circle class="h-leaf sway" cx="208" cy="116" r="14"/>
  <path class="h-tree" d="M22 146V62M8 74H36"/><path class="h-cable" d="M36 74Q62 98 86 90"/><circle class="h-data" r="3.600"><animateMotion dur="1.800s" repeatCount="indefinite" path="M36 74Q62 98 86 90"/></circle><circle class="h-data d2" r="3.600"><animateMotion dur="1.800s" begin="-.9s" repeatCount="indefinite" path="M86 90Q62 98 36 74"/></circle>
  <path class="h-cut" d="M56 80 66 98M66 80 56 98"/></svg>`;

const SHIELD = `<svg class="art" viewBox="0 0 96 80" aria-hidden="true"><path class="bd" d="M48 5 76 15V38C76 56 64 68 48 75 32 68 20 56 20 38V15Z"/><path class="ac half" d="M48 5 76 15V38C76 56 64 68 48 75Z"/><path class="ln tick" d="M35 39 45 49 62 30"/><path class="ln cross" d="M38 30 58 50M58 30 38 50"/></svg>`;

const ICON = {
  gear: '<path d="M4 7H11M17 7H20M4 17H7M13 17H20"/><circle cx="14" cy="7" r="2.600"/><circle cx="10" cy="17" r="2.600"/>',
  scan: '<path d="M4 12a8 8 0 0 1 14-5.300L20 9M20 4v5h-5M20 12a8 8 0 0 1-14 5.300L4 15M4 20v-5h5"/>', sound: '<path d="M4 9v6h4l5 4V5L8 9ZM17 9a4 4 0 0 1 0 6"/>', mute: '<path d="M4 9v6h4l5 4V5L8 9ZM17 9.500l5 5M22 9.500l-5 5"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4ZM10 21h4"/>', sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600 7 7M17 17l1.400 1.400M5.600 18.400 7 17M17 7l1.400-1.400"/>',
  full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>', close: '<path d="M6 6l12 12M18 6 6 18"/>' };
const icon = n => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;

// Small moving scenes for the Learn page.
const pill = (x, y, w, t, c = 'pa') => `<rect class="${c}" x="${x}" y="${y}" width="${w}" height="20" rx="10"/><text x="${x + w / 2}" y="${y + 14}" text-anchor="middle">${t}</text>`;
const mini = (t, x, y, s = .6) => `<g transform="translate(${x} ${y}) scale(${s})">${ART[t]}</g>`;
const SCENE = {
  ip: ip => `${mini('laptop', 10, 26)}${mini('phone', 105, 26)}${mini('tv', 200, 26)}${pill(8, 88, 84, ip)}${pill(108, 88, 60, '.11')}${pill(204, 88, 60, '.15')}`,
  mac: () => `${mini('phone', 20, 30, .7)}<g class="card-in"><rect class="bd" x="110" y="28" width="150" height="66" rx="10"/><path class="ln th" d="M124 46H170"/><text x="124" y="66">50:c7:bf:1a:22:09</text><text class="dimt" x="124" y="84">maker   |   serial</text></g>`,
  ping: () => `${mini('laptop', 6, 30, .75)}${mini('router', 198, 30, .75)}<path class="ln th dashl" d="M84 62H192"/><circle class="ac" r="6"><animateMotion dur="2s" repeatCount="indefinite" keyPoints="0;1;0" keyTimes="0;.5;1" calcMode="linear" path="M86 62H190"/></circle>`,
  dns: () => `${pill(6, 50, 88, 'google.com')}<rect class="bd" x="112" y="30" width="56" height="60" rx="8"/><path class="ln th" d="M122 46H158M122 58H158M122 70H146"/>${pill(186, 50, 92, '142.250.1.1', 'yel')}<circle class="ac" r="4.500"><animateMotion dur="2.200s" repeatCount="indefinite" path="M50 38Q140 -14 232 38"/></circle>`,
  ports: () => [['80', 'web'], ['443', 'secure'], ['53', 'names'], ['3389', 'remote']].map(([n, t], i) => `<g class="door d${i}"><rect class="${i === 3 ? 'dk' : 'bd'}" x="${16 + i * 66}" y="26" width="46" height="62" rx="4"/><circle class="ac" cx="${54 + i * 66}" cy="60" r="2.600"/><text class="${i === 3 ? 'wht' : ''}" x="${39 + i * 66}" y="48" text-anchor="middle">${n}</text></g><text class="dimt" x="${39 + i * 66}" y="104" text-anchor="middle">${t}</text>`).join(''),
  trace: () => `<path class="ln th" d="M24 76 84 44 144 80 204 42 262 66"/>${[[24, 76], [84, 44], [144, 80], [204, 42], [262, 66]].map(([x, y], i) => `<circle class="bd" cx="${x}" cy="${y}" r="12"/><text x="${x}" y="${y + 4}" text-anchor="middle">${i + 1}</text>`).join('')}<circle class="ac" r="5"><animateMotion dur="3s" repeatCount="indefinite" path="M24 76 84 44 144 80 204 42 262 66"/></circle>`,
};
const scene = (k, ...a) => `<svg class="scene" viewBox="0 0 284 116" aria-hidden="true">${SCENE[k](...a)}</svg>`;
