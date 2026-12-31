// JS_CORE (and in module.exports)
// the lines a big last game's ladder shows: from the main line (else the lowest) up to the last one he cleared that game
// (x), three at least and n at most (the first and the last kept, the rest spread between them)
function bigRungs(lines, main, x, n) {
  var ls = lines.filter(function (l) { return main === null || l >= main; }).sort(function (a, b) { return a - b; });
  var top = ls.filter(function (l) { return l < x; }), out = [];
  if (top.length < 3) top = ls.slice(0, 3);
  if (top.length <= n) return top;
  for (var i = 0; i < n; i++) out.push(top[Math.round(i * (top.length - 1) / (n - 1))]);
  return out;
}

// the page script, before the Stale tab's row
// ── Big Games (the bottom bar; D.big, nba_research.big_games): everyone on the slate whose last game was unusually big in points,
// rebounds or assists, line or no line yet: that game against his average, his line for it against tonight's, the
// minutes and the volume behind it, and tonight's over prices up to what he did. A research list, never a bet (bigSheet
// has what the next game did on two seasons of lines). Its prop's rows in the Props view carry a chip ──
const BIG_VU = {points: "FGA", rebounds: "reb chances", assists: "pot. ast"};
let BIG_D = null, BIG_BY = new Map();
function bigOf(id) {
  if (BIG_D !== D) { BIG_D = D; BIG_BY = new Map((D.big || []).map(e => [e.gid + "|" + e.pid + "|" + e.market, e])); }
  return BIG_BY.get(id) || null;
}
const bigInj = e => {                                   // D.injuries has the players with props; the report has them all
  const t = injTag({gid: e.gid, pid: e.pid}), r = t ? null : (((D.inj_report || {})[e.date + "|" + e.team] || {}).players || []).find(x => x.pid === e.pid);
  return t || (r ? stTag(r.status) : "");
};
function bigRow(e, p) {
  const main = p ? p.main : null, was = e.was ? e.was[0] : null, mv = main !== null && was !== null ? main - was : 0;
  const facts = [e.back ? `<span>${ord(e.back[0])} game back</span>` : "", e.start ? "<span>New starter</span>" : "",
    `${r1(e.min)} min (${r1(e.min_avg)})`, e.vol ? `${r1(e.vol[0])} ${BIG_VU[e.market]} (${r1(e.vol[1])})` : ""].filter(Boolean).join(" · ");
  const rungs = p ? bigRungs(allLines(p).filter(l => bestPrice(p, l, ST.book, "over")), main, e.x, 6) : [];
  const boxes = p ? rungs.map(l => `<div><i>${Math.floor(l) + 1}+</i><b>${american(bestPrice(p, l, ST.book, "over").odds)}</b></div>`).join("")
    : e.l5.map((v, i) => `<div><i>${i === e.l5.length - 1 ? "LAST" : "&nbsp;"}</i><b>${v}</b></div>`).join("");
  return `<button class="pr bgr" data-id="${p ? esc(p.id) : `v|${e.pid}|${e.market}`}"><span class="av">${head(e.pid)}</span>
    <div class="who"><div class="nm">${esc(nameOf(e.name))}<span class="cd">${esc(e.team)}</span>${bigInj(e)}</div>
    <div class="lin num"><b>${e.x} ${esc(unit(e.market))}</b> · avg ${e.avg.toFixed(1)}</div></div>
    <div class="oc o"><i>WAS</i><b class="num">${was === null ? "–" : was}</b></div>
    <div class="oc e"><i>NOW${mv ? `<span class="mv ${mv > 0 ? "up" : "dn"}">${mv > 0 ? "▲" : "▼"}${Math.abs(mv)}</span>` : ""}</i><b class="num">${main === null ? "–" : main}</b></div>
    <div class="ros bgf">${facts}</div>
    <div class="bx6 num" aria-label="${p ? "Over prices" : "His last five"}">${boxes}</div></button>`;
}
function bigRender(lst) {                               // the ones with a line up first, then the ones still to come
  flagsOf("");
  const q = ST.q.trim().toLowerCase(), f = ST.watch ? favs() : null;
  const es = (D.big || []).filter(e => e.date === ST.date && (gameOf(e.gid) || {}).state === "pregame" && (ST.gid === "all" || e.gid === ST.gid) &&
    (ST.team === "all" || e.team === ST.team) && (!f || f.indexOf(e.pid) >= 0) &&
    (!q || e.name.toLowerCase().indexOf(q) >= 0 || e.team.toLowerCase() === q));
  const prop = e => { const p = PROP_BY.get(e.gid + "|" + e.pid + "|" + e.market); return p && !p.closed && allLines(p).some(l => bestPrice(p, l, ST.book, "over")) ? p : null; };
  const up = es.filter(prop), wait = es.filter(e => !prop(e));
  lst.innerHTML = `<div class="lhd"><span>${es.length} big last game${es.length === 1 ? "" : "s"} · his line then → now</span><span class="lhr"><button class="lk" id="bgi" aria-haspopup="dialog">How they do ›</button></span></div>` +
    (es.length ? up.map(e => bigRow(e, prop(e))).join("") + (wait.length ? `<div class="lhd"><span>No line yet · his last five</span></div>` + wait.map(e => bigRow(e, null)).join("") : "")
      : '<div class="empty"><b>No big last games</b></div>');
  $("#bgi", lst).onclick = bigSheet;
}
// audit/big_game/PLAN.md (amendment 1): the next game's over on 2023-25 tip lines [games, over, the books' fair chance,
// the return of betting every over at the better of FanDuel's and DraftKings' prices]
const BIG_REC = [["All big games", 4286, 48.6, 49.2, -5.9], ["Line barely moved", 2433, 51.4, 50.0, -2.2], ["Line jumped", 1426, 45.2, 47.8, -9.9]];
function bigSheet() {
  const kv = (l, v) => `<div class="kv"><span>${l}</span><b>${v}</b></div>`;
  openSheet(`<h2 id="sht">Big last games <span class="tg tf">NOT A BET</span></h2>
    <table class="gst"><thead><tr><th style="text-align:left">Next game</th><th>Games</th><th>Over</th><th>Fair</th><th>Return</th></tr></thead><tbody>
    ${BIG_REC.map(([lab, n, o, fr, ret]) => `<tr><td>${lab}</td><td>${n.toLocaleString()}</td><td>${o.toFixed(1)}%</td><td>${fr.toFixed(1)}%</td><td class="dn">−${Math.abs(ret).toFixed(1)}%</td></tr>`).join("")}</tbody></table>
    ${kv("Proven edge", "None")}${kv("Lines tested", "2023–25, just before tip")}${kv("Early lines, ladder prices", "Not tested")}
    ${kv("Line jumped", "Up 2+ pts, or 1+ reb / ast")}${kv("Fair", "Price without the book's cut")}
    <div class="sg"><span>What counts</span></div>
    ${kv("Over his average", "8 pts / 5 reb / 4 ast, 2+ SD")}${kv("Or over his line", "Double it, and by as much")}
    ${kv("In brackets", "His average, last 40 games")}${kv("Order", "Most unusual first")}
    <div class="acts stk"><button class="btn pri" id="bg-ok">Done</button></div>`, s => { $("#bg-ok", s).onclick = closeSheet; });
}

// in ICON
  big: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="14.5" width="4" height="6" rx="1"/><rect x="10" y="11.5" width="4" height="9" rx="1"/><rect x="16.5" y="3.5" width="4" height="17" rx="1"/></svg>',
