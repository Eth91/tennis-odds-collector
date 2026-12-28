"""The Pickz NBA prop research page (docs/nba_props.html). Data: nba_props.json, written by nba_research.py.

iPhone only (the user, 2026-10-26). The layout follows the conventions of modern prop-research apps — a hit-rate
strip on every prop, a big results-vs-line bar chart with window tabs, an alt-line stepper, with/without filter
chips — in Pickz's own dark tokens (dashboard.py's --cu-*), with no third-party branding or assets. Vanilla JS, no
dependencies; the board server serves it next to index.html. JS_CORE holds the pure calculations;
test_nba_research runs it in node against the Python.
"""
from __future__ import annotations

import json

from nba_board import TEAM_ID

CSS = r"""
:root{color-scheme:dark;--bg:#000;--g1:#1c1c1e;--g2:#2c2c2e;--g3:#3a3a3c;--l1:#fff;--l2:rgba(235,235,245,.62);
--l3:rgba(235,235,245,.32);--sep:rgba(84,84,88,.6);--blue:#0a84ff;--grn:#30d158;--red:#ff453a;--org:#ff9f0a;--yel:#ffd60a;
--hit5:#30d158;--hit4:rgba(48,209,88,.55);--hit3:rgba(120,120,128,.36);--hit2:rgba(255,69,58,.5);--hit1:#ff453a;
--st:calc(env(safe-area-inset-top) + 10px);--sb:env(safe-area-inset-bottom)}   /* the headers sit a touch below the status bar */
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;touch-action:manipulation}   /* no double-tap zoom; pinch still zooms */
html,body{margin:0;background:var(--bg);color:var(--l1);font-family:-apple-system,"SF Pro Text",system-ui,sans-serif;
-webkit-text-size-adjust:100%;overscroll-behavior-y:none}
body.lock{overflow:hidden}
button,input,select{font:inherit;color:inherit}
button{cursor:pointer}
:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.num{font-variant-numeric:tabular-nums}
/* ── list page: measured from the user's reference (iPhone 16 Pro, 402 pt wide; 1 pt = 2.29 px) ── */
html,body{background:#0f0f0f}   /* the canvas too: a view shorter than the screen ended in a black band */
body{--red:#ff090c;--grn:#28da8e}
@supports (color:color(display-p3 1 0 0)){body{--red:color(display-p3 1 .035 .047);--grn:color(display-p3 .157 .855 .557)}}
/* the reference's numbers are Apple's condensed system face (SF Pro at ~66% width), which Safari reaches through font-stretch */
.cd,.oc,.bkh,.cells,.muc>span,svg.c2{font-family:system-ui,-apple-system,"Roboto Condensed",sans-serif;font-stretch:66%}
.lh-r{display:flex;align-items:center;gap:8.3px;height:calc(var(--st) + 42.8px);padding:var(--st) 15.3px 0}
.cb.tx{font-size:13.2px;font-weight:400}
/* ── the league switch: the label rolls NBA <-> NFL in place (html[data-sp]) ── */
.spb{overflow:hidden;position:relative}
.spw{display:block;height:17px;line-height:17px;overflow:hidden;pointer-events:none}
.spw b{display:block;font-weight:inherit;letter-spacing:.02em;transition:transform .46s cubic-bezier(.32,.72,0,1)}
:root[data-sp="nfl"] .spw b{transform:translateY(-100%)}
:root[data-sp="nhl"] .spw b{transform:translateY(-200%)}
:root[data-sp="nhl"] .av .hs{left:0;top:0;width:100%;height:100%}
.lur.nh3{grid-template-columns:repeat(3,1fr)} .lur.nh2{grid-template-columns:repeat(2,1fr)}
.nhs{margin-top:12px;font-size:11px;font-weight:700;letter-spacing:.05em;color:#8e8e8e}
@media (prefers-reduced-motion:reduce){.spw b{transition:none}}
/* ── the NFL's cards ── */
.hs2{font-size:11.5px;font-weight:400;color:var(--l3);margin-left:6px}
.mut{font-weight:400;color:#8e8e8e;font-size:12px;margin-left:4px}
.usd{padding:6px 12px}
.usr{display:grid;grid-template-columns:minmax(0,38%) 1fr 42px;align-items:center;gap:10px;width:100%;min-height:36px;padding:0;border:0;background:none;color:#fff;text-align:left;font-size:14px}
.usr span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .usr span i{font-style:normal;color:#7c7c7c;font-size:11.5px}
.usb{display:block;height:8px;border-radius:4px;background:#232323;overflow:hidden} .usb i{display:block;height:100%;border-radius:4px;background:#4b4b4f}
.usr.me .usb i{background:#38bdf8} .usr.me b{color:#38bdf8}
.usr b{text-align:right;font-weight:600;font-variant-numeric:tabular-nums}
.dvv{font-style:normal;color:#cfcfcf;font-variant-numeric:tabular-nums;margin-right:10px}
.dcr{grid-template-columns:repeat(4,1fr)} .lus.bk2{opacity:.78}
.wgh{margin:14px 0 8px;font-size:15px;font-weight:600}
.vs tr.lga td{color:#8e8e8e}
/* the NFL Matchup page scrolls up and down only (nothing on it scrolls sideways) */
:root[data-sp="nfl"] #mp{overflow-x:hidden;touch-action:pan-y;overscroll-behavior-x:none}
:root[data-sp="nfl"] #pg{overflow-x:hidden;overscroll-behavior-x:none}
:root[data-sp="nfl"] .mpf{min-width:0} :root[data-sp="nfl"] .mpf .dd{min-width:0;max-width:38vw} :root[data-sp="nfl"] .mpf .dd span{overflow:hidden;text-overflow:ellipsis}
/* the field chart: the shot chart's football twin */
.fld .fcl{font-size:10.5px;fill:#9a9a9a;font-weight:700;text-anchor:middle;letter-spacing:.04em} .fld .fcl.s{font-size:9px;letter-spacing:0}
.fld .frl{font-size:10px;fill:#9a9a9a;font-weight:700;text-anchor:end} .fld .frl.s{font-size:8.5px;font-weight:500;fill:#6e6e6e}
.fld .fs.up{fill:var(--grn)} .fld .fs.dn{fill:var(--red)} .fld .fst{font-size:15px;fill:#ffd60a;text-anchor:end}
.frd{margin:10px 0 0;padding:10px 12px;border-radius:10px;background:#1c1c1c;font-size:13.5px;line-height:19px;color:#e5e5e5}
.frd>b{display:block;margin-bottom:4px;font-size:13px;font-weight:700;color:#cfcfcf}
.frd.v-g>b{color:var(--grn)} .frd.v-r>b{color:var(--red)}
.frd p{margin:4px 0 0} .frd em{font-style:normal;font-weight:600;color:#fff}
.fkey{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:8px 0 0;font-size:11.5px;color:#9a9a9a}
.fkey.s{margin-top:4px;font-size:11px;color:#7c7c7c}
.fkey i{display:inline-block;width:10px;height:10px;margin-right:5px;border-radius:3px;vertical-align:-1px}
.fkey i.kg{background:rgba(40,218,142,.55)} .fkey i.kr{background:rgba(255,69,58,.5)} .fkey i.kb{border:2px solid #38bdf8;width:8px;height:8px}
.fld{display:block;width:100%;height:auto;margin:10px 0 2px}
.fld .fyl{stroke:#232323;stroke-width:1} .fld .fy10{stroke:#353535} .fld .fhash{fill:none;stroke:#3a3a3a;stroke-width:1.2;stroke-dasharray:3 5}
.fld .flos{stroke:#9a9a9a;stroke-width:2} .fld .fhi{stroke:#38bdf8;stroke-width:2}
.fld text{font-family:-apple-system,system-ui,sans-serif;font-variant-numeric:tabular-nums}
.fld .fyn{font-size:10px;fill:#6e6e6e;font-weight:600}
.fld .fv{font-size:22px;font-weight:700;fill:#fff;text-anchor:middle} .fld .fv.sm{font-size:14px} .fld .fv.rs{font-size:17px}
.fld .fs{font-size:11.5px;fill:#d0d0d0;text-anchor:middle} .fld .fs.sm{font-size:9.5px} .fld .fs.rs{font-size:10.5px}
.fld .fol{fill:#2c2c2e;stroke:#5a5a5e;stroke-width:1} .fld .fot{font-size:9px;font-weight:700;fill:#d0d0d0;text-anchor:middle}
.fld .fqb{fill:#2c2c2e;stroke:#8e8e8e;stroke-width:1.2}
.fkk{display:flex;gap:6px} .fgp{margin-top:0} .fbk span{margin-left:0!important}
/* the football cards' tile: the hit-rate box's look (a dark rounded tile, a small label, one bold number) */
.t3s{display:grid;grid-template-columns:repeat(3,1fr);gap:6.1px}
.t3s.c7{grid-template-columns:repeat(7,1fr);gap:4px}
.t3{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1.5px;min-width:0;min-height:56px;padding:6px 3px 5px;border-radius:5px;background:#222;text-align:center}
.t3 i{display:block;max-width:100%;overflow:hidden;font-style:normal;font-size:9.6px;line-height:12px;color:#fff}
.t3 i.pc{color:#8e8e8e}
.t3 b{font-size:16px;line-height:19px;font-weight:600;color:#fff;font-variant-numeric:tabular-nums}
.t3 b.up{color:var(--grn)} .t3 b.dn{color:var(--red)}
.t3 small{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:10px;line-height:12px;color:#8e8e8e;font-variant-numeric:tabular-nums}
.t3.hi{box-shadow:inset 0 0 0 1.5px #38bdf8} .t3.hi i{color:#38bdf8}
.c7 .t3{min-height:50px} .c7 .t3 b{font-size:13.4px} .c7 .t3 small{font-size:9px}
.cov b.up{color:var(--grn)} .cov b.dn{color:var(--red)} .cov b{font-weight:600}
.cov{table-layout:fixed;width:100%} .cov td:first-child{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cov td small{font-size:10.5px;color:#8e8e8e;margin-right:4px} .cov tr.out td{opacity:.55} .cov .tg{margin-left:2px}

.mt.ml{margin-top:14px}
.sx{position:relative;flex:1;min-width:0;display:flex;align-items:center;height:42.8px;padding:0 16px;border-radius:21.4px;
border:1px solid rgba(255,255,255,.1);background:#101010;box-shadow:inset 0 1px 0 rgba(255,255,255,.06)}
.sx svg{flex:none;width:17px;height:17px;color:var(--grn)}
.sx input{position:absolute;inset:0;width:100%;height:100%;padding:0 34px 0 44px;border:0;border-radius:21.4px;background:none;
font-size:16px;outline:none;color:#fff;-webkit-appearance:none;appearance:none}
.sx input::-webkit-search-cancel-button{display:none}
.sx .ph3{flex:1;text-align:center;font-size:14.7px;color:#8e8e8e;pointer-events:none;white-space:nowrap}
.sx .ph3 b{color:#fff;font-weight:600}
.sx.has .ph3,.sx:focus-within .ph3{visibility:hidden}
.sx .clr{position:absolute;right:9px;top:11.4px;z-index:1;width:20px;height:20px;padding:0;border:0;border-radius:50%;
background:#3a3a3c;color:#000;font-size:13px;line-height:20px}
.gcs{display:flex;gap:8.7px;overflow-x:auto;margin-top:8.8px;padding:0 15.3px;scrollbar-width:none}
.gcs::-webkit-scrollbar{display:none}
.gc0,.gc{flex:none;height:46.4px;border:1px solid #333;border-radius:9.6px;background:#181818;color:#fff;padding:0;
box-shadow:inset 0 1px 0 rgba(255,255,255,.05)}
.gc0{display:flex;flex-direction:column;align-items:center;justify-content:center;width:63.4px;background:#161616;color:#9a9a9a;
font-size:8.5px;line-height:11px}
.gc0 i{font-style:normal}
.gc{display:flex;align-items:center;justify-content:space-between;width:115px;padding:0 7px 0 7px}
.gt{display:flex;flex-direction:column;gap:2px;padding-top:2px}
.gt span{display:flex;align-items:center;gap:6px;font-size:13.4px;line-height:16.5px}
.gt img{width:13px;height:13px}
.gc em{font-style:normal;font-size:8.4px;color:#9a9a9a;white-space:nowrap;padding-top:2px}
.gc em .lv{color:var(--red);font-weight:700}
.gc[aria-pressed="true"],.gc0[aria-pressed="true"]{background:#2e2e2e;border-color:#555}
.ldv{height:1px;margin-top:8.9px;background:#363636}
.lst{padding-bottom:calc(var(--sb) + 110px)}
.pr{position:relative;display:block;width:100%;height:113px;padding:0 15.3px;border:0;border-bottom:1px solid #343434;
background:none;text-align:left;color:#fff;transition:background-color .25s}
.pr:active{background:#161616;transition:none}
.av{position:absolute;left:15.3px;top:8px;width:45.4px;height:45.4px;border-radius:50%;background:#343434;overflow:hidden}
.av .hs{position:absolute;left:-9px;top:1px;width:63px;height:auto}
.who{position:absolute;left:69.5px;top:9px;right:120px}
.nm{font-size:15.4px;line-height:19px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nm .cd{margin-left:3px;font-size:12.6px;font-weight:400;color:#9a9a9a}
.lin{margin-top:.5px;font-size:15.4px;line-height:19px;font-weight:400}
.oc{position:absolute;top:11px;width:60px;text-align:center}
.oc i{display:block;font-style:normal;font-size:12.6px;line-height:19px;color:#9a9a9a}
.oc b{display:block;margin-top:1px;font-size:15.6px;line-height:19px;font-weight:400}
.oc.o{left:265.8px} .oc.e{left:329px}
.up{color:var(--grn)!important} .dn{color:var(--red)!important} .md{color:var(--yel)!important}
.bx6{position:absolute;left:15.3px;right:15.3px;top:61.3px;display:grid;grid-template-columns:repeat(6,1fr);gap:6.1px}
.bx6>div{height:41.5px;border-radius:5px;background:#222;text-align:center;padding-top:5.6px}
.bx6 i{display:block;font-style:normal;font-size:9.6px;line-height:12px;color:#fff}
.bx6 b{display:block;margin-top:1.6px;font-size:13.4px;line-height:16px;font-weight:600;color:#fff}
.bx6 b.sm{color:#8e8e8e;font-weight:500}
.lin{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mv{margin-left:6px;font-size:11px;color:#a8a8a8;vertical-align:1px}
.pl{display:inline-block;margin-left:7px;padding:1px 5px 0;border-radius:4px;background:rgba(255,255,255,.09);color:#d2d2d2;
font-size:10px;line-height:14px;font-weight:600;letter-spacing:.01em;vertical-align:2px;white-space:nowrap}
.pl.up{background:rgba(40,218,142,.15);color:var(--grn)} .pl.dn{background:rgba(255,69,58,.16);color:#ff6a60}
.mu{color:#8e8e8e!important}
.tg{display:inline-block;margin-left:5px;padding:1px 5px 0;border-radius:4px;font-size:9.5px;font-weight:800;
letter-spacing:.04em;vertical-align:1.5px}
.tq{background:rgba(255,214,10,.18);color:var(--yel)} .to{background:rgba(255,69,58,.2);color:var(--red)}
.tp{background:rgba(48,209,88,.16);color:var(--grn)} .tl{background:var(--red);color:#fff}
.tf{background:rgba(255,159,10,.18);color:var(--org)} .tn{background:var(--g3);color:var(--l2)}
.lhd{display:flex;justify-content:space-between;padding:12px 15.3px 8px;font-size:11.5px;color:#8e8e8e;border-bottom:1px solid #343434}
.empty{padding:56px 24px;text-align:center;color:var(--l2);font-size:15px;line-height:1.4}
/* the Injuries view: prop-row look; the boxes are the teammates who took his start / minutes */
.ir .lin{font-size:13.6px;color:#b0b0b0}
.ir:not(.ror) .lin{max-width:190px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lhd.lcol{position:relative} .lhd.lcol i{position:absolute;bottom:8px;width:60px;text-align:center;font-style:normal}
.lhd.lcol i.o{left:265.8px} .lhd.lcol i.e{left:329px}
.oc.ocv b{margin-top:20px} .oc.ocv i{font-size:10.5px;line-height:13px;color:#7c7c7c}
.bx4{position:absolute;left:15.3px;right:15.3px;top:61.3px;display:grid;grid-template-columns:repeat(4,1fr);gap:6.1px}
.ijb{display:block;width:100%;min-width:0;height:41.5px;padding:5.6px 4px 0;border:0;border-radius:5px;background:#222;color:#fff;text-align:center}
button.ijb:active{background:#333}
.ijb i{display:block;font-family:system-ui,-apple-system,"Roboto Condensed",sans-serif;font-stretch:66%;font-style:normal;font-size:10.4px;
line-height:12px;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ijb b{display:block;margin-top:1.6px;font-size:13.4px;line-height:16px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ijb b.sm{color:#8e8e8e;font-weight:500}
.ijb small{font-size:11px;font-weight:500;color:#9a9a9a}
.pr.ir0{height:62px;contain-intrinsic-size:auto 62px}
.pr.ir:has(+ .ijt){border-bottom:0}
.ijt{display:flex;align-items:center;gap:6px;width:100%;height:30px;padding:0 15.3px;border:0;border-bottom:1px solid #343434;
background:transparent;color:#8e8e8e;font-size:12.5px;text-align:left}
.ijt:active{background:#1c1c1c}
.ijt b{min-width:17px;height:17px;padding:0 5px;border-radius:9px;background:rgba(10,132,255,.2);color:#64b5ff;font-size:11px;line-height:17px;text-align:center}
.ijt i{margin-left:auto;font-style:normal;font-size:15px;color:#b0b0b0;transition:transform .2s} .ijt[aria-expanded="true"] i{transform:rotate(180deg)}
.ijp{padding:2px 15.3px 12px;border-bottom:1px solid #343434;background:#121212}
.ijs{margin:10px 0 6px;font-size:11px;font-weight:700;letter-spacing:.04em;color:#8e8e8e;text-transform:uppercase}
.ijh{display:flex;align-items:baseline;gap:8px;padding:3px 0;font-size:13.4px;color:#d0d0d0}
.ijh i{flex:none;width:92px;font-style:normal;font-size:12px;color:#8e8e8e} .ijh .tg{flex:none}
.ijw{padding:7px 0;border-top:1px solid #262626;font-size:13.6px;line-height:1.35;color:#e6e6e6}
.ijw:first-of-type{border-top:0}
.ijm{margin-bottom:2px;font-size:11.5px;color:#8e8e8e}
.ijz{padding:3px 0;font-size:13px;color:#6e6e6e}
.pr.irp{height:130px;contain-intrinsic-size:auto 130px}   /* a practice line (the NFL): the boxes a line lower */
.pr.irp .bx4{top:78.3px}
.pr.ir0.irp{height:79px;contain-intrinsic-size:auto 79px}
.empty b{display:block;margin-bottom:6px;color:var(--l1);font-size:18px}
.empty button{margin-top:16px}
.btn{height:46px;padding:0 20px;border:1px solid rgba(255,255,255,.15);border-radius:23px;background:none;color:#fff;font-size:16px;font-weight:600}
.btn.pri{border-color:#fff;background:#fff;color:#000}
.ban{margin:10px 15.3px 0;padding:10px 12px;border-radius:12px;background:rgba(255,159,10,.14);color:var(--org);font-size:13px;
font-weight:600}
.ban.err{background:rgba(255,69,58,.15);color:var(--red)}
.sk{position:relative;overflow:hidden;height:113px;border-bottom:1px solid #343434;background:#141414}
/* the shimmer: a band sliding across on the compositor (a moving background repaints every frame) */
.sk::after,.bxsk i::after,.bxsk b::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(29,29,29,0),#1d1d1d,rgba(29,29,29,0));
transform:translateX(-100%);animation:sk 1.1s infinite;will-change:transform}
@keyframes sk{to{transform:translateX(100%)}}
@media (prefers-reduced-motion:reduce){.sk::after,.bxsk i::after,.bxsk b::after{animation:none;opacity:0}}
/* markets view */
/* floating tab bar */
.tb{position:fixed;left:15.3px;right:15.3px;bottom:max(var(--sb),10px);z-index:25;display:flex;align-items:center;
justify-content:space-between;pointer-events:none;transition:transform .35s cubic-bezier(.32,.72,0,1),opacity .25s}
.tb>*{pointer-events:auto}
.tb.away{transform:translateY(140%);opacity:0}
.glass{border:1px solid rgba(255,255,255,.2);background:rgba(36,36,36,.38);
-webkit-backdrop-filter:blur(7px) saturate(150%);backdrop-filter:blur(7px) saturate(150%);
box-shadow:0 10px 30px rgba(0,0,0,.5),inset 0 1px 1px rgba(255,255,255,.12),inset 0 -1px 1px rgba(255,255,255,.05)}
.tbc{display:flex;align-items:center;width:249.8px;height:62px;padding:0;border-radius:31px}
.tbc button{position:relative;flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;height:53px;
padding:0 0 1px;border:0;border-radius:26.5px;background:none;color:#fff;font-size:10.4px;transition:background-color .2s}
.tbc button svg{width:22px;height:22px;margin-bottom:-1.5px}
.tbc button[aria-pressed="true"]{background:rgba(255,255,255,.12)}
.tbf{position:relative;width:62.9px;height:62.9px;padding:0;border-radius:50%;color:#fff;display:flex;align-items:center;justify-content:center}
.tbf svg{width:22px;height:17px}
.tbf b{position:absolute;right:6px;top:6px;min-width:17px;height:17px;padding:0 4px;border-radius:9px;background:#fff;
color:#000;font-size:11px;font-weight:700;line-height:17px;text-align:center}
/* DvP table */
.dvt{display:grid;grid-template-columns:44px 1fr auto;align-items:center;min-height:42px;border-bottom:.5px solid var(--sep);font-size:15px}
.dvt img{width:22px;height:22px;vertical-align:-6px;margin-right:8px}
.dvt b{font-weight:600;font-variant-numeric:tabular-nums}
.dvt span:last-child{color:var(--l2);font-size:13px}
.seg{display:flex;align-items:center;height:42.4px;margin-top:10px;padding:0 3.5px;border:1px solid #2a2a2a;border-radius:21.2px;background:#101010}
.seg button{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:6px;height:35px;border:0;border-radius:17.5px;background:none;
font-size:13px;font-weight:600;color:#fff}
.seg button[aria-pressed="true"]{background:#313131}
.seg button img{width:16px;height:16px} .seg button svg{width:14px;height:14px;fill:currentColor}
/* chips: the chart filters' outline pills */
.chips{display:flex;flex-wrap:wrap;gap:8.3px;margin-top:10px}
.ipc{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:10px 0 2px;padding:0 15.3px} .ipc::-webkit-scrollbar{display:none} .ipc .chip{flex:none}
/* the NEW chip: its tag sits inside like a label (centred, even padding, a gap before the count) */
.ipc .chn{gap:6px;padding:0 13px 0 7px} .chn .tg{margin:0;padding:0 6px;height:18px;line-height:18px;border-radius:9px;font-size:10px;vertical-align:0}
.mt.rrl{margin:14px 15.3px 4px} .mt.rrl button{width:auto;padding:0 15px;white-space:nowrap} .mt.rrl button[aria-pressed="true"]{background:none}
.chip{display:inline-flex;align-items:center;height:30px;padding:0 13px;border:1px solid rgba(255,255,255,.15);border-radius:15px;background:none;
color:#fff;font-size:13px;font-weight:500}
.chip[aria-pressed="true"]{border-color:rgba(255,255,255,.3);background:#2a2a2a}
.chip{transition:background-color .2s,border-color .2s,color .2s}
/* ── bottom sheet ── */
.scrim{position:fixed;inset:0;z-index:40;background:rgba(0,0,0,.5);opacity:0;transition:opacity .34s ease;pointer-events:none}
.scrim.on{pointer-events:auto}
.scrim.on{opacity:1}
.sheet{position:fixed;left:0;right:0;bottom:0;z-index:41;max-height:86vh;overflow-y:auto;padding:8px 16px calc(var(--sb) + 16px);
border-top:1px solid #2a2a2a;border-radius:20px 20px 0 0;background:#0c0c0c;box-shadow:0 -12px 40px rgba(0,0,0,.6),0 120px 0 #0c0c0c,0 240px 0 #0c0c0c;
transform:translateY(100%);overscroll-behavior:contain}
.sheet.on{transform:none}
.sheet:focus{outline:none}
.grab{width:36px;height:5px;margin:0 auto 12px;border-radius:3px;background:#3a3a3a}
.sheet h2{margin:0 0 12px;font-size:20px;font-weight:700;letter-spacing:-.2px}
.sheet .kv,.sheet .opt,.sheet .dvt,.mrr{border-bottom-color:#262626}
.opt{display:flex;align-items:center;justify-content:space-between;width:100%;min-height:48px;padding:0 4px;border:0;
border-bottom:.5px solid var(--sep);background:none;font-size:17px;text-align:left}
.opt .ck{color:var(--grn);font-weight:700}
.fl{display:block;margin:12px 0 0}
.fl span{display:block;margin:0 0 8px;font-size:13.1px;font-weight:600}
.fl select,.fl input{width:100%;height:44px;padding:0 14px;border:1px solid #2a2a2a;border-radius:12px;background:#141414;color:#fff;font-size:17px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.sheet .acts{display:flex;gap:10px;margin-top:18px}
.sheet .acts .btn{flex:1}
/* ── player page ── */
.pg{position:fixed;inset:0;z-index:30;overflow-y:auto;background:var(--bg);transform:translateX(100%);
-webkit-overflow-scrolling:touch;overscroll-behavior:contain;box-shadow:-12px 0 32px rgba(0,0,0,.45)}
.pg.on{transform:none}
@media (prefers-reduced-motion:reduce){.pg,.sheet{transition:none}}
.pg .bar{padding-bottom:6px}
.c2 .bdn{fill:#8e8e93;opacity:.55} .c2 .dnl{fill:#8e8e93;font-size:10px;font-weight:700;letter-spacing:.3px}
.hero{display:flex;align-items:center;gap:14px;padding:4px 16px 0}
.hero .av{width:78px;height:78px}
.hero .av .hs{width:78px;height:78px}
.hero .av .lg{width:30px;height:30px}
.hero h2{margin:0;font-size:24px;font-weight:800;letter-spacing:-.02em;line-height:1.15}
.hero .sub{white-space:normal}
.box{margin:12px 16px 0;padding:14px;border-radius:18px;background:var(--g1)}
.box h3{margin:0 0 10px;font-size:13px;font-weight:600;color:var(--l2);text-transform:uppercase;letter-spacing:.03em}
.lc{display:flex;align-items:center;justify-content:space-between}
.lc .big{font-size:34px;font-weight:800;letter-spacing:-.02em}
.lc .big i{font-style:normal;font-size:16px;font-weight:700;color:var(--l2);margin-right:4px}
.stp{display:flex;gap:8px}
.stp button{width:44px;height:44px;border:1px solid rgba(255,255,255,.15);border-radius:22px;background:#141414;color:#fff;font-size:24px;font-weight:500;line-height:1}
.bks{margin-top:12px;border-top:.5px solid var(--sep)}
.bkr{display:grid;grid-template-columns:28px 1fr auto auto;align-items:center;gap:10px;min-height:52px;
border-bottom:.5px solid var(--sep);font-size:15px}
.bkr:last-child{border-bottom:0}
.bkr img{width:28px;height:28px;border-radius:7px}
.bkr .ln2{color:var(--l2);font-size:12px}
.bkr .od{min-width:62px;padding:6px 0;border-radius:8px;background:var(--g2);text-align:center;font-weight:700}
.bkr .od.best{background:rgba(48,209,88,.18);color:var(--grn)}
.bkr button.od{border:0;cursor:pointer}
.bkr .od[aria-pressed="true"]{box-shadow:inset 0 0 0 1px #5a5a5a}
.bkr .od.na{color:var(--l3);font-weight:500;font-size:12px}
.note{margin-top:8px;font-size:12px;line-height:1.35;color:var(--l3)}
.wins{display:flex;gap:8px;overflow-x:auto;margin:14px 0 0;padding:0 16px;scrollbar-width:none}
.wins::-webkit-scrollbar{display:none}
.win{flex:none;min-width:64px;padding:7px 10px 6px;border:0;border-radius:12px;background:var(--g1);text-align:center}
.win i{display:block;font-style:normal;font-size:11px;font-weight:600;color:var(--l2)}
.win b{display:block;font-size:16px;font-weight:800}
.win[aria-pressed="true"]{background:var(--l1);color:#000}
.win[aria-pressed="true"] i{color:rgba(0,0,0,.6)}
.win:disabled{opacity:.35}
.sum{display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:8px}
.sum .r{font-size:28px;font-weight:800;letter-spacing:-.02em}
.sum .r small{font-size:14px;font-weight:600;color:var(--l2);margin-left:4px}
.sum .a{text-align:right;font-size:13px;color:var(--l2);line-height:1.5}
.sum .a b{color:var(--l1)}
.chw{overflow-x:auto;margin:0 -14px;padding:0 14px;scrollbar-width:none}
.chw::-webkit-scrollbar{display:none}
svg.ch{display:block}
svg.ch text{fill:var(--l3);font-size:10px;font-weight:600}
svg.ch .vl{fill:var(--l1);font-size:12px;font-weight:800}
svg.ch .dt{font-size:9px;letter-spacing:-.03em}
svg.ch .ll{fill:#000;font-size:11px;font-weight:800}
svg.ch g.br:focus{outline:none} svg.ch g.br:focus-visible rect{stroke:var(--blue);stroke-width:2}
.rg{margin:16px 0 0}
.rg-h{display:flex;justify-content:space-between;align-items:baseline;font-size:13.2px;font-weight:600}
.rg-h b{font-size:12px;font-weight:500;color:#9a9a9a;font-variant-numeric:tabular-nums}
.rg .dual2{margin-top:10px}
.dual2{touch-action:pan-y;-webkit-user-select:none;user-select:none;cursor:pointer}
.sg{margin:16px 0 0}
.sg>span{display:block;margin:0 0 8px;font-size:13.1px;font-weight:600}
.sg .seg{margin:0}
/* the With / Without sheet: a teammate a row, Any / With / W/O on the right */
.mrr{display:flex;align-items:center;justify-content:space-between;gap:9px;min-height:58px;border-bottom:.5px solid var(--sep)}
.mrn{flex:1;min-width:0}
.av.mav{position:relative;left:auto;top:auto;flex:none;width:36px;height:36px}
.av.mav .hs{left:-7px;top:1px;width:50px}
.mrn b{display:block;font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mrn small{display:block;margin-top:2px;font-size:12px;color:#9a9a9a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.seg.mseg{flex:none;width:146px;height:34px;margin:0;padding:0 2.5px}
.seg.mseg button{height:27px;border-radius:13.5px;font-size:12px}
/* the Matchup page: a full page over the player's (the reference's measures, 402 pt wide) */
#mp{z-index:32}
.mpc{margin:6px 15.3px 0;padding:14px 14px 12px;border:1px solid #2a2a2a;border-radius:16px;background:linear-gradient(#171717,#111)}
.mpg{margin-bottom:12px} .mpg>span{display:block;margin-bottom:9px;font-size:15.4px;color:#fff} .mpg>span b{font-weight:700}
.mpg .mus-t{margin-left:0;margin-right:0}
/* its parts, two to a row in the page's boxes; an odd last one takes the row */
.mpx{display:grid;grid-template-columns:1fr 1fr;gap:6.1px}
.mpx>div{display:flex;flex-direction:column;justify-content:center;min-width:0;min-height:64px;padding:7px 4px;border-radius:5px;background:#222;text-align:center}
.mpx:not(.w1)>div:last-child:nth-child(odd),.mpx.w1>div:first-child,.mpx.w1>div:last-child:nth-child(even){grid-column:1/-1}
.mpx i{font-style:normal;font-size:12.6px;font-stretch:66%;line-height:15px;color:#a1a1a1}
.mpx b{margin-top:2px;font-size:17px;font-weight:600;line-height:21px;overflow-wrap:anywhere} .mpx small{margin-top:1px;font-size:12px;font-stretch:85%;line-height:15px;color:#a1a1a1}
.mpsm{margin:12px 15.3px 0} .mpsm>div{min-height:50px}
.mpft{display:flex;align-items:center;gap:10px;margin-top:12px}
.mpft>div{flex:1;display:flex;align-items:baseline;gap:6px} .mpft span{font-size:15px;color:#8e8e8e} .mpft b{font-size:17px;font-weight:500;color:#8e8e8e}
.seg.mprl{position:relative;margin:13px 15.3px 0;background:#161616} .mprl button{position:relative;z-index:1;min-width:0;background:none!important}
.rsb{display:inline-flex;align-items:center;justify-content:center;gap:2px;min-width:42px;height:27px;padding:0 6px;border-radius:5px;background:#222} .vs td.nil{color:#6e6e6e}
.rsb.up{background:rgba(40,218,142,.18);color:#fff!important} .rsb.dn{background:rgba(255,9,12,.2);color:#fff!important} .vs .rsb i{margin-right:2px;font-size:11px}
.mpft .cb{background:#1c1c1c}
.mpt{margin:40px 15.3px 0;font-size:21px;font-weight:700;letter-spacing:-.2px}
.mpf{display:flex;align-items:center;justify-content:space-between;gap:9px;margin:16px 15.3px 0;font-size:15.5px;font-weight:600;white-space:nowrap}
.dd{position:relative;display:inline-flex;align-items:center;gap:9px;height:27.3px;padding:0 12px;border:1px solid rgba(255,255,255,.2);border-radius:14px;
font-size:13.8px;font-weight:500}
.dd svg{width:11px;height:7px}
.dd select{position:absolute;inset:0;width:100%;height:100%;opacity:0;font-size:16px;-webkit-appearance:none;appearance:none}
table.vs{width:100%;margin-top:10px;border-collapse:collapse;table-layout:fixed}
.vs th{height:30px;padding:0;text-align:left;font-family:system-ui,-apple-system,"Roboto Condensed",sans-serif;font-stretch:66%;font-size:12.6px;
font-weight:400;color:#9a9a9a;border-bottom:1px solid #343434}
.vs td{height:42.8px;padding:0;font-size:15.4px;border-bottom:1px solid #343434;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vs th:first-child,.vs td:first-child{padding-left:15.3px}
.vs td i{font-style:normal;font-size:12.5px;margin-right:4px;vertical-align:1px}
.vs td.cd{font-size:13px;color:#9a9a9a} .vs td.cd b{font-weight:400;color:#e6e6e6}
.vs tr[data-g]{cursor:pointer} .vs tr[data-g]:active td{background:#161616}
.vsm{display:flex;align-items:center;gap:9px;height:26.6px;margin:20px auto 0;padding:0 13px;border:1px solid rgba(255,255,255,.2);border-radius:13.3px;
background:none;color:#fff;font-size:13.8px;font-weight:500}
.vsm svg{width:11px;height:7px;transition:transform .25s} .vsm[aria-expanded="true"] svg{transform:rotate(180deg)}
.vsk{margin:12px 15.3px 0} .vsk .sk{height:34px;margin-bottom:8px}
/* the shot chart card (the reference's card, under the recent games) */
.shc{margin:30px 15.3px 0;padding:0 14px 12px;border:1px solid #2a2a2a;border-radius:16px;background:linear-gradient(#171717,#111)}
.shc:empty{display:none}
.shh{position:relative;display:flex;align-items:center;justify-content:center;height:56px;margin:0 -14px 12px;border-bottom:1px solid #2a2a2a;
font-family:system-ui,-apple-system,"Roboto Condensed",sans-serif;font-stretch:66%;font-size:18px;font-weight:500;letter-spacing:.3px}
.shh .av{position:absolute;left:14px;top:9px;width:38px;height:38px}
.shh .av .hs{left:-7px;top:1px;width:52px}
.shh .shl0{position:absolute;right:14px;top:9px;width:38px;height:38px}
.shc .seg{position:relative} .shc .seg button{position:relative;z-index:1;background:none} .shc .seg .pill2{background:#313131}
/* the NBA zone cards' three views: a long last name ends in … rather than wrapping */
#shc .seg button,#asc .seg button,#rbc .seg button{display:block;min-width:0;padding:0 8px;line-height:35px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.shy{display:flex;align-items:center;gap:8px;margin:10px 0 4px} .shy .chip{height:28px;padding:0 12px}
.shy span{margin-left:auto;font-size:12.5px;color:#9a9a9a}
svg.shct{display:block;width:100%;height:auto;margin-top:6px}
.shct .shl{fill:none;stroke:#4a4a4a;stroke-width:2}
.shct text{text-anchor:middle;fill:#fff}
.shct .shv{font-size:24px;font-weight:700} .shct .shv.sm{font-size:19px}
.shct .shs{font-size:15px;fill:#cfcfcf}
.shk{display:flex;align-items:center;gap:8px;margin:8px 0 2px;font-size:11.5px;color:#9a9a9a}
.shk b{display:inline-block;width:9px;height:9px;margin-right:5px;border-radius:50%;vertical-align:-1px}
.shk b.d1{background:#28da8e} .shk b.d0{border:1.5px solid #ff453a}
.shk span:last-child{margin-left:auto}
.shmd{display:flex;gap:6px;margin-left:auto}
.shct .shz{stroke:#262626;stroke-width:1.5}
.shct .shhi{fill:none;stroke:#38bdf8;stroke-width:3} .shct .shst{font-size:20px;fill:#ffd60a}
.shct .shs.up{fill:#8af5c4} .shct .shs.dn{fill:#ffa29c} .fkey b.kst{margin-right:4px;font-weight:400;color:#ffd60a}
.shct .shm circle{fill:none;stroke:#ff453a;stroke-width:1.6;opacity:.7}
.shct .shk2 circle{fill:#28da8e;opacity:.85}
.shk i{flex:1;height:6px;border-radius:3px;background:linear-gradient(90deg,rgba(255,69,58,.62),#191919,rgba(40,218,142,.62))}
.shw{margin:18px 0 4px;font-size:15px;font-weight:700}
.shr span small,.shr b small{display:block;margin-top:2px;font-size:12px;font-weight:400;color:#9a9a9a}
.shr b em{font-style:normal}
.shc .shr{min-height:52px;border-bottom-color:#262626}
/* player search rows (any player), tappable box score rows */
.vpr{width:100%;text-align:left} .vpr .vgo{position:absolute;right:16px;top:20px;font-size:20px;color:#6e6e6e}
.bx tr[data-vp]{cursor:pointer} .bx tr[data-vp]:active td{background:#222}
.ir[data-vp]{cursor:pointer}
/* Lineups (beside Injuries): a card a game, each team's five as tiles, NEW for a starter outside its usual five */
.seg.ivs{margin:10px 15.3px 2px;position:relative} .seg.ivs button{position:relative;z-index:1;background:none} .seg.ivs .pill2{background:#313131}
.lug{margin:14px 15.3px 0;border:1px solid #2a2a2a;border-radius:16px;background:#121212;overflow:hidden}
.lugh{display:flex;justify-content:space-between;padding:10px 14px;font-size:11.5px;letter-spacing:.3px;color:#8e8e8e;text-transform:uppercase;border-bottom:1px solid #222}
.lut{padding:10px 12px 12px;border-bottom:1px solid #222} .lut:last-child{border-bottom:0}
.luth{display:flex;align-items:center;gap:8px;font-size:15px} .luth img{width:22px;height:22px} .luth em{margin-left:auto;font-style:normal;font-size:12px;color:#8e8e8e;text-align:right} .luth .tg{flex:none;white-space:nowrap}
.lur{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-top:10px}
.lus{display:flex;flex-direction:column;align-items:center;gap:3px;min-width:0;padding:7px 2px;border:1px solid #262626;border-radius:12px;background:#181818;color:#fff}
.lus:active{background:#222} .lus.new{border-color:var(--org)}
.lus .av{position:relative;left:auto;top:auto;width:40px;height:40px}
.lus .av .hs{left:-8px;top:1px;width:56px}
.lus b{max-width:100%;font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lus i{font-style:normal;font-size:10.5px;color:#9a9a9a;text-align:center} .lus.new i{color:var(--org);font-weight:700} .lus .tg{margin-left:2px}
.lus s{text-decoration:none;font-size:9px;font-weight:700;letter-spacing:0;color:#6f6f6f;white-space:nowrap} .lus s.bk{color:var(--grn)} .lus s.in{color:var(--org)}
.luh{margin:2px 0 8px;font-size:11.5px;color:#7c7c7c}
.lum{margin-top:9px;font-size:12.5px;color:#b0b0b0;line-height:1.7}
.lum b{margin-right:6px;font-size:10.5px;letter-spacing:.3px;color:#8e8e8e;text-transform:uppercase}
.lum button{padding:0;border:0;background:none;color:#e6e6e6;font-size:12.5px} .lum .tg{margin:0 0 0 4px}
/* Projected minutes under each team's five: a list that opens, the most minutes first */
.lmn{margin-top:10px;padding-top:9px;border-top:1px solid #222}
.lmn summary{display:flex;align-items:center;justify-content:space-between;list-style:none;cursor:pointer;font-size:10.5px;font-weight:700;letter-spacing:.3px;color:#8e8e8e;text-transform:uppercase;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
.lmn summary::-webkit-details-marker{display:none}
.lmn summary::after{content:"";width:7px;height:7px;margin-right:4px;border-right:1.5px solid #8e8e8e;border-bottom:1.5px solid #8e8e8e;transform:rotate(45deg) translate(-1.5px,-1.5px);transition:transform .38s cubic-bezier(.32,.72,0,1)}
.lmn[open]:not(.shut) summary::after{transform:rotate(-135deg) translate(-1.5px,-1.5px)}
.lmw{overflow:hidden}
.lmt tr.lsep td{border-top:2px solid #5c5c5c}
@media (prefers-reduced-motion:reduce){.lmn summary::after{transition:none}}
.lmt{width:100%;margin-top:6px;border-collapse:collapse;font-size:13px}
.lmt th{padding:2px 0 4px 10px;font-size:10px;font-weight:700;color:#8e8e8e;text-align:right}
.lmt td{padding:7px 0 7px 10px;border-top:1px solid #1f1f1f;color:#e6e6e6;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.lmt td:first-child,.lmt th:first-child{width:100%;padding-left:0;text-align:left;white-space:normal}
.lmt td:nth-child(3){color:#9a9a9a} .lmt td.up{color:var(--grn)} .lmt td.dn{color:var(--red)}
.lmt tr[data-vp]{cursor:pointer} .lmt tr[data-vp]:active td{background:#1c1c1c}
/* who guards him: the shot chart's card, the recent games' table */
.wg table.vs{margin-top:6px} .wg .vs th:first-child,.wg .vs td:first-child{padding-left:0}
.wg .vs td small{font-size:11px;color:#9a9a9a} .wg .vs tr:last-child td{border-bottom:0}
.wg .vs tr[data-vp]{cursor:pointer}
/* the Live tab: his stat so far against the line */
.pr.lvr{height:98px;contain-intrinsic-size:auto 98px}
.lvs{position:absolute;right:15.3px;top:14px;font-size:13px;font-weight:800;letter-spacing:.3px;color:#cfcfcf}
.lvs.up{color:var(--grn)} .lvs.dn{color:var(--red)}
.lvb{position:absolute;left:15.3px;right:15.3px;top:60px}
.lvbar{position:relative;height:8px;border-radius:4px;background:#262626;overflow:hidden}
.lvbar i{position:absolute;left:0;top:0;bottom:0;border-radius:4px;background:#5a5a5e}
.lvbar i.up{background:var(--grn)} .lvbar i.dn{background:var(--red)} .lvbar i.on{background:#2f9e6e}
.lvt{display:flex;justify-content:space-between;margin-top:7px;font-size:12.5px;color:#9a9a9a} .lvt b{font-size:14px;color:#fff}
/* game cards: a spread of 10+ */
.gc em .gsp{display:block;margin-top:2px;color:var(--org);font-weight:700}
.gc em .gsp.gup{color:#34c759}
.gc em .gsp.gno{color:#6e6e6e;font-weight:600}
.gc0.gcd{margin-left:6px;border-style:dashed;color:#c8c8c8}
/* role changes */
.pr.ror{height:82px;contain-intrinsic-size:auto 82px;width:100%;text-align:left}
/* the Flags view: a row per under play */

.ror .who{right:86px} .ror .lin{font-size:13.6px;color:#b0b0b0} .ror .lin b{color:#fff;font-weight:600} .ror small{font-size:11.5px;color:#7c7c7c}
.ros{margin-top:2px;font-size:12.5px;color:#9a9a9a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis} .ros span{color:var(--org)} .ror .ros{white-space:normal;line-height:16px}
.rod{position:absolute;right:15.3px;top:18px;font-size:19px;font-weight:800;text-align:right} .rod.up{color:var(--grn)} .rod.dn{color:var(--red)}
.rod i{display:block;font-style:normal;font-size:10.5px;font-weight:600;color:#8e8e8e}
/* WOWY */
.tbc[data-n="4"]{width:272px}
.tbc[data-n="2"]{width:168px}
.wtg{width:18px;height:18px;margin-right:6px;vertical-align:-4px}
.wyp{display:flex;gap:8px;overflow-x:auto;padding:10px 15.3px 2px;scrollbar-width:none} .wyp::-webkit-scrollbar{display:none}
.wyp .lus{flex:0 0 68px} .wyp .lus[aria-pressed="true"]{border-color:#fff;background:#262626}
.wyp .lus{position:relative} .wyb{position:absolute;z-index:2;top:4px;right:5px;padding:0 4px;border-radius:5px;background:var(--red);color:#fff;font-size:9px;font-weight:800;line-height:14px;text-decoration:none}
.wyb.on{background:var(--grn);color:#000}
.wyb{transition:opacity .22s,transform .32s cubic-bezier(.32,.72,0,1),background-color .22s,color .22s} .wyb.no{opacity:0;transform:scale(.4)}
/* the Off / On pill, as the other rails': it slides */
.wym .mseg{position:relative} .wym .mseg button{position:relative;z-index:1;background:none} .wym .mseg .pill2{background:#313131}
/* rows on their way to a new place pass over each other: solid while they move. A team still loading: the old one dims */
#wol{position:relative} #wol .gld{background:#0f0f0f} #wol .gone{position:absolute;left:0;right:0;z-index:-1;pointer-events:none}
.wyp,.wym,#wol{transition:opacity .24s} #wov.wait :is(.wyp,.wym,#wol){opacity:.4;transition-delay:.12s}
.wym{position:relative;display:flex;align-items:flex-start;gap:10px;padding:10px 15.3px 0} .wyt{flex:1;min-width:0;display:flex;align-items:center;gap:8px}
.wyt b{min-width:0;flex:1;font-size:12.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wym .seg.mseg{width:96px} .wym.w3{gap:8px} .wym.w3 .wyt{flex-direction:column;align-items:stretch;gap:4px} .wym.w3 .seg.mseg{width:auto}
.wyl{gap:10px} .wyl span:first-child{flex:none} .wyl span:last-child{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wyh{padding:10px 15.3px 0;font-size:12.5px;color:#9a9a9a} .wyh b{color:#fff;font-weight:600}
.ror.wys{opacity:.6} .ror.wme{background:#262626;box-shadow:inset 3px 0 0 #fff;opacity:1}
.mrn .wyk{display:block;margin-top:3px;font-size:12px;color:#fff;font-weight:600}
.seg.ivs button{font-size:12.5px}
/* the Stale tab: the other book's line under the move */
.pr.stl{height:88px;contain-intrinsic-size:auto 88px} .pr.stl .who{right:78px}
.pr.stl .oc.o,.pr.pp .oc.o{left:auto;right:15.3px}
.pr.pp .who{right:84px}
.pr.stl .sts{position:absolute;left:69.5px;right:15.3px;top:62px;font-size:12.6px;line-height:16px;color:#9a9a9a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pr.stl .sts b{color:#fff;font-weight:600}
/* the Line moved filter: the line from its open */
.lin .mvo{color:#9a9a9a} .lin .mv.up{color:var(--grn)} .lin .mv.dn{color:var(--red)}
/* the box score sheet: one height whatever is in it, so it never resizes while it rises; a skeleton of the box's shape */
.sheet[data-kind="box"]{height:86vh}
.sheet:is([data-kind="box"],[data-kind="filt"]) .seg{position:relative}
.sheet:is([data-kind="box"],[data-kind="filt"]) .seg button{position:relative;z-index:1;background:none}
.sheet:is([data-kind="box"],[data-kind="filt"]) .seg .pill2{background:#313131}
/* Sort & filter: the page's own rails and chips; the teams scroll in one row to the sheet's edges, a from - to pair shares a capsule */
.sheet[data-kind="filt"] .seg{background:#161616} .sheet[data-kind="filt"] .sg .chips{margin-top:0} .sheet[data-kind="filt"] .chip svg{width:13px;height:13px;margin-right:6px;fill:currentColor}
.frl2{position:relative;flex-wrap:nowrap;margin:0 -16px;padding:0 16px;overflow-x:auto;scrollbar-width:none} .frl2::-webkit-scrollbar{display:none} .frl2 .chip{flex:none} .frl2 img{width:17px;height:17px;margin-right:6px}
.frg input{flex:1;min-width:0;width:0;height:35px;padding:0;border:0;border-radius:17.5px;background:none;color:#fff;font-size:16px;text-align:center;-moz-appearance:textfield;appearance:textfield}
.frg input::-webkit-inner-spin-button{display:none} .frg input::placeholder{color:#6e6e6e} .frg i{flex:none;font-style:normal;font-size:12.6px;color:#a1a1a1}
.bxsk i,.bxsk b{position:relative;overflow:hidden;display:block;border-radius:8px;background:#141414}
.bxsk i:nth-child(1){width:62%;height:30px;margin:2px auto 8px} .bxsk i:nth-child(2){width:34%;height:14px;margin:0 auto 14px}
.bxsk i:nth-child(3){height:42px;border-radius:21px;margin-bottom:12px} .bxsk b{height:34px;margin-bottom:4px}
/* the box score sheet: a team's players, the name column pinned while the stats scroll sideways */
.bxh{display:flex;align-items:center;justify-content:center;gap:8px;font-size:16px}
.bxh img{width:26px;height:26px}
.bxh span{font-size:24px;font-weight:700} .bxh span.lo{color:var(--l2)}
.bxh i{font-style:normal;color:var(--l2)}
.bxs{margin:4px 0 12px;text-align:center;font-size:13px;color:var(--l2)}
.bxw{margin:12px 0 0;overflow-x:auto;-webkit-overflow-scrolling:touch;border:1px solid #2a2a2a;border-radius:13px;background:#141414}
table.bx{border-collapse:collapse;font-family:system-ui,-apple-system,"Roboto Condensed",sans-serif;font-stretch:66%;font-size:14.5px;
font-variant-numeric:tabular-nums;white-space:nowrap;color:#cfcfcf}
.bx th,.bx td{padding:8px 7px;text-align:right;border-bottom:.5px solid var(--sep)}
.bx th{font-size:11.5px;font-weight:500;color:#9a9a9a;letter-spacing:.2px}
.bx th:first-child,.bx td:first-child{position:sticky;left:0;z-index:1;max-width:142px;padding-left:12px;overflow:hidden;
text-overflow:ellipsis;text-align:left;background:#141414;color:#fff;font-stretch:100%;font-size:14px}
.bx th:last-child,.bx td:last-child{padding-right:12px}
.bx th,.bx td{border-bottom-color:#262626} .bx tr:last-child td{border-bottom:0}
.bx td.hi{color:#fff;font-weight:700} .bx th.hi{color:var(--grn)}
.bx tr.me td{background:#262626;color:#fff;font-weight:700}
.bx tr.bxd td{position:static;padding:12px 12px 4px;background:none;font-size:11.5px;font-weight:500;color:#9a9a9a}
.bx tr.tot td{font-weight:700;color:#fff}
.bxn{margin:10px 2px 0;font-size:13px;color:#9a9a9a;line-height:1.5}
.bxn b{margin-right:6px;font-size:11.5px;color:var(--l1)}
.sheet .acts.stk{position:sticky;z-index:3;bottom:calc(-16px - var(--sb));margin:0 -16px calc(-16px - var(--sb));padding:12px 16px calc(var(--sb) + 16px);background:#0c0c0c;
box-shadow:0 -1px 0 #262626}   /* it takes the sheet's bottom padding too, so its Done sits where every sheet's does */
.kv{display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:44px;border-bottom:.5px solid var(--sep);
font-size:15px}
.kv:last-child{border-bottom:0}
.kv span{color:var(--l2)}
.kv span small{margin-left:4px;font-size:12px;color:#7c7c7c}
.kv b{text-align:right;font-weight:600}
.rk{display:inline-block;min-width:34px;margin-left:8px;padding:3px 6px;border-radius:7px;font-size:12px;font-weight:800;text-align:center}
.rk.g{background:rgba(48,209,88,.18);color:var(--grn)} .rk.r{background:rgba(255,69,58,.18);color:var(--red)}
.rk.n{background:var(--g2);color:var(--l2)}
.rel{display:flex;gap:10px;overflow-x:auto;margin:0 -14px;padding:0 14px;scrollbar-width:none}
.rel::-webkit-scrollbar{display:none}
.rc{flex:none;width:150px;padding:10px;border:0;border-radius:14px;background:var(--g2);text-align:left}
.rc .nm{font-size:14px}
.rc .sub{font-size:12px}
details.log summary{display:flex;justify-content:space-between;align-items:center;min-height:30px;list-style:none;
font-size:13px;font-weight:600;color:var(--l2);text-transform:uppercase;letter-spacing:.03em}
details.log summary::-webkit-details-marker{display:none}
details.log summary:after{content:"Show";text-transform:none;letter-spacing:0;color:var(--blue);font-weight:500;font-size:15px}
details.log[open]:not(.shut) summary:after{content:"Hide"}
table{width:100%;margin-top:8px;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th{padding:6px 4px;border-bottom:.5px solid var(--sep);font-size:11px;font-weight:600;color:var(--l3);text-align:left}
td{padding:9px 4px;border-bottom:.5px solid var(--sep)}
th.r,td.r{text-align:right}
.ov{color:var(--grn);font-weight:800} .un{color:var(--red);font-weight:800} .pu{color:var(--l2);font-weight:800}
.live{display:flex;align-items:center;gap:10px;font-size:17px;font-weight:700}
.end{height:calc(var(--sb) + 30px)}
/* ── player page: measured from the user's reference (iPhone 16 Pro, 402 pt wide; 1 pt = 2.29 px) ── */
.pg{background:#0f0f0f;--red:#ff090c;--grn:#28da8e}
@supports (color:color(display-p3 1 0 0)){.pg{--red:color(display-p3 1 .035 .047);--grn:color(display-p3 .157 .855 .557)}}
.ph{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:8.3px;height:calc(var(--st) + 42.8px);
padding:var(--st) 15.3px 0;pointer-events:none}
.ph>*{pointer-events:auto}
/* what scrolls under the floating header fades out behind its title, as on the reference */
.ph::before{content:"";position:absolute;left:0;right:0;top:0;bottom:-22px;z-index:-1;pointer-events:none;
background:linear-gradient(#000 0,#000 calc(100% - 34px),rgba(0,0,0,0))}
.cb{flex:none;display:inline-flex;align-items:center;justify-content:center;width:42.8px;height:42.8px;border-radius:50%;
border:1px solid rgba(255,255,255,.1);background:rgba(19,19,19,.86);color:#fff;box-shadow:0 2px 10px rgba(0,0,0,.55);
-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px)}
.cb svg{width:19px;height:19px}
.cb.fav{color:var(--yel)} .cb.fav svg{fill:var(--yel)}
#pg .ph-t{opacity:0;transition:opacity .2s;left:64px;right:156px;align-items:flex-start;text-align:left}
#cmb{transition:background-color .25s,color .25s}
.cb[aria-pressed="true"]#cmb{background:#fff;color:#000}
#pg .ph.tt .ph-t{opacity:1}
.ph-t{position:absolute;left:110px;right:110px;top:var(--st);height:42.8px;display:flex;flex-direction:column;
justify-content:center;text-align:center;line-height:1.15;text-shadow:0 1px 6px rgba(0,0,0,.6)}
.ph .sp2{flex:1}
.ph-t b{display:block;font-size:14.3px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ph-t span{display:block;margin-top:2.5px;font-size:11.6px;color:#9d9d9d;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mt{height:43.7px;margin:8px 15.3px 0;border:1px solid rgba(255,255,255,.1);border-radius:22px;background:#161616;overflow:hidden;
box-shadow:inset 0 1px 0 rgba(255,255,255,.07)}
.mt-in{display:flex;align-items:center;height:100%;overflow-x:auto;padding:0 3.5px;scrollbar-width:none}
.mt-in::-webkit-scrollbar{display:none}
.mt-in{position:relative}
.mt button{position:relative;z-index:1;flex:none;width:72.48px;height:35px;padding:0;border:0;border-radius:17.5px;background:none;color:#fff;font-size:13px;
transition:color .25s}
.mt button[aria-pressed="true"]{background:#313131;color:#fff}
.hro{position:relative;height:150px;margin-top:12.5px;padding:4px 15.3px 0;border-bottom:1px solid #343434;overflow:hidden}
.hro-l{position:relative;z-index:1;max-width:60%}
.hro-l h2{margin:0;font-size:20.2px;font-weight:600;line-height:24px;letter-spacing:-.01em}
.hro-s{font-size:12.4px;line-height:17.5px;color:#9b9b9b}
.hro-s:first-of-type{margin-top:3.5px}
.tlg{position:absolute;left:0;top:89.5px;display:flex;align-items:center;justify-content:center;width:43.7px;height:43.7px;border-radius:50%}
.tlg img{width:30px;height:30px}
.hro-i{position:absolute;right:4px;bottom:0;height:143px;width:auto}
.sg2{padding:14px 15.3px 0}
/* the line: a capsule like the rails, the side and the stat with it; the steppers at its ends */
.lnr{display:flex;align-items:center;height:32px;padding:0 2.5px;border:1px solid #2a2a2a;border-radius:16px;background:#161616}
.lnr #lnb{flex:1;display:flex;align-items:center;justify-content:center;gap:5px;min-width:0;height:100%;padding:0;border:0;background:none;color:#fff;font-size:14.6px;white-space:nowrap}
.lnr #lnb b{font-weight:700} .lnr #lnb svg{flex:none;width:11px;height:8px;margin-left:2px;color:#a1a1a1}
.lstp{position:relative;width:25px;height:25px;flex:none;padding:0;border:0;border-radius:12.5px;background:#313131;color:#fff;font-size:16px;line-height:1}
.lstp::after{content:"";position:absolute;inset:-9px}
.lstp:active{background:#3a3a3a;transform:scale(.88)}
/* the list's hit-rate boxes, for his average, hit rate, rank and opponent; the matchup wheel is the right third */
.stm{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:7px;margin-top:7px}
.cells{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}
.cells>div,.cells>button{min-width:0;display:flex;flex-direction:column;justify-content:center;height:46px;padding:0 2px;border:0;border-radius:5px;background:#222;text-align:center;color:#fff;overflow:hidden}
.cells i{display:block;font-style:normal;font-size:11.4px;line-height:13px;color:#a1a1a1;white-space:nowrap}
.cells b{display:flex;align-items:center;justify-content:center;gap:1px;margin-top:3px;font-size:15.6px;font-stretch:62%;line-height:18px;font-weight:500;white-space:nowrap}
.cv{margin-left:5px;color:#a1a1a1;font-size:15px;line-height:1}
.tri{font-size:11.5px;margin-right:1px}
.cells .vs{color:#a1a1a1;font-size:14.9px;margin-right:3px} .tri.up{color:var(--grn)} .tri.dn{color:var(--red)}
.muc{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;min-width:0;padding:0;border:0;border-radius:5px;background:#222;color:#fff}
.muc svg{display:block;width:78px;height:78px;margin-top:-5px} .muc text{text-anchor:middle;fill:currentColor} .muc .gn{font-size:21px;font-weight:600}
.muc>span{position:absolute;left:0;right:0;bottom:7px;font-size:11.4px;line-height:13px;color:#a1a1a1;white-space:nowrap} .muc .cv{margin-left:3px;font-size:12px}
.mus-h{display:flex;align-items:baseline;justify-content:space-between;gap:10px} .mus-h b{font-size:15.4px;line-height:19px;font-weight:600} .mus-h span{font-size:12.6px;color:#a1a1a1;white-space:nowrap}
.mus-t{position:relative;display:grid;grid-template-columns:repeat(3,1fr);gap:3px;margin:9px 6px 8px}
.mus-t i{height:5px;border-radius:2.5px;opacity:.28} .mus-t i.on{opacity:1}
.mus-t .bad{background:var(--red)} .mus-t .mid{background:var(--yel)} .mus-t .good{background:var(--grn)}
.mus-t u{position:absolute;top:-4px;width:13px;height:13px;margin-left:-6.5px;border:3px solid #131313;border-radius:50%;background:#fff;box-sizing:border-box;outline:1.5px solid #fff;outline-offset:-3px}
.mus-f{display:flex;align-items:center;justify-content:space-between;font-size:12px;line-height:15px;color:#a1a1a1} .mus-f b{font-size:13.4px;font-weight:600;color:#fff}
.c2w{position:relative;margin-top:1px;padding:0 15.3px;overflow-x:auto;scrollbar-width:none}
.c2w::-webkit-scrollbar{display:none}
svg.c2{display:block}
.c2s{display:flex;width:max-content}
.c2s svg.c2y{position:sticky;left:-15.3px;z-index:1;flex:none;margin:0 -35px 0 -15.3px;overflow:visible;   /* sticks at the screen's edge (the scroller's content edge, less its margin) */
background:linear-gradient(90deg,#0f0f0f 80%,rgba(15,15,15,0))}
svg.c2 .ax{fill:#9a9a9a;font-size:14.5px}
svg.c2 .lx{fill:#fff;font-size:14.9px}
svg.c2 .mn{fill:#fff;font-size:15.5px;font-weight:600}
svg.c2 .vv{fill:#0b0b0b;font-size:14.9px;font-weight:400}
svg.c2 .vw{fill:#fff;font-size:14.9px;font-weight:400}
svg.c2 .xl{fill:#9a9a9a;font-size:10.5px}
svg.c2 g.br:focus{outline:none} svg.c2 g.br:focus-visible rect{stroke:var(--blue);stroke-width:2}
.wrow{display:flex;align-items:center;gap:9.6px;margin:17.5px 15.3px 0}
.wcap{position:relative;flex:1;display:flex;height:42.4px;padding:0 3.5px;align-items:center;border:1px solid #2a2a2a;border-radius:21.2px;
background:#161616;overflow-x:auto;scrollbar-width:none}
.wcap::-webkit-scrollbar{display:none}
.wc{position:relative;z-index:1;flex:1;min-width:0;height:35px;padding:0;border:0;border-radius:17.5px;background:none;text-align:center;line-height:1.35}
.wc i{display:block;font-style:normal;font-size:10.7px;font-weight:500;color:#fff}
.wc b{display:block;font-size:11.8px;font-weight:700}
.wc b.up{color:var(--grn)} .wc b.dn{color:var(--red)}
#mtl button[aria-pressed="true"],#pml button[aria-pressed="true"],.wc[aria-pressed="true"],.tbc button[aria-pressed="true"]{background:none}
.wc:disabled{opacity:.35}
.qrow{display:flex;margin:9.6px 15.3px 0}
.qcap{height:35px;padding:0 3px;border-radius:17.5px}
.qcap .wc{height:28px;border-radius:14px}
.qcap .wc i{font-size:12.4px;font-weight:600;color:#9a9a9a;transition:color .2s}
.qcap .wc[aria-pressed="true"] i{color:#fff}
.qnt{font-size:13px;line-height:1.4;color:var(--l2)} .qnt b{color:#fff;font-weight:600}
.fb{width:42.8px;height:42.8px}
.fb svg{width:19px;height:15px}
.cf{margin:18px 15.3px 0}
.cf-h{display:flex;align-items:center;gap:10.5px;height:19.2px}
.cf-h h3{margin:0;font-size:12px;font-weight:600}
.ca{height:19.2px;padding:0 9.2px;border:1px solid #4a4a4a;border-radius:9.6px;background:#171717;font-size:8.4px}
.fcs{display:flex;flex-wrap:nowrap;gap:8.3px;margin:17.2px -15.3px 0;padding:0 15.3px;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}
.fcs::-webkit-scrollbar{display:none}
.fcs .fc{flex:none}
.fcs.fcw{margin-top:8.3px} .rp-b small{font-size:12px;color:#9a9a9a}
.fc{display:inline-flex;align-items:center;gap:0;height:26.2px;padding:0 12px;border:1px solid rgba(255,255,255,.15);border-radius:13.1px;
background:#141414;font-size:12.8px;letter-spacing:-.25px;color:#fff;box-shadow:inset 0 1px 0 rgba(255,255,255,.07);
transition:background-color .22s,border-color .22s,transform .16s}
.fc svg{width:13px;height:12px;margin-right:7px}
.fc em{font-style:normal;margin-left:.3em} .fc em.good{color:var(--grn)} .fc em.bad{color:var(--red)} .fc em.mid{color:var(--yel)}
.fc.on{background:#2a2a2a;border-color:rgba(255,255,255,.2)}
.rp{margin:17.3px 0 0}
.rp-h{display:flex;justify-content:space-between;align-items:baseline;height:16px}
.rp-h span{font-size:13.2px;font-weight:600}
.rp-h b{font-size:12px;font-weight:500;color:#9a9a9a;font-variant-numeric:tabular-nums}
.dual2{position:relative;height:35px;margin-top:13.5px;border:1px solid #2a2a2a;border-radius:17.5px;background:#141414}
.dual2 .fil{position:absolute;top:4px;height:25px;border-radius:12.5px;background:linear-gradient(#3d3d3d,#333)}
.dual2 .th{position:absolute;top:3.5px;width:26px;height:26px;margin-left:-13px;border-radius:50%}
.dual2 .th::after{content:"";position:absolute;left:12px;top:7px;width:2px;height:12px;border-radius:1px;background:#777}   /* a grip: the ends drag */
.rp-b{display:flex;justify-content:space-between;margin:2px 10px 0 13px;font-size:15px;line-height:17px;font-variant-numeric:tabular-nums}
.sec2{margin:28px 15.3px 0}
.sec2 h3{margin:0 0 10px;font-size:13.1px;font-weight:600}
.box0{padding:12px;border:1px solid #2a2a2a;border-radius:13px;background:#141414;font-size:14px}
.box0 .kv{font-size:14px;min-height:40px}
.kv.nws{display:block;padding:10px 0}
.kv.nws p{margin:4px 0 0;font-size:14px;line-height:19px;color:#fff}
.gst{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
.gst th{height:32px;font-size:12px;font-weight:500;color:#8e8e8e;text-align:right;border-bottom:.5px solid var(--sep)}
.gst th small{font-size:11px;color:#5f5f5f}
.gst td{height:38px;text-align:right;font-weight:600;border-bottom:.5px solid var(--sep)}
.gst td:first-child{text-align:left;font-weight:400;color:var(--l2)}
.gst tr:last-child td{border-bottom:0}
.gst th.on{color:#fff} .gst td.on{background:rgba(255,255,255,.06)}
.gst td.up{color:var(--grn)} .gst td.dn{color:var(--red)}
/* game cards: a team on a back-to-back */
.gc .gt .b2t{color:var(--org)}
/* referees */
.zft{margin-top:6px;font-size:11.5px;color:#9a9a9a}
.shct.rdct{margin-top:8px}
.rdct .rdv{font-size:12px;font-weight:700} .rdct .rds{font-size:9px;fill:#cfcfcf}
.shw small{display:block;margin-top:2px;font-size:11.5px;font-weight:400;color:#8e8e8e}
.rft td{height:46px;line-height:1.15} .rft td small{display:block;margin-top:1px;font-size:11px;color:#8e8e8e}
.rft td.up{color:var(--grn)} .rft td.dn{color:var(--red)} .rft tr.cr td{font-weight:700}
/* combo checker */
.cbp{position:fixed;right:15.3px;bottom:calc(max(var(--sb),10px) + 74px);z-index:35;display:flex;align-items:center;gap:6px;height:40px;
padding:0 14px 0 12px;border-radius:20px;color:#fff;font:inherit;font-size:14px;font-weight:600}
.cbp[hidden]{display:none} .cbp svg{width:19px;height:19px}
.empty .ebt{display:flex;justify-content:center;gap:10px;margin-top:14px} .empty .ebt .btn{margin:0;padding:0 18px;width:auto}
.cbon .lst{padding-bottom:calc(var(--sb) + 160px)} .cbon .end{height:calc(var(--sb) + 80px)}
.cbp b{min-width:20px;height:20px;padding:0 5px;border-radius:10px;background:#fff;color:#000;font-size:12px;line-height:20px;text-align:center}
.cbl{display:flex;align-items:center;gap:10px;min-height:56px;border-bottom:.5px solid var(--sep)}
.cbl .av{position:relative;left:0;top:0;flex:none;width:38px;height:38px} .cbl .av .hs{left:-7px;width:52px}
.cbl div{flex:1;min-width:0} .cbl b{display:block;font-size:15px} .cbl span{font-size:13px;color:var(--l2)}
.cbl em{font-style:normal;font-size:15px;font-weight:700}
.cbl .x{flex:none;width:32px;height:32px;border:0;border-radius:50%;background:#222;color:#bbb;font-size:18px;line-height:1}
.cbw{position:relative;margin:14px 0 4px} .cbw button{position:relative;z-index:1;background:none} .cbw .pill2{background:#313131}
.cbr{display:grid;grid-template-columns:repeat(auto-fit,minmax(0,1fr));gap:8px;margin:12px 0}
.cbr div{padding:10px 8px;border:1px solid #2a2a2a;border-radius:13px;background:#141414;text-align:center}
.cbr b{display:block;font-size:20px;font-weight:800} .cbr span{font-size:11.5px;color:var(--l3)}
.cbt th small{display:block;font-size:10px} .cbt th:first-child{text-align:left} .cbt td small{color:#7c7c7c;font-weight:400}
.pg details.log summary{font-size:13.1px;text-transform:none;letter-spacing:0;color:#fff}
/* books table (measured: header 31.5 pt with a 23 pt LINE pill, rows 39.7 pt, columns at 15.3 / 136.8 / 226.3 / 310.7 pt) */
.bkt{margin-top:28.3px}
.bkh,.bkr2{display:grid;grid-template-columns:121.5px 89.5px 84.4px 1fr;align-items:center;padding:0 15.3px;border-bottom:1px solid #262626}
.bkh{height:39.4px;font-size:14.3px;font-weight:500;color:#9a9a9a}
.lnp{display:inline-flex;align-items:center;justify-content:space-between;width:54.6px;height:23px;padding:0 8px 0 7.5px;
border:1px solid rgba(255,255,255,.15);border-radius:11.5px;background:#151515;color:#9a9a9a;font:inherit;
box-shadow:inset 0 1px 0 rgba(255,255,255,.06)}
.lnp svg{width:8.5px;height:6px}
.bkr2{height:39.7px;font-size:15.4px;font-weight:500}
.bkr2>button{justify-self:start;padding:6px 8px 6px 0;margin:-6px 0;border:0;background:none;color:#fff;font:inherit;font-weight:500;
font-variant-numeric:normal}
.bkr2 .bl{padding-left:4.8px}
.bkr2 .best{color:var(--grn)}
.bkr2.fr{color:#8e8e8e;font-weight:400;font-size:14px}
.bkr2.fr small{font-size:10px;color:#6e6e6e;margin-left:4px}
.bkr2.fr .bl{padding-left:4.8px;color:#8e8e8e}
svg.hc{display:block;margin-top:2px;font-family:system-ui,-apple-system,sans-serif;font-stretch:66%}
svg.hc text{fill:#8e8e8e;font-size:11px}
.ldr{font-family:system-ui,-apple-system,sans-serif;font-stretch:66%}
.lh2,.lr{display:grid;grid-template-columns:46px 56px 54px 50px 1fr 1fr;align-items:center;column-gap:5px}
.lr .mo{color:#7c7c7c;font-style:italic}
.lh2{height:30px;font-size:13px;color:#9a9a9a;border-bottom:1px solid #262626}
.lr{width:100%;height:36px;padding:0;border:0;border-bottom:1px solid #1e1e1e;background:none;color:#fff;font:inherit;font-size:15px;
text-align:left;font-variant-numeric:tabular-nums}
.lr.on{background:#1b1b1b;box-shadow:inset 3px 0 0 #fff}
.lr>span:first-child{padding-left:8px}
.lr .fv{color:#8e8e8e}
.lr .best{color:var(--grn)} .lr .na{color:#5f5f5f}
.lr .up{color:var(--grn)} .lr .dn{color:var(--red)} .lr .sm{color:#8e8e8e}
.lk{border:0;background:none;color:#9a9a9a;font:inherit;font-size:11.5px;padding:0}
.ssl{margin:-4px 0 10px;font-size:13px;color:var(--l3)}
.hl span{color:#bdbdbd;margin-left:auto}
.cal{font-size:11.5px;font-weight:500;color:var(--l2)}
.scr{display:grid;grid-template-columns:1fr 44px 64px 56px;align-items:center;column-gap:6px;padding:9px 0;
border-bottom:.5px solid var(--sep);font-size:13px}
.scr b{display:block;font-weight:600;font-size:13.5px}
.scr div>span{display:block;color:var(--l3);font-size:10.5px;line-height:1.3}
.scr.hd{padding:6px 0;font-size:11px;color:var(--l3)}
.scr .num{text-align:right}
.vd{display:block;margin-top:2px;color:var(--l3);font-style:normal;font-size:11px;font-weight:600;white-space:nowrap}
.vd.g{color:var(--grn)} .vd.r{color:var(--red)}
.pj .pjt{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:6px}
.pj .pjt b{font-size:24px;font-weight:700}
.pj .pjt i{font-style:normal;color:#9a9a9a;font-size:12px}
.pj .pjr{font-size:12px;color:#bdbdbd}
svg.pjh{display:block;margin:2px 0 4px}
svg.pjh text{fill:#8e8e8e;font-size:10px}
.pj .kv small{color:#8e8e8e;font-weight:400}
.pj .kv.mo1 span,.pj .kv.mo1 b{color:#8e8e8e;font-weight:400}
.pji summary{margin-top:8px;font-size:12px;color:#9a9a9a;list-style:none}
.pji summary::-webkit-details-marker{display:none}
.pjm{color:#9a9a9a;font-size:11px;margin-left:6px}
.hl{display:flex;align-items:center;gap:6px;margin-top:8px;font-size:12.5px;color:#bdbdbd;line-height:1.35}
.hl i{flex:none;width:8px;height:8px;border-radius:50%}
.hl b{color:#fff;font-weight:600}
.cells b.sm{color:#9a9a9a}
.wc b.sm{color:#9a9a9a;font-weight:600}
.bkr2.alt .bl,.bkr2 .na{color:#5f5f5f}
/* capsule pills that slide to the pressed button */
.pill2{position:absolute;left:0;top:0;z-index:0;border-radius:999px;background:#313131;pointer-events:none;opacity:0;
transition:transform .36s cubic-bezier(.32,.72,0,1),width .36s cubic-bezier(.32,.72,0,1),opacity .2s;will-change:transform}
.tbc{position:relative}
.tbc .pill2{background:rgba(255,255,255,.13)}
/* each label keeps its own layer: iOS dropped the pressed one's while the pill slid under it and the rail scrolled. The
pill is a tint that comes out as the same #313131 on the rails' #161616, so it can't hide a word either */
.pill2~button{will-change:transform} .mt .pill2,.wcap .pill2{background:rgba(255,255,255,.1159)}
.tbc button{z-index:1}
/* motion: an iOS push for the player page, springy sheets, press feedback, bars that grow in */
.shade{position:fixed;inset:0;z-index:29;background:#000;opacity:0;pointer-events:none;transition:opacity .44s cubic-bezier(.32,.72,0,1)}
.shade.on{opacity:.5}
.snap{transition:none!important}
/* a press goes down at once and comes back softly */
.cb,.fc,.wc,.gc,.gc0,.mt button,.tbc button,.tbf,.muc,.lnp,.chip,.seg button,.btn,.opt,.cells button,.lstp,.lnr #lnb,.lus,.rcp,.rc,.vsm,.ca,.lk,.usr,.cbp,.cbl .x,.sx .clr,.bkr2 button,.lr,.ijb,.ijt{transition:transform .32s cubic-bezier(.32,.72,0,1),background-color .22s,color .22s,border-color .22s,opacity .22s}
:is(.cb,.fc,.wc,.gc,.gc0,.mt button,.tbc button,.tbf,.muc,.lnp,.chip,.seg button,.btn,.cells button,.lstp,.lnr #lnb,.lus,.rcp,.rc,.vsm,.ca,.lk,.cbp,.cbl .x,.bkr2 button,.ijb):active{transition-duration:.09s}
.lus:active,.rcp:active,.rc:active,.vsm:active,.ca:active,.cbp:active,.cbl .x:active,.bkr2 button:active,button.ijb:active{transform:scale(.95)}
.lnr #lnb:active,.lk:active,.usr:active{opacity:.6} .lr:active{background:#1c1c1c}
/* the chart and the wheel move from what they showed to what they show */
svg.c2 .bv{transition:y .36s cubic-bezier(.32,.72,0,1),height .36s cubic-bezier(.32,.72,0,1),fill .24s} svg.c2 .ln{transition:transform .36s cubic-bezier(.32,.72,0,1)}
svg.c2 .bm{animation:fade .3s ease} .muc circle{transition:stroke-dasharray .5s cubic-bezier(.32,.72,0,1)}
.cb:active,.fc:active,.gc:active,.gc0:active,.tbf:active,.muc:active,.lnp:active,.chip:active,.btn:active{transform:scale(.94)}
.wc:active,.mt button:active,.tbc button:active,.seg button:active,.cells button:active{transform:scale(.92)}
.opt:active{background:rgba(255,255,255,.06)}
.cb.pop svg{animation:pop .36s cubic-bezier(.3,1.6,.5,1)}
@keyframes pop{45%{transform:scale(1.32)}}
@keyframes lvg{from{transform:scaleX(0)}}
.lvin .lvbar i{transform-origin:left;animation:lvg .7s cubic-bezier(.2,.8,.2,1) both}
@keyframes bsy{from{transform:translateX(-100%)}to{transform:translateX(250%)}}
.bsy{position:fixed;left:0;right:0;top:0;z-index:50;height:2.5px;overflow:hidden;opacity:0;pointer-events:none;transition:opacity .2s}
.bsy.on{opacity:1;transition-delay:.15s}
.bsy::after{content:"";position:absolute;top:0;bottom:0;width:40%;background:linear-gradient(90deg,transparent,#fff,transparent);animation:bsy 1s ease-in-out infinite}
/* toast */
.tst{position:fixed;left:50%;bottom:calc(max(var(--sb),10px) + 128px);z-index:45;max-width:80vw;padding:10px 16px;border-radius:20px;
background:rgba(44,44,46,.94);color:#fff;font-size:14px;font-weight:600;white-space:nowrap;box-shadow:0 6px 20px rgba(0,0,0,.45);
opacity:0;transform:translate(-50%,8px);pointer-events:none;transition:opacity .2s,transform .3s cubic-bezier(.32,.72,0,1)}
.tst.on{opacity:1;transform:translate(-50%,0)}
/* list header: Over / Under */
.lhd{align-items:center} .lhd .lhr{display:inline-flex;align-items:center;gap:10px}
.ou{position:relative;display:inline-flex;padding:2px;border-radius:13px;background:#222}
.ou button:disabled{opacity:.3} .ou button{position:relative;z-index:1;height:22px;padding:0 11px;border:0;border-radius:11px;background:none;color:#8e8e8e;font:inherit;font-size:11.5px;font-weight:600;transition:color .25s}
.ou button[aria-pressed="true"]{color:#fff} .ou .pill2{background:#3a3a3c}
/* recent players */
.rcs{display:flex;gap:6px;overflow-x:auto;padding:10px 15.3px 14px;scrollbar-width:none;border-bottom:1px solid #343434}
.rcs::-webkit-scrollbar{display:none}
.rcp{flex:none;display:flex;flex-direction:column;align-items:center;width:64px;padding:0;border:0;background:none;color:#fff;font:inherit}
.rcp .av{position:relative;left:0;top:0;width:48px;height:48px} .rcp .av .hs{left:-9px;width:66px}
.rcp b{margin-top:5px;max-width:64px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;font-weight:600}
.rcp i{font-style:normal;font-size:10.5px;color:#8e8e8e}
svg.c2.grow .bv,svg.c2.grow .bm{transform-box:fill-box;transform-origin:50% 100%;animation:grow .4s cubic-bezier(.2,.8,.2,1) both;
animation-delay:var(--d)}
svg.c2.grow .vv,svg.c2.grow .vw,svg.c2.grow .mn{animation:fade .3s ease both;animation-delay:calc(var(--d) + .16s)}
@keyframes grow{from{transform:scaleY(0)}}
@keyframes fade{from{opacity:0}}
svg.c2 g.br{transition:opacity .2s}
.rp.in{animation:rpin .3s cubic-bezier(.2,.8,.2,1)}
@keyframes rpin{from{opacity:0;transform:translateY(-8px)}}
.pr{content-visibility:auto;contain-intrinsic-size:auto 113px}
@media (prefers-reduced-motion:reduce){.sheet,.pill2,.shade{transition:none!important}svg.c2 *,.muc circle,.lstp{animation:none!important;transition:none!important}}

"""

JS_CORE = r"""
var MARKET_PARTS = {points:["pts"], rebounds:["reb"], assists:["ast"], threes:["fg3m"], pra:["pts","reb","ast"],
  pts_reb:["pts","reb"], pts_ast:["pts","ast"], reb_ast:["reb","ast"], double_double:["dd"]};
function statValue(log, market) {
  var parts = MARKET_PARTS[market], s = 0;
  for (var i = 0; i < parts.length; i++) {
    var v = log[parts[i]];
    if (v === null || v === undefined) return null;
    s += Number(v);
  }
  return s;
}
function hitSummary(values, line) {
  var vals = values.filter(function (v) { return v !== null && v !== undefined; });
  if (!vals.length) return {n: 0, over: 0, under: 0, push: 0, avg: null, med: null};
  var over = 0, under = 0, sum = 0;
  vals.forEach(function (v) { if (v > line) over++; else if (v < line) under++; sum += v; });
  var s = vals.slice().sort(function (a, b) { return a - b; }), m = s.length >> 1;
  var med = s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  return {n: vals.length, over: over, under: under, push: vals.length - over - under,
          avg: Math.round(sum / vals.length * 100) / 100, med: med};
}
function seasonOf(date) {
  var y = +date.slice(0, 4), mo = +date.slice(5, 7);
  if (mo < 8) y -= 1;
  return y + "-" + String(y + 1).slice(2);
}
function rowsToLogs(cols, rows) {
  return rows.map(function (r) { var o = {}; cols.forEach(function (c, i) { o[c] = r[i]; }); return o; });
}
function windowed(logs, win, season, opp) {
  if (win === "l5" || win === "l10" || win === "l20") {       // games he played: a missed week (dnp) shows between them, uncounted
    for (var k = +win.slice(1), i = logs.length; i > 0 && k > 0;) if (!logs[--i].dnp) k--;
    return logs.slice(i || 0);
  }
  if (win === "h2h") return logs.filter(function (l) { return l.opp === opp; });
  if (win === "season") return logs.filter(function (l) { return seasonOf(l.date) === season; });
  if (win === "last") return logs.filter(function (l) { return seasonOf(l.date) !== season; });
  return logs.slice();
}
// a quarter's view of his game logs (docs/quarters/{pid}.json, nba_quarters; q = 1-4): each game the file has, with its
// minutes and box score swapped for that quarter's; the stats no quarter has (usage, the tracking stats) blank. A game the
// file lacks (its play-by-play off the box score, or not in yet) is left out
function quarterLogs(logs, doc, q) {
  var g = (doc && doc.games) || {}, cols = (doc && doc.cols) || [];
  return logs.filter(function (l) { return !!g[l.gid]; }).map(function (l) {
    var o = {}, r = g[l.gid][q - 1];
    for (var k in l) o[k] = l[k];
    cols.forEach(function (c, i) { o[c] = r[i]; });
    o.usg = null; o.pot_ast = null; o.reb_ch = null; o.q = q;
    return o;
  });
}
// a quarter's starting line: about a quarter of the game's, on the half point (24.5 -> 6.5, 8.5 -> 2.5, 2.5 -> 0.5)
function quarterLine(line) { return Math.max(0.5, Math.floor(line / 4) + 0.5); }
// player-page filters: home / starter = true, false or null (any); result = "W" / "L"; rest = "b2b" / "1" / "2+";
// oppSets = [{season: [teams]}] (the opponent must be in each);
// ranges = {min|fga|fg3a|fta|margin: [lo, hi]} inclusive (a game missing that stat is out); without = [{played, since, team}]
// (his games for that team since the teammate's first there, the teammate out); with = [{played, team}] (both played);
// cup = {gid: label} (NBA Cup games only)
var WINDY = 12;                                  // mph over the game (nfl_weather.WINDY)
function filterLogs(logs, f) {
  f = f || {};
  return logs.filter(function (l) {
    if (f.home === true && l.home !== 1) return false;
    if (f.home === false && l.home !== 0) return false;
    if (f.starter === true && l.starter !== 1) return false;
    if (f.starter === false && l.starter !== 0) return false;
    if (f.blow === "b" && !(Math.abs(l.margin) >= 15)) return false;   // a blowout: a final margin of 15+
    if (f.result === "W" && !(l.margin > 0)) return false;
    if (f.result === "L" && !(l.margin < 0)) return false;
    if (f.fav === "f" && !(l.spr < 0)) return false;     // NFL: the books had his team favored (spr: his team's line)
    if (f.fav === "d" && !(l.spr > 0)) return false;
    if (f.wind) {                                        // NFL: the game's weather (wx: [wind, gust, temp, indoor, forecast])
      var x = (f.wx || {})[l.gid];
      if (!x) return false;
      var windy = !x[3] && x[0] >= WINDY;
      if (f.wind === "w" ? !windy : windy) return false;
    }     //   and the underdog; a pick'em or no line is neither
    if (f.rest === "b2b" && l.rest !== 0) return false;
    if (f.rest === "1" && l.rest !== 1) return false;
    if (f.rest === "2+" && !(l.rest >= 2)) return false;
    if (f.rest === "short" && !(l.rest !== null && l.rest !== undefined && l.rest <= 4)) return false;   // NFL: 4 days or fewer
    if (f.rest === "bye" && !(l.rest >= 10)) return false;                                              // NFL: off a bye
    if (f.cup && !f.cup[l.gid]) return false;
    for (var j = 0; j < (f.oppSets || []).length; j++) {       // {season: [opponents]}: the tier chips
      var ss = f.oppSets[j][seasonOf(l.date)];
      if (!ss || ss.indexOf(l.opp) < 0) return false;
    }
    for (var k in (f.ranges || {})) {
      var v = l[k], r = f.ranges[k];
      if (v === null || v === undefined || v < r[0] || v > r[1]) return false;
    }
    for (var i = 0; i < (f.without || []).length; i++) {
      var w = f.without[i];
      if (l.team !== w.team || l.date < w.since || w.played.indexOf(l.gid) >= 0) return false;
    }
    for (var m = 0; m < (f.with || []).length; m++) {
      var t = f.with[m];
      if (l.team !== t.team || t.played.indexOf(l.gid) < 0) return false;
    }
    return true;
  });
}
function splitRows(logs, market, line, opts) {
  var out = [];
  function add(label, sub) { out.push({label: label, s: hitSummary(sub.map(function (l) { return statValue(l, market); }), line)}); }
  add("Home", logs.filter(function (l) { return l.home === 1; }));
  add("Away", logs.filter(function (l) { return l.home === 0; }));
  if (opts && opts.opp) add("vs " + opts.opp, logs.filter(function (l) { return l.opp === opts.opp; }));
  add("Started", logs.filter(function (l) { return l.starter === 1; }));
  add("Bench", logs.filter(function (l) { return l.starter === 0; }));
  ((opts && opts.without) || []).forEach(function (w) { add("Without " + w.name, filterLogs(logs, {without: [w]})); });
  return out;
}
// the hit rate of a side ("over" / "under") at a line: a fraction, or null with no games
function sideRate(s, side) { return s.n ? (side === "under" ? s.under : s.over) / s.n : null; }
function american(dec) {
  if (!dec || dec <= 1) return "—";
  return dec >= 2 ? "+" + Math.round((dec - 1) * 100) : "-" + Math.round(100 / (dec - 1));
}
function decimalOf(am) {
  am = Number(am);
  if (!am || isNaN(am)) return null;
  return am > 0 ? 1 + am / 100 : 1 + 100 / Math.abs(am);
}
function rungAt(bookq, line) {
  if (!bookq) return null;
  for (var i = 0; i < bookq.rungs.length; i++) if (bookq.rungs[i][0] === line) return bookq.rungs[i];
  return null;
}
function bestPrice(prop, line, book, side) {
  var best = null, k = side === "under" ? 2 : 1;
  ["fd", "dk"].forEach(function (b) {
    if (book && book !== "all" && b !== book) return;
    var r = rungAt(prop.books[b], line);
    if (r && r[k] && (!best || r[k] > best.odds)) best = {book: b, odds: r[k]};
  });
  return best;
}
function bestOver(prop, line, book) { return bestPrice(prop, line, book, "over"); }
// the over's no-vig probability from decimal over / under prices
function noVig(o, u) {
  if (!o || !u || o <= 1 || u <= 1) return null;
  var a = 1 / o, b = 1 / u;
  return a / (a + b);
}
// {p: the over's fair probability at the line (the mean no-vig of every book pricing both sides), n: books}
function fairAt(prop, line) {
  var ps = [];
  ["fd", "dk"].forEach(function (b) { var r = rungAt(prop.books[b], line), p = r ? noVig(r[1], r[2]) : null; if (p !== null) ps.push(p); });
  return ps.length ? {p: ps.reduce(function (a, b) { return a + b; }, 0) / ps.length, n: ps.length} : {p: null, n: 0};
}
// the best price on a side against the fair probability: {ev (per $1), book, price, fair} or null
function valueAt(prop, line, side, book) {
  var f = fairAt(prop, line).p;
  if (f === null) return null;
  var k = side === "under" ? 2 : 1, pr = side === "under" ? 1 - f : f, best = null;
  (book && book !== "all" ? [book] : ["fd", "dk"]).forEach(function (b) { var r = rungAt(prop.books[b], line); if (r && r[k] && (!best || r[k] > best.price)) best = {book: b, price: r[k]}; });
  return best ? {ev: best.price * pr - 1, book: best.book, price: best.price, fair: pr} : null;
}
// a projection's compact pmf [start, [p...]] (nba_project.compact_pmf): P(X >= m)
function pmfGe(pm, m) {
  var s = 0;
  for (var k = 0; k < pm[1].length; k++) if (pm[0] + k >= m) s += pm[1][k];
  return s;
}
// {over, under, push} at a line from the projection's pmf (a half line cannot push) — the same arithmetic as
// nba_project.Dist.probs; the pmf's 4-decimal rounding is renormalized away
function projProbs(pm, line) {
  var tot = pmfGe(pm, -1e9), k = Math.floor(line), half = line - k > 0.25;
  var over = pmfGe(pm, k + 1) / tot, push = half ? 0 : pmfGe(pm, k) / tot - over;
  return {over: over, under: Math.max(0, 1 - over - push), push: push};
}
// the M1+mkt blend (prereg): logit((1-w) logit(p_model) + w logit(p_market))
function blendP(pModel, pMkt, w) {
  var lg = function (p) { p = Math.min(Math.max(p, 1e-6), 1 - 1e-6); return Math.log(p / (1 - p)); };
  return 1 / (1 + Math.exp(-((1 - w) * lg(pModel) + w * lg(pMkt))));
}
// how unusual `hits` in `n` games are if each hits with probability p (the price's); |z| >= 1 is what gets colored
function zscore(hits, n, p) {
  if (!n || p === null || p === undefined || !(p > 0 && p < 1)) return null;
  return (hits - n * p) / Math.sqrt(n * p * (1 - p));
}
function propRates(prop, logs, side, season) {
  var out = {};
  if (prop.main === null || prop.main === undefined) return out;
  ["l5", "l10", "l20", "h2h", "season"].forEach(function (w) {
    var s = hitSummary(windowed(logs, w, season, prop.opp).map(function (l) { return statValue(l, prop.market); }), prop.main);
    out[w] = {n: s.n, rate: sideRate(s, side), avg: s.avg};
  });
  return out;
}
// the side's hit rate in his NBA Cup games (cup = {gid: label}), both seasons in the logs; null with none
function cupRate(prop, logs, side, cup) {
  if (!cup || prop.main === null || prop.main === undefined) return null;
  var s = hitSummary(filterLogs(logs, {cup: cup}).map(function (l) { return statValue(l, prop.market); }), prop.main);
  return s.n ? {n: s.n, rate: sideRate(s, side), avg: s.avg} : null;
}
function l10(prop, logsOf) {
  if (prop.main === null || prop.main === undefined) return null;
  return hitSummary(logsOf(prop).slice(-10).map(function (l) { return statValue(l, prop.market); }), prop.main);
}
function filterProps(props, st, gameOf, logsOf) {
  var q = (st.q || "").trim().toLowerCase();
  return props.filter(function (p) {
    var g = gameOf(p.gid);
    if (!g || g.date !== st.date) return false;
    if (st.gid && st.gid !== "all" && p.gid !== st.gid) return false;
    if (st.team && st.team !== "all" && p.team !== st.team) return false;
    if (st.market && st.market !== "all" && p.market !== st.market) return false;
    if (st.book && st.book !== "all" && !p.books[st.book]) return false;
    if (q && p.player.toLowerCase().indexOf(q) < 0 && (p.team || "").toLowerCase() !== q) return false;
    var line = p.main;
    if (st.lmin !== "" && st.lmin !== undefined && st.lmin !== null && (line === null || line < +st.lmin)) return false;
    if (st.lmax !== "" && st.lmax !== undefined && st.lmax !== null && (line === null || line > +st.lmax)) return false;
    if ((st.omin !== "" && st.omin != null) || (st.omax !== "" && st.omax != null)) {
      var b = line === null ? null : bestPrice(p, line, st.book, st.side);
      if (!b) return false;
      var am = b.odds >= 2 ? (b.odds - 1) * 100 : -100 / (b.odds - 1);
      if (st.omin !== "" && st.omin != null && am < +st.omin) return false;
      if (st.omax !== "" && st.omax != null && am > +st.omax) return false;
    }
    return true;
  });
}
// keys: hit5 / hit10 / hit20 / h2h / szn (the side's hit rate), cup (in his NBA Cup games, cup = {gid: label}; a tie
// goes to more Cup games), avgdiff (L10 average minus the line, signed by side), line, odds (the side's best price),
// value (that price against the books' fair price), player; avg10 kept for old links
function sortProps(list, key, dir, logsOf, side, season, book, cup) {
  var sgn = dir === "asc" ? 1 : -1;
  side = side || "over"; book = book || "all";
  var W = {hit5: "l5", hit10: "l10", hit20: "l20", h2h: "h2h", szn: "season"}, T = 0;
  function val(p) {
    T = 0;
    if (key === "player") return p.player.toLowerCase();
    if (key === "cup") { var c = cupRate(p, logsOf(p), side, cup); T = c ? c.n : 0; return c ? c.rate : null; }
    if (key === "line") return p.main;
    // DvP: the matchup for this side, best first when descending (rank 1 = allows the least, so overs want high ranks)
    if (key === "dvp") { var c = p.ctx || {}; if (!c.dvp_rank || !c.teams) return null;
      return side === "under" ? (c.teams + 1 - c.dvp_rank) / c.teams : c.dvp_rank / c.teams; }
    if (key === "odds") { var b = p.main === null ? null : bestPrice(p, p.main, book, side); return b ? b.odds : null; }
    if (key === "value") { var v = p.main === null ? null : valueAt(p, p.main, side, book); return v ? v.ev : null; }
    if (W[key]) { var r = propRates(p, logsOf(p), side, season)[W[key]]; return r && r.rate !== null ? r.rate : null; }
    var s = l10(p, logsOf);
    if (!s || !s.n) return null;
    if (key === "avg10") return s.avg;
    if (key === "avgdiff") return (side === "under" ? -1 : 1) * (s.avg - p.main);
    return null;
  }
  return list.map(function (p, i) { var v = val(p); return {p: p, v: v, t: T, i: i}; }).sort(function (a, b) {
    if (a.v === null && b.v === null) return a.i - b.i;          // stable; missing values always last
    if (a.v === null) return 1;
    if (b.v === null) return -1;
    if (a.v < b.v) return -sgn;
    if (a.v > b.v) return sgn;
    return (b.t - a.t) || (a.i - b.i);
  }).map(function (x) { return x.p; });
}
// the combo checker: how often every leg hit in the games all the legs' players played. legs [{logs: [{gid, date, v}],
// line, side}]; win "l10" / "l20" (the last shared games), "season" (shared games this season) or "all". each = every
// leg's own rate in those games; indep = their product, the rate if the legs had nothing to do with each other
function comboStats(legs, win, season) {
  const maps = legs.map(function (L) { const m = {}; L.logs.forEach(function (l) { if (l.v !== null && l.v !== undefined) m[l.gid] = l; }); return m; });
  let games = Object.keys(maps[0] || {}).filter(function (g) { return maps.every(function (m) { return m[g]; }); }).map(function (g) {
    const vals = maps.map(function (m) { return m[g].v; });
    const hits = vals.map(function (v, i) { return legs[i].side === "under" ? v < legs[i].line : v > legs[i].line; });
    return {gid: g, date: maps[0][g].date, vals: vals, hits: hits, all: hits.every(Boolean)};
  }).sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
  if (win === "season") games = games.filter(function (x) { return seasonOf(x.date) === season; });
  else if (win === "l10" || win === "l20") games = games.slice(-(win === "l10" ? 10 : 20));
  const n = games.length, k = games.filter(function (x) { return x.all; }).length;
  const each = legs.map(function (L, i) { return n ? games.filter(function (x) { return x.hits[i]; }).length / n : null; });
  return {games: games, n: n, k: k, rate: n ? k / n : null, each: each, indep: n ? each.reduce(function (a, b) { return a * b; }, 1) : null};
}
// the Live tab's word for a prop: an over HIT / NEEDS n / MISS, an under n ROOM / NO ROOM / BUST / HIT, a push at
// the final PUSH. NEEDS counts to the next whole number past the line; ROOM is what can still come and win
// the slate to show: `cur` while it is a listed day with a game still to come or under way, or while no later day has
// lines; else the first day with an unfinished game that has open props or a live game, else the first with props. A
// finished slate gives way to the next one as soon as its lines are up
function slateDay(dates, games, props, cur) {
  var byGid = {};
  games.forEach(function (g) { byGid[g.gid] = g; });
  var done = function (d) { var gs = games.filter(function (g) { return g.date === d; });
    return gs.length > 0 && gs.every(function (g) { return g.state === "final" || g.state === "postponed"; }); };
  var on = function (p, d) { return byGid[p.gid] && byGid[p.gid].date === d; };
  var open = function (d) { return props.some(function (p) { return !p.closed && on(p, d); }); };
  var live = function (d) { return games.some(function (g) { return g.date === d && g.state === "live"; }); };
  if (cur && dates.indexOf(cur) >= 0 && !(done(cur) && dates.some(function (d) { return d > cur && open(d); }))) return cur;
  return dates.find(function (d) { return !done(d) && (open(d) || live(d)); }) ||
    dates.find(function (d) { return props.some(function (p) { return on(p, d); }); }) || dates[0];
}
function liveStatus(v, line, over, live) {
  if (!live && v === line) return ["PUSH", ""];
  if (over) return v > line ? ["HIT", "up"] : live ? ["NEEDS " + (Math.floor(line) + 1 - v), ""] : ["MISS", "dn"];
  if (v > line) return ["BUST", "dn"];
  var room = Math.ceil(line) - 1 - v;
  return live ? [room > 0 ? room + " ROOM" : "NO ROOM", ""] : ["HIT", "up"];
}
function liveStage(state, v, line, over) {
  // the Live tab's order: props still in play, then ones settled in a game still on (an over past its line, an
  // under at it), then finals
  if (state === "final") return 2;
  return v > line ? 1 : 0;                         // an over past its line; an under past it (bust)
}
// WOWY (nba_onoff, docs/onoff/{team}.json): a team's lineups [[five], seconds, team pts, opp pts, [[stat x n] x5]]
// summed for each player with the chosen teammate `y` on the court and off it: players {pid: {on: [seconds, [stat x n]],
// off: [...]}} (y's own time all "on") and the team's {on: [seconds, pts, opp pts], off: [...]}
function wowySplit(lineups, y, n) {
  var zeros = function () { var z = []; for (var k = 0; k < n; k++) z.push(0); return z; };
  var players = {}, team = {on: [0, 0, 0], off: [0, 0, 0]};
  for (var i = 0; i < lineups.length; i++) {
    var L = lineups[i], side = L[0].indexOf(y) >= 0 ? "on" : "off";
    team[side][0] += L[1]; team[side][1] += L[2]; team[side][2] += L[3];
    for (var j = 0; j < L[0].length; j++) {
      var p = L[0][j], o = players[p] || (players[p] = {on: [0, zeros()], off: [0, zeros()]}), s = o[side];
      s[0] += L[1];
      for (var k = 0; k < n; k++) s[1][k] += L[4][j][k] || 0;
    }
  }
  return {players: players, team: team};
}
// the same sums for one to three teammates at once, each wanted on the court or off it: sel [[pid, on], ...]. A lineup is
// "in" when every one of them is where he is wanted, else "out" (the rest of the team's time): {players: {pid: {in:
// [seconds, [stat x n]], out: [...]}}, team: {in: [seconds, pts, opp pts], out: [...]}}. use, [fga, fta, tov] indexes
// (optional): each side also gets a third number, the possessions his five used while he was on (FGA + .44 FTA + TOV,
// all five), so his usage is his own used over that
function wowyCombo(lineups, sel, n, use) {
  var zeros = function () { var z = []; for (var k = 0; k < n; k++) z.push(0); return z; };
  var fresh = function () { return use ? [0, zeros(), 0] : [0, zeros()]; };
  var players = {}, team = {"in": [0, 0, 0], out: [0, 0, 0]};
  for (var i = 0; i < lineups.length; i++) {
    var L = lineups[i], side = "in", tu = 0;
    for (var m = 0; m < sel.length; m++) if ((L[0].indexOf(sel[m][0]) >= 0) !== !!sel[m][1]) { side = "out"; break; }
    team[side][0] += L[1]; team[side][1] += L[2]; team[side][2] += L[3];
    if (use) for (var u = 0; u < L[4].length; u++) tu += usedOf(L[4][u], use);
    for (var j = 0; j < L[0].length; j++) {
      var p = L[0][j], o = players[p] || (players[p] = {"in": fresh(), out: fresh()}), s = o[side];
      s[0] += L[1];
      for (var k = 0; k < n; k++) s[1][k] += L[4][j][k] || 0;
      if (use) s[2] += tu;
    }
  }
  return {players: players, team: team};
}
// possessions a stat line used: FGA + .44 FTA + TOV (use: their indexes)
function usedOf(st, use) { return (st[use[0]] || 0) + .44 * (st[use[1]] || 0) + (st[use[2]] || 0); }
// usage %: his used over his five's, on one side of wowyCombo (null without any)
function usgOf(s, use) { return s[2] ? 100 * usedOf(s[1], use) / s[2] : null; }
// ST.wo, WOWY's choice: "pid" (off the court) or "pid+" (on it), up to three, comma-separated; a pid once, the first kept
function wowySel(s) {
  var out = [], seen = {}, a = String(s || "").split(",");
  for (var i = 0; i < a.length && out.length < 3; i++) {
    var m = /^(\d+)(\+?)$/.exec(a[i].trim());
    if (m && !seen[m[1]]) { seen[m[1]] = 1; out.push([+m[1], m[2] === "+"]); }
  }
  return out;
}
// the NBA Matchup view's read of a court (the shot chart's six zones). zs, a zone each: sh, his share of his shots (or
// assists, rebounds) there; me, how he does there against the league (+ better: FG% over the league's, or his share over
// the league's share; null for too few); d, how far the defense is from the league (+ gives up more); z, that gap over
// its noise. His spot: COURT_HOT of his or more. A star: his spot, he does well there and the defense gives up more by
// min and zmin (the over), or he does worse there and the defense gives up less (the under). The verdict: "main" (his
// busiest zone starred), "one" (another starred), "warn" (his busiest is the other way), "none", "empty" (nothing of his)
var COURT_HOT = .15;
function courtRead(zs, side, min, zmin) {
  var s = side === "under" ? -1 : 1, his = [], star = [], busiest = null, softest = null, any = false;
  for (var k = 0; k < zs.length; k++) {
    var z = zs[k];
    his.push(z.sh >= COURT_HOT);
    star.push(his[k] && z.me !== null && s * z.me >= 0 && z.d !== null && s * z.d >= min && s * z.z >= zmin);
    if (z.sh > 0 && (busiest === null || z.sh > zs[busiest].sh)) busiest = k;
    if (z.d !== null && (softest === null || z.d > zs[softest].d)) softest = k;
    if (star[k]) any = true;
  }
  var b = busiest === null ? null : zs[busiest], verdict = busiest === null ? "empty" : star[busiest] ? "main" : any ? "one"
    : b.d !== null && s * b.d <= -min && s * b.z <= -zmin ? "warn" : "none";
  return {his: his, star: star, busiest: busiest, softest: softest, verdict: verdict};
}
if (typeof module !== "undefined") module.exports = {wowySplit: wowySplit, wowyCombo: wowyCombo, wowySel: wowySel, usgOf: usgOf, usedOf: usedOf, statValue: statValue, hitSummary: hitSummary, seasonOf: seasonOf, courtRead: courtRead,
  rowsToLogs: rowsToLogs, windowed: windowed, filterLogs: filterLogs, quarterLogs: quarterLogs, quarterLine: quarterLine, splitRows: splitRows, sideRate: sideRate,
  american: american, decimalOf: decimalOf, bestOver: bestOver, bestPrice: bestPrice, propRates: propRates, cupRate: cupRate,
  noVig: noVig, fairAt: fairAt, valueAt: valueAt, zscore: zscore, pmfGe: pmfGe, projProbs: projProbs, blendP: blendP,
  filterProps: filterProps, sortProps: sortProps, liveStage: liveStage, liveStatus: liveStatus, slateDay: slateDay, comboStats: comboStats};
"""

JS_APP = r"""
(function () {
const TEAM_ID = __TEAM_ID__;
let ORDER = ["points", "rebounds", "assists", "threes", "pra", "pts_reb", "pts_ast", "reb_ast", "double_double"];
let NAME = {points: "Points", rebounds: "Rebounds", assists: "Assists", threes: "3-Pointers", pra: "Pts+Reb+Ast",
              pts_reb: "Pts+Reb", pts_ast: "Pts+Ast", reb_ast: "Reb+Ast", double_double: "Double-Double"};
const SORTS = [["dvp", "DvP matchup"], ["hit10", "L10 hit rate"], ["hit5", "L5 hit rate"], ["hit20", "L20 hit rate"], ["h2h", "Head-to-head hit rate"],
               ["szn", "Season hit rate"], ["cup", "NBA Cup hit rate"], ["avgdiff", "L10 avg vs line"], ["line", "Line"], ["odds", "Best price"],
               ["player", "Player name"]];
let D = null, ERR = null, LOADING = true, CUR = null;
// the NBA Cup sort, offered while the payload names Cup games (NBA only); a Cup sort carried to a league without
// them sorts by L10
const cupSort = () => !!D && !!D.cup && Object.keys(D.cup).length > 0;
const sortKey = k => k === "value" || (k === "cup" && !cupSort()) ? "hit10" : k;   // "value": a sort the page no longer has
// on a touchscreen, moving focus by script only draws a ring (and focusing a <select> can pop its picker)
const TOUCH = matchMedia("(pointer: coarse)").matches;
const ST = {date: null, gid: "all", market: "points", side: "over", q: "", sort: "hit10", dir: "desc", team: "all",
            book: "all", lmin: "", lmax: "", omin: "", omax: "", watch: "", trend: "", moved: "", view: "props", iv: "", rs: "", sp: "", wt: "", wo: "", ws: "", ip: "", inew: ""};
const DT = {line: null, win: "l10", home: null, starter: null, blow: null, fav: null, wind: null, result: null, rest: null, cup: null, cupWin: null, ranges: {},
            without: {}, with: {}, def: false, open: {}, fresh: null, ovs: [], q: null, qFrom: null};
// the opponent-rank ranges beside the stat ones: his DvP rank at the prop's stat (1 = the toughest) and his pace rank
// (1 = the fastest). In DT.ranges like the rest, but they filter by each game's opponent (rankOf), not by a number in the log
const RK_RANGES = [["pace", "Pace rank", "Pace", "Fastest", "Slowest"], ["dvp", "DvP rank", "DvP", "Toughest", "Softest"]], isRk = k => k === "dvp" || k === "pace";
// the adjustable filters left to right, on the page and in its full sheet (user, 2026-12-26): minutes, FGA, usage, rebound
// chances / potential assists (whichever the prop bears on), 3PTA, pace, DvP, then the rest. NFL: his stats, pace, DvP, the game's
const rangeOrder = () => (SPORT === "nfl" ? NFL_RCHIPS : SPORT === "nhl" ? NHL_RCHIPS : ["min", "fga", "usg", "reb_ch", "pot_ast", "fg3a"])
  .concat(["pace", "dvp"], SPORT === "nba" ? ["fta"] : [], ["margin"], SPORT === "nfl" ? ["spr", "tot"] : []);
const allRanges = () => { const o = rangeOrder(), at = r => (o.indexOf(r[0]) + 1) || 99; return RANGES.concat(RK_RANGES).sort((a, b) => at(a) - at(b)); };
let RANGES = [["min", "Minutes", "Minutes"], ["fga", "Field goal attempts", "FGA"], ["fg3a", "3-point attempts", "3PTA"],
                ["fta", "Free throw attempts", "FTA"], ["usg", "Usage %", "Usage%"], ["pot_ast", "Potential assists", "Potential Assists"],
                ["reb_ch", "Rebound chances", "Rebound Chances"], ["margin", "Team margin", "Margin"]];
// the range chips that also draw their stat on the chart, as white outline boxes (margin can be negative, so it only filters)
let OVL = {min: "min", fga: "FGA", fg3a: "3PTA", fta: "FTA", usg: "usage %", pot_ast: "potential assists", reb_ch: "rebound chances"};
// tracking stats only on the props they bear on
let RANGE_FOR = {pot_ast: ["assists", "pra", "pts_ast", "reb_ast"], reb_ch: ["rebounds", "pra", "pts_reb", "reb_ast"]};
const forMarket = (k, m) => !RANGE_FOR[k] || RANGE_FOR[k].indexOf(m) >= 0;
let SEGS = [["home", "Location", [[null, "Any"], [true, "Home"], [false, "Away"]]],
              ["starter", "Role", [[null, "Any"], [true, "Starter"], [false, "Bench"]]],
              ["result", "Result", [[null, "Any"], ["W", "Win"], ["L", "Loss"]]],
              ["rest", "Rest", [[null, "Any"], ["b2b", "B2B"], ["1", "1 day"], ["2+", "2+ days"]]],
              ["cup", "Games", [[null, "All"], [true, "NBA Cup"]]]];
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const iso = s => new Date(/Z|[+-]\d\d:\d\d$/.test(s) ? s : s + "Z");
// a time on the phone's own clock: Alberta has kept UTC−6 since Nov 1, 2026, where a fixed Mountain zone falls back
const mt = (s, day) => s ? iso(s).toLocaleString("en-US", Object.assign({hour: "numeric", minute: "2-digit"}, day ? {weekday: "short"} : {})) : "—";
const ago = s => { if (!s) return "never"; const m = (Date.now() - iso(s).getTime()) / 60000; return m < 1 ? "just now" : m < 60 ? Math.round(m) + "m ago" : Math.round(m / 60) + "h ago"; };
let logo = (t, c) => TEAM_ID[t] ? `<img class="${c || "lg"}" alt="" decoding="async" src="https://cdn.nba.com/logos/nba/${TEAM_ID[t]}/global/D/logo.svg">` : "";
let heroSrc = pid => `https://cdn.nba.com/headshots/nba/latest/1040x760/${pid}.png`;
let head = pid => `<img class="hs" alt="" loading="lazy" decoding="async" src="https://cdn.nba.com/headshots/nba/latest/260x190/${pid}.png" onerror="this.style.visibility='hidden'">`;
const short = m => (D.markets || {})[m] || m;
const gameOf = gid => D.games.find(g => g.gid === gid) ||
  (String(gid).startsWith("none:") ? {gid: gid, date: D.dates[0], home: gid.slice(5), away: "", state: "none", tip: null} : undefined);
const pct = r => r === null || r === undefined ? "–" : Math.round(r * 100) + "%";
const hcls = (r, n) => r === null || r === undefined || !n ? "h0" : r >= .7 ? "h5" : r >= .6 ? "h4" : r > .4 ? "h3" : r > .3 ? "h2" : "h1";
const ord = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
const CHEV = '<svg viewBox="0 0 12 20" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2 2 10l8 8"/></svg>';
function logsOf(p) {
  const pl = D.players[String(p.pid)] || VPL.get(p.pid);
  if (!pl) return [];
  if (!pl._logs) pl._logs = rowsToLogs(D.log_cols, pl.logs);
  return pl._logs;
}
function hashState() {
  const h = new URLSearchParams();
  Object.keys(ST).forEach(k => { if (ST[k] !== "" && ST[k] !== null && ST[k] !== "all") h.set(k, ST[k]); });
  if (CUR) h.set("p", CUR);
  if (MUP) h.set("mu", "1");
  return "#" + h.toString();
}
// how the list was last set up (tab, view, side, sort, book), for a launch from the home screen with no hash: not the
// day, game, team, search or line filters, which would hide the next slate
const PREF = ["view", "market", "side", "sort", "dir", "book", "iv", "rs", "sp", "ws"];
function readHash() {
  const h = new URLSearchParams(location.hash.slice(1));
  if (![...h.keys()].length) { try { const pf = JSON.parse(localStorage.getItem("pickz_pref") || "{}") || {}; PREF.forEach(k => { if (typeof pf[k] === "string") ST[k] = pf[k]; }); } catch (e) {} }
  Object.keys(ST).forEach(k => { if (h.has(k)) ST[k] = h.get(k); });
  if (ST.view === "watch") Object.assign(ST, {view: "props", watch: "1"});    // the old Watchlist tab, now a filter
  if (["props", "wowy", "injuries"].indexOf(ST.view) < 0) ST.view = "props";      // (also a saved Flags or Big Games view: archive/big_games)
  if (ST.sp !== "nfl" && ST.sp !== "nhl") ST.sp = "";
  useSport(ST.sp || "nba");
  if (!VIEWS.some(v => v[0] === ST.view)) ST.view = "props";
  if (ST.market === "trends") Object.assign(ST, {market: ORDER[0], trend: "1"});   // the old Trends and Movers tabs, now filters
  if (ST.market === "movers") Object.assign(ST, {market: ORDER[0], moved: "1"});
  if (MKT_TABS.indexOf(ST.market) < 0) ST.market = ORDER[0];
  return h.get("p");
}
// entries the app pushed above the list (pages, the Matchup page), kept in each entry's state
const navDepth = () => (history.state && history.state.d) || 0;
const save = () => {
  history.replaceState(history.state, "", hashState());
  try { const pf = {}; PREF.forEach(k => { pf[k] = ST[k]; }); localStorage.setItem("pickz_pref", JSON.stringify(pf)); } catch (e) {}
};
function injTag(p) {
  const g = gameOf(p.gid), inj = D.injuries[g.date + "|" + p.pid];
  return inj && inj.official ? stTag(inj.official.status) : "";
}
function stTag(s) {
  if (!s || s === "Available") return "";
  const c = s === "Out" || s === "Doubtful" ? "to" : s === "Questionable" || s === "Day-To-Day" ? "tq" : "tp";
  return `<span class="tg ${c}">${esc(s === "Questionable" ? "Q" : s === "Doubtful" ? "DOUBT" : s === "Day-To-Day" ? "DTD" : s.toUpperCase())}</span>`;
}
function when(g) {
  if (g.state === "live") return '<span class="tg tl">LIVE</span> ' + esc(g.label || "");
  if (g.state === "final") return "Final";
  if (g.state === "postponed") return '<span class="tg to">PPD</span>';
  return mt(g.tip);
}
const vs = p => p.team ? (p.home ? "vs " : "@ ") + p.opp : "";
// ── list ──
let MKT_TABS = ["live", "points", "assists", "rebounds", "threes", "pra", "pts_reb", "pts_ast", "reb_ast", "double_double", "stale"];
const ALL_TABS = ["live", "stale"];  // tabs that span every market
// Trends (nba_research_score.trend_side): the L10 and L20 hit rates both 1+ SD from what the price implies, the same
// way, 8+ games each. A plain 70% L10 put a third of the slate in Trends and ignored the price.
let VIEWS = [["props", "Props"], ["wowy", "WOWY"], ["injuries", "Injuries"]];
const unit = m => (D.markets || {})[m] || m;
// markets the books price Yes only (stored as over 0.5): the line reads as the bet's name
const YES_ONLY = new Set(["double_double"]);
const lineTxt = (m, ln) => YES_ONLY.has(m) ? "Double-double" : ln + " " + esc(unit(m));
// long names shorten to an initial, as on the reference ("M. Diabaté")
// fetch, asking again when the server drops a request (a 5xx or a broken connection): twice more at most
const getf = (u, o, n) => fetch(u, o).then(r => { if (r.status < 500 || n === 0) return r; throw r; })
  .catch(e => n === 0 ? Promise.reject(e) : new Promise(ok => setTimeout(ok, n === 1 ? 1200 : 400)).then(() => getf(u, o, n === 1 ? 0 : 1)));
const nameOf = n => n.length > 13 && n.indexOf(" ") > 0 ? n[0] + ". " + n.slice(n.indexOf(" ") + 1) : n;
const r1 = v => Math.round(v * 10) / 10;
let RATES = new Map(), ROWS = new Map(), OU_FROM = null, LIVE_IN = true;
// every prop's hit rates (and its logs) worked out in small idle slices after a payload lands, overs then unders, so a
// tab, a sort or a side tapped later finds them cached instead of computing the whole slate in the tap's frame
let WARM_N = 0;
function warmRates() {
  const n = ++WARM_N, ps = D.props.filter(p => p.main !== null && p.main !== undefined);
  let i = 0;
  const step = () => {
    if (n !== WARM_N) return;
    const end = performance.now() + 6;
    while (i < 2 * ps.length && performance.now() < end) { const k = i++; rates(ps[k % ps.length], k < ps.length ? "over" : "under"); }
    if (i < 2 * ps.length) idle(step);
  };
  idle(step);
}
function rates(p, side) {
  side = side || ST.side;
  const k = p.id + "|" + side;
  if (!RATES.has(k)) RATES.set(k, propRates(p, logsOf(p), side, D.season));
  return RATES.get(k);
}
// the probability the price gives `side` at `line` (the books' no-vig), or null when no book prices both sides
function fairSide(p, line, side) { const f = line === null ? null : fairAt(p, line).p; return f === null ? null : side === "under" ? 1 - f : f; }
// what hit rates are colored against: the fair probability, or on a one-sided rung (an alt ladder) the best price's
// own implied chance, margin included — so 8-for-10 at -2500 (96%) reads as a miss, not a green 80%
function chanceSide(p, line, side) {
  const f = fairSide(p, line, side);
  if (f !== null || line === null) return f;
  const b = bestPrice(p, line, "all", side);
  return b ? 1 / b.odds : null;
}
const hitsOf = x => x && x.n ? Math.round(x.rate * x.n) : 0;
function mktOver(p, line) {
  for (const b of ["fd", "dk"]) { const r = rungAt(p.books[b], line); const nv = r ? noVig(r[1], r[2]) : null; if (nv !== null) return nv; }
  return null;
}
// the projection at a line for a side: {model, blend (null without a two-sided price), push}
function projAt(p, line, side) {
  const pr = p.proj, M = D.proj_meta || {};
  if (!pr || line === null) return null;
  const q = projProbs(pr.pmf, line), cond = q.over / Math.max(q.over + q.under, 1e-9);
  const mk = mktOver(p, line), bo = mk === null || M.blend_w == null ? null : blendP(cond, mk, M.blend_w);
  const pick = x => x === null ? null : side === "under" ? 1 - x : x;
  return {model: pick(cond), blend: pick(bo), push: q.push, raw: q};
}
// every hit-rate box: the rate; under 5 games grey (too few to color), otherwise colored only when it sits 1+ SD
// from what the price implies (fs; a coin flip without a price) — a -300 favorite going 7-for-10 stays white
function hbox(x, fs) {
  if (!x || !x.n) return {t: "–", c: ""};
  const h = hitsOf(x);
  if (x.n < 5) return {t: pct(x.rate), c: "sm"};
  const z = zscore(h, x.n, fs === null || fs === undefined ? .5 : fs);
  return {t: pct(x.rate), c: z >= 1 ? "up" : z <= -1 ? "dn" : ""};
}
function trend(p) {                              // {side, z} or null — mirrors nba_research_score.trend_side
  if (p.main === null) return null;
  const f = fairAt(p, p.main).p, r = rates(p, "over");
  const z = k => r[k] && r[k].n >= 8 ? zscore(hitsOf(r[k]), r[k].n, f === null ? .5 : f) : null;
  const a = z("l10"), b = z("l20");
  if (a === null || b === null) return null;
  return a >= 1 && b >= 1 ? {side: "over", z: a + b} : a <= -1 && b <= -1 ? {side: "under", z: -a - b} : null;
}
// text wider than its box (w px at size px / weight) is set in narrower letters so it fits instead of being cut; only a
// name too long even for the narrowest gets smaller too (lo: the narrowest allowed)
const FITX = document.createElement("canvas").getContext("2d");
function fitw(s, w, size, weight, lo) {
  FITX.font = `${weight} ${size}px -apple-system, "SF Pro Text", system-ui, sans-serif`;
  const q = (w - 1.5) / FITX.measureText(String(s)).width, min = lo || 34;
  if (!(q < 1)) return "";
  const st = Math.max(min, Math.floor(q >= .82 ? 100 - (1 - q) * 222 : 60 - (.82 - q) * 136)), got = st >= 60 ? 1 - (100 - st) / 222 : .82 - (60 - st) / 136;
  return ` style="font-stretch:${st}%${q < got - .02 && !lo ? `;font-size:${(size * q / got).toFixed(1)}px` : ""}"`;
}
const lastName = n => { const w = String(n || "").split(" ").filter(x => !/^(jr\.?|sr\.?|ii|iii|iv)$/i.test(x)); return w[w.length - 1] || ""; };
function moveOf(p) {                              // the main line's move since the book opened it (FanDuel, else DK)
  const bk = p.books.fd && p.books.fd.main !== null ? "fd" : "dk", h = (p.hist || {})[bk];
  if (!h || !h.length || !p.books[bk] || p.books[bk].main === null) return 0;
  return Math.round((p.books[bk].main - h[0][1]) * 2) / 2;
}
// the Trending and Line moved filters (o: ST or the sheet's draft): his L10 and L20 both trend to the side shown; his main
// line is off its open
const onlyShow = (list, o) => list.filter(p => { const t = o.trend ? trend(p) : null; return (!o.trend || (t && t.side === o.side)) && (!o.moved || (p.main !== null && moveOf(p))); });
// the player page's Trend card: the side his L10 and L20 both lean to (trend) with its hits, and the main line from its open
function trendCard(p) {
  if (p.v || p.main === null) return "";
  const t = trend(p), mv = moveOf(p), r = t ? rates(p, t.side) : null, w = k => `${hitsOf(r[k])} of ${r[k].n}`;
  return `<div class="sec2" id="ptr"><h3>Trend</h3><div class="box0">
    <div class="kv"><span>${lineTxt(p.market, p.main)}</span><b>${t ? `${t.side === "under" ? "Under" : "Over"} in ${w("l10")}, ${w("l20")}` : "No trend"}</b></div>
    <div class="kv"><span>Line since open</span><b class="num">${mv ? `${r1(p.main - mv)} → ${p.main} <span class="${mv > 0 ? "up" : "dn"}">${mv > 0 ? "▲" : "▼"}${Math.abs(mv)}</span>` : "No move"}</b></div></div></div>`;
}
// a prop under way: his stat so far against the line, his minutes, and his pace (per minute so far, over his usual
// minutes: the average of his last 10); fin = 1 once the game is final; k ranks the live ones, nearest to cashing first
function liveOf(p) {
  const g = gameOf(p.gid) || {}, lv = p.live || {}, v = lv.value === null || lv.value === undefined ? 0 : lv.value, mn = lv.min || 0;
  const line = p.main !== null ? p.main : allLines(p)[0], last = logsOf(p).slice(-10), exp = last.length ? last.reduce((a, l) => a + (l.min || 0), 0) / last.length : null;
  const fr = lv.frac || 0;
  // NFL: the stat over the share of the game played (a longest play or a TD has no pace)
  const pace = SPORT === "nfl" ? (fr >= .12 && fr < 1 && !/^long_|^anytime_td$|^sacks$/.test(p.market) ? v / fr : null) : mn >= 4 && exp ? v / mn * Math.max(exp, mn) : null, over = ST.side !== "under";
  return {v: v, mn: mn, line: line, pace: pace, fin: liveStage(g.state, v, line, over), hit: over ? v > line : v < line,
          k: over ? (line ? v / line : 0) : (line ? 1 - v / line : 0)};
}
function liveRow(p) {
  const g = gameOf(p.gid) || {}, x = liveOf(p), over = ST.side !== "under", live = g.state === "live";
  const push = !live && x.v === x.line, st = liveStatus(x.v, x.line, over, live);
  const bar = push ? "" : x.hit && over ? "up" : x.v > x.line && !over ? "dn" : !live ? (x.hit ? "up" : "dn") : x.pace !== null && (over ? x.pace > x.line : x.pace < x.line) ? "on" : "";
  return `<button class="pr lvr" data-id="${esc(p.id)}"><span class="av">${head(p.pid)}</span>
    <div class="who"><div class="nm">${esc(nameOf(p.player))}<span class="cd">${esc(p.team || "")}</span></div>
      <div class="lin">${YES_ONLY.has(p.market) ? "Double-double" : `${over ? "Over" : "Under"} ${x.line} ${esc(unit(p.market))}`} · ${live ? esc(g.label || "Live") : "Final"}</div></div>
    <span class="lvs ${st[1]}">${st[0]}</span>
    <div class="lvb"><div class="lvbar"><i class="${bar}" style="width:${x.line ? Math.min(100, x.v / x.line * 100).toFixed(1) : 0}%"></i></div>
      <div class="lvt"><span><b>${x.v}</b> / ${x.line}</span><span>${SPORT === "nfl" ? (live && x.pace !== null ? "pace " + r1(x.pace) : "") : (x.mn ? Math.round(x.mn) + " min" : "not in yet") + (x.pace !== null && live ? " · pace " + r1(x.pace) : "")}</span></div></div></button>`;
}
function availMarkets() {
  const m = {};
  D.props.forEach(p => { const g = gameOf(p.gid); if (g && g.date === ST.date) m[p.market] = 1; });
  return ORDER.filter(k => m[k]);
}
function filtersOn() { return ["team", "book"].filter(k => ST[k] !== "all").length + ["lmin", "lmax", "omin", "omax", "watch", "trend", "moved"].filter(k => ST[k] !== "").length + (ST.side === "under" ? 1 : 0); }
function listProps() {
  const st = Object.assign({}, ST, {market: ALL_TABS.indexOf(ST.market) >= 0 ? "all" : ST.market});
  let list = filterProps(D.props, st, gameOf, logsOf);
  // games under way: only the Live tab (their props stay on from the closing board, nba_research.closing_boards)
  if (ST.market === "live") return list.filter(p => { const g = gameOf(p.gid); return p.main !== null && g && (g.state === "live" || g.state === "final"); })
    .map(p => [p, liveOf(p)]).sort((a, b) => (a[1].fin - b[1].fin) || (b[1].k - a[1].k)).map(x => x[0]);
  list = list.filter(p => !p.closed);
  if (ST.watch) { const f = favs(); list = list.filter(p => f.indexOf(p.pid) >= 0); }
  list = onlyShow(list, ST);
  // Stale: one book moved its line and the other, checked since, still has the old one (stale_lines.py); newest first
  if (ST.market === "stale") { const by = {}; list.forEach(p => by[p.id] = p);
    return (D.stale || []).filter(f => by[f.id]).map(f => (STALE[f.id] = f, by[f.id])); }
  return sortProps(list, sortKey(ST.sort), ST.dir, logsOf, ST.side, D.season, ST.book, D.cup);
}
// ── flags: the under plays that ping (D.flags, nba_research.under_flags from nba_role.sqlite): an under at −150 or
// better, not threes, our projection 30–50% below the line. SHADOW, never a bet. A line on the prop's page ──
let FLAGS_D = null, FLAGS_BY = new Map(), PROP_BY = new Map();
function flagsOf(id) {                                  // a prop's flags (and the props by id), rebuilt with each payload
  if (FLAGS_D !== D) {
    FLAGS_D = D; FLAGS_BY = new Map(); PROP_BY = new Map(D.props.map(p => [p.id, p]));
    (D.flags || []).forEach(f => { const k = f.gid + "|" + f.pid + "|" + f.market; if (!FLAGS_BY.has(k)) FLAGS_BY.set(k, []); FLAGS_BY.get(k).push(f); });
  }
  return FLAGS_BY.get(id) || [];
}
const flagWhen = s => s ? iso(s).toLocaleString([], {weekday: "short", hour: "numeric", minute: "2-digit"}) : "";
const flagInfo = f => [`proj ${(+f.proj).toFixed(1)}`, `${Math.round((1 - f.proj / f.line) * 100)}% below`].concat(f.mins !== null && f.mins !== undefined ? [`min ${(+f.mins).toFixed(1)}`] : []).join(" · ");
// the Stale tab's row: which book moved, from what to what and when; the other book's line and prices now, and how
// fresh its quote is. A description of the boards, not a pick.
let STALE = {};
const BK = {fd: "FD", dk: "DK"};
function staleRow(p) {
  const f = STALE[p.id], side = ST.side, d = f.to[0] - f.from[0], pr = x => x ? american(x) : "–";
  const lagPx = side === "under" ? f.lag_now[2] : f.lag_now[1];
  return `<button class="pr stl" data-id="${esc(p.id)}"><span class="av">${head(p.pid)}</span>
    <div class="who"><div class="nm">${esc(nameOf(p.player))}<span class="cd">${esc(p.team || "")}</span></div>
    <div class="lin num">${BK[f.lead]} <span class="mvo">${f.from[0]} →</span> ${f.to[0]}<span class="mv ${d > 0 ? "up" : "dn"}">${d > 0 ? "▲" : "▼"}${r1(Math.abs(d))}</span> <span class="mvo"> · ${ago(f.t).replace(" ago", "")}</span></div></div>
    <div class="oc o"><i>${BK[f.lag]} ${f.lag_now[0]} ${side === "under" ? "U" : "O"}</i><b class="num">${pr(lagPx)}</b></div>
    <div class="sts">${esc(TAB[p.market] || p.market)} · ${BK[f.lag]} still <b class="num">${f.lag_now[0]}</b> <span class="num">${pr(f.lag_now[1])}/${pr(f.lag_now[2])}</span> · seen ${ago(f.lag_ok).replace(" ago", "")}</div></button>`;
}
function row(p) {
  if (ST.market === "stale" && STALE[p.id]) return staleRow(p);
  const r = rates(p), c = p.ctx || {}, side = ST.side;
  const best = p.main === null ? null : bestPrice(p, p.main, ST.book, side), cs = chanceSide(p, p.main, side);
  const cell = (lab, k) => { const h = hbox(r[k], cs); return `<div><i>${lab}</i><b class="${h.c}">${h.t}</b></div>`; };
  const dv = c.dvp_rank ? `<b class="${{good: "up", bad: "dn", mid: "md"}[rankCls(c.dvp_rank, c.teams, side)]}">${ord(c.dvp_rank)}</b>` : "<b>–</b>";
  // sorted by the NBA Cup: his Cup hit rate where the DvP rank sits
  const cup = sortKey(ST.sort) === "cup" ? hbox(cupRate(p, logsOf(p), side, D.cup), cs) : null;
  const mv = moveOf(p);
  return `<button class="pr pp" data-id="${esc(p.id)}"><span class="av">${head(p.pid)}</span>
    <div class="who"><div class="nm">${esc(nameOf(p.player))}<span class="cd">${esc(p.team || "")}</span></div>
    <div class="lin num">${ST.moved && mv ? `<span class="mvo">${r1(p.main - mv)} →</span> ${p.main} ${esc(unit(p.market))}<span class="mv ${mv > 0 ? "up" : "dn"}">${mv > 0 ? "▲" : "▼"}${Math.abs(mv)}</span>` : (p.main === null ? "alt lines" : lineTxt(p.market, p.main)) + (ST.moved ? "" : `${p.proj ? `<span class="pjm" title="model projection (mean), not a book line">proj ${(+p.proj.mean).toFixed(1)}</span>` : ""}${mv ? `<span class="mv" aria-label="line ${mv > 0 ? "up" : "down"} ${Math.abs(mv)} since open">${mv > 0 ? "▲" : "▼"}${Math.abs(mv)}</span>` : ""}`)}</div></div>
    <div class="oc o"><i>ODDS</i><b class="num">${best ? american(best.odds) : "–"}</b></div>
    <div class="bx6 num" aria-label="Hit rates">${cell(D.season.slice(0, 4), "season")}${cell("H2H", "h2h")}${cup ? `<div><i>CUP</i><b class="${cup.c}">${cup.t}</b></div>` : `<div><i>DvP</i>${dv}</div>`}${cell("L5", "l5")}${cell("L10", "l10")}${cell("L20", "l20")}</div></button>`;
}
function banners() {
  const out = [], b = D.sources.books;
  [["fd", "FanDuel"], ["dk", "DraftKings"]].forEach(([k, n]) => {
    if (b[k] && b[k].stale) out.push(`${n} prices ${Math.round(b[k].age_min)} min old`);
  });
  if (FRESH && (Date.now() - iso(D.generated_at).getTime()) / 60000 > 10) out.push("Feed delayed");
  return out.map(t => `<div class="ban" role="status">${esc(t)}</div>`).join("");
}
function topRow() {
  return `<div class="lh-r">${sportBtn()}
    <label class="sx${ST.q ? " has" : ""}">${ICON.search}<span class="ph3" aria-hidden="true">Search <b>Pickz</b>__PHTAG__</span><input id="q" type="search" enterkeyhint="search" aria-label="Search players or teams" autocomplete="off" autocorrect="off" spellcheck="false" value="${esc(ST.q)}"><button class="clr" id="qx" aria-label="Clear search"${ST.q ? "" : " hidden"}>×</button></label>
    <button class="cb tx" id="dvpb" aria-haspopup="dialog" aria-label="Defense vs position">DvP</button></div>`;
}
function cards() {
  const gs = D.games.filter(g => g.date === ST.date);
  const lab = dayName(ST.date);
  const card = (g, other) => `<button class="gc" data-gid="${g.gid}" data-gd="${g.date}" aria-pressed="${!other && g.gid === ST.gid}" aria-label="${esc(g.away)} at ${esc(g.home)}${other ? ", " + esc(dayName(g.date)) : ""}"><span class="gt">${[g.away, g.home].map(t => `<span${b2(g, t) ? ' class="b2t"' : ""}>${logo(t, "")}${esc(t)}</span>`).join("")}</span><em>${g.state === "live" ? '<span class="lv">LIVE</span>' : g.state === "final" ? "Final" : g.state === "postponed" ? "PPD" : mt(g.tip).replace(" ", "\u200a")}${other ? propsUp(g) : cardNote(g)}</em></button>`;
  // the next day's games ride after tonight's, each with how many of its props the books have up so far (a few go
  // up the day before; most on the day): a tap moves the page to that day and that game
  const later = D.dates.filter(d => /^\d{4}-/.test(d) && d > ST.date && D.games.some(g => g.date === d));
  return `<button class="gc0" id="dayb" aria-haspopup="dialog"><i>${lab}</i><i>${gs.length} GAME${gs.length === 1 ? "" : "S"}</i></button>` +
    gs.map(g => card(g, false)).join("") +
    later.map(d => { const o = D.games.filter(g => g.date === d);
      return `<button class="gc0 gcd" data-date="${d}" aria-label="${esc(dayName(d))}, ${o.length} games"><i>${esc(dayName(d).toUpperCase())}</i><i>${o.length} GAME${o.length === 1 ? "" : "S"}</i></button>` + o.map(g => card(g, true)).join(""); }).join("");
}
// a later day's card: how many props are posted for it yet
function propsUp(g) {
  const n = D.props.filter(p => p.gid === g.gid && !p.closed).length;
  return `<span class="gsp${n ? " gup" : " gno"}">${n ? n + " prop" + (n === 1 ? "" : "s") : "No props yet"}</span>`;
}
// a card's second line under the tip: an NBA Cup game, a spread of 10+ and a team on a back-to-back (its abbreviation in orange)
const b2 = (g, t) => !!((g.spots || {})[t] || {}).b2b;
function cardNote(g) {
  const n = [D.cup && D.cup[g.gid] ? "Cup" : "", g.lines && Math.abs(g.lines.spread_home) >= 10 ? "±" + Math.abs(g.lines.spread_home) : "", b2(g, g.away) || b2(g, g.home) ? "B2B" : ""].filter(Boolean);
  return n.length ? `<span class="gsp">${n.join(" · ")}</span>` : "";
}
// a pill under the pressed button of a capsule, moved with a transform so a tap slides it across. Measured once the
// caller's writes are done (a microtask), every pill of the tap in one pass, all reads then all writes: the page lays
// out once, not once a pill (each read after a write is a full layout of the list)
const SLIDES = [], AFTER = [];
// the window's width, kept on a resize: reading innerWidth after a write lays the page out (the charts read it)
let VW = window.innerWidth;
window.addEventListener("resize", () => { VW = window.innerWidth; });
const flushSoon = () => { if (!SLIDES.length && !AFTER.length) queueMicrotask(slideAll); };
function slide(box, instant) {
  const pill = box && $(".pill2", box), b = box && $('[aria-pressed="true"]', box);
  if (!pill) return;
  if (!b) { pill.style.opacity = 0; return; }
  flushSoon(); SLIDES.push([box, pill, b, instant]);
}
// work that reads the layout (a scroll position kept or set) after the caller's writes, in the pills' pass
function afterWrites(f) { flushSoon(); AFTER.push(f); }
function slideAll() {
  const xs = SLIDES.splice(0).filter(x => x[2].isConnected).map(([box, pill, b, instant]) =>
    [pill, instant, +box.dataset.pw || b.offsetWidth, b.offsetWidth, b.offsetHeight, b.offsetLeft, b.offsetTop]);
  xs.forEach(([pill, instant, w, bw, bh, bl, bt]) => {
    if (instant) pill.style.transition = "none";
    pill.style.width = w + "px"; pill.style.height = bh + "px";
    pill.style.transform = `translate(${bl + (bw - w) / 2}px,${bt}px)`; pill.style.opacity = 1;
  });
  const snap = xs.filter(x => x[1]);
  if (snap.length) { void snap[0][0].offsetWidth; snap.forEach(x => { x[0].style.transition = ""; }); }
  AFTER.splice(0).forEach(f => f());
}
// a rail scrolled so its pressed button sits in the middle
function railTo(rl, smooth) {
  const b = rl && $('[aria-pressed="true"]', rl);
  if (b) rl.scrollTo({left: b.offsetLeft - (rl.clientWidth - b.offsetWidth) / 2, behavior: smooth && !REDUCED ? "smooth" : "auto"});
}
// new markup written over the old in place: what stays keeps its element (its press, its scroll, its picture, and so its
// transitions), only what differs is touched. An empty element with an id is a slot the caller fills: its content stays
const MKEYS = ["wt", "ws", "wp", "wn", "on", "mk", "win", "q", "r", "k", "v", "wo", "mw", "mo", "rk", "ps", "ll", "lst", "dg", "dm", "gid"];
const mkey = n => n.nodeType !== 1 ? "#" + n.nodeType : n.nodeName + "|" + (n.id || MKEYS.map(k => n.dataset[k] || "").join("|"));
function morph(el, html) { const t = document.createElement("template"); t.innerHTML = html; morphKids(el, t.content); }
function morphKids(a, b) {
  let o = a.firstChild;
  Array.from(b.childNodes).forEach(n => {
    const k = mkey(n);
    let m = o;
    if (n.nodeType === 1) while (m && mkey(m) !== k) m = m.nextSibling; else if (m && mkey(m) !== k) m = null;
    if (!m) { a.insertBefore(n, o); return; }
    while (o !== m) { const x = o.nextSibling; o.remove(); o = x; }
    o = m.nextSibling;
    if (n.nodeType !== 1) { if (m.data !== n.data) m.data = n.data; return; }
    Array.from(n.attributes).forEach(x => { if (m.getAttribute(x.name) !== x.value) m.setAttribute(x.name, x.value); });
    Array.from(m.attributes).forEach(x => { if (!n.hasAttribute(x.name) && !(x.name === "style" && (m.nodeName === "IMG" || m.classList.contains("pill2")))) m.removeAttribute(x.name); });
    if (n.firstChild || !(n.id && m.firstChild)) morphKids(m, n);
  });
  while (o) { const x = o.nextSibling; o.remove(); o = x; }
}
// a box whose content changes size: its height glides, so what is under it slides instead of jumping (h0: its height
// now, when the caller has read it already)
function resize(el, f, h0) {
  if (!el || REDUCED || document.hidden || !el.firstChild) { f(); return; }
  const h = h0 === undefined ? el.offsetHeight : h0;
  if (el._g) { el._g.cancel(); el._g = null; }
  f();
  afterWrites(() => {
    const h1 = el.offsetHeight, clip = "inset(0px -30px 0px -30px)";
    if (Math.abs(h1 - h) > 2) el._g = el.animate([{height: h + "px", clipPath: clip}, {height: h1 + "px", clipPath: clip}], {duration: 320, easing: EASE});
  });
}
// a box that has just been put in unfolds; one on its way out folds up, then goes
function fold(el, open) {
  if (REDUCED || document.hidden) { if (!open) el.remove(); return; }
  const c = getComputedStyle(el), full = {height: el.offsetHeight + "px", paddingTop: c.paddingTop, paddingBottom: c.paddingBottom, opacity: 1};
  const none = {height: "0px", paddingTop: "0px", paddingBottom: "0px", opacity: 0};
  el.style.overflow = "hidden";
  const a = el.animate(open ? [none, full] : [full, none], {duration: open ? 320 : 260, easing: EASE, fill: open ? "none" : "forwards"});
  if (open) a.onfinish = () => { el.style.overflow = ""; }; else { a.onfinish = () => el.remove(); setTimeout(() => el.remove(), 400); }
}
// a page or sheet moved from where it is now, also when a tap catches it mid-slide
function glide(el, axis, to, ms) {
  const run = el.getAnimations().filter(a => a.playState === "running"), off = `translate${axis}(100%)`;
  const from = run.length ? getComputedStyle(el).transform : el.style.transform || (to === "none" ? off : "none");
  run.forEach(a => a.cancel());
  return el.animate([{transform: from}, {transform: to === "none" ? "none" : off}], {duration: ms, easing: EASE});
}
// a sheet whose content changes height while it is up: its top edge glides to the new height
function sheetSize(s, f) {
  if (REDUCED || document.hidden || s.hidden || !s.classList.contains("on")) { f(); return; }
  const h = s.offsetHeight, run = s.getAnimations(), y = run.length ? new DOMMatrix(getComputedStyle(s).transform).m42 : 0;
  f();
  const d = s.offsetHeight - h;
  if (Math.abs(d) < 2) return;
  run.forEach(a => a.cancel());
  s.animate([{transform: `translateY(${d + y}px)`}, {transform: "none"}], {duration: 360, easing: EASE});
}
// heavy work that nobody asked for (a refresh in the background) waits until no finger is down, nothing scrolls and
// nothing moves (for still ms), up to max ms, so it does not land in the middle of a slide
let STIR = 0;
const stir = () => { STIR = Date.now(); };
["pointerdown", "touchmove", "scroll", "click"].forEach(k => document.addEventListener(k, stir, {capture: true, passive: true}));
const moving = () => document.getAnimations().some(a => a.playState === "running" && a.effect && isFinite(a.effect.getComputedTiming().endTime));
const calm = (max, still = 600) => new Promise(ok => {
  const t0 = Date.now(), look = () => { if (document.hidden || Date.now() - t0 > max || (Date.now() - STIR > still && !PDOWN && !moving())) ok(); else setTimeout(look, 120); };
  look();
});
// a face fades in the first time it arrives
const FACES = new Set();
document.addEventListener("load", e => {
  const i = e.target;
  if (i.nodeName !== "IMG" || !i.matches(".hs,.hro-i") || FACES.has(i.src)) return;
  FACES.add(i.src);
  if (!REDUCED && !document.hidden) i.animate([{opacity: 0}, {opacity: 1}], {duration: 240, easing: "ease-out"});
}, true);
function press(sel, test, root) { $$(sel, root).forEach(b => b.setAttribute("aria-pressed", test(b))); }
function render() {
  const app = $("#app");
  if (!D) {
    app.innerHTML = '<header class="lh"><div class="lh-r">' + sportBtn() + '<div class="sx"><span class="ph3">Search <b>Pickz</b>__PHTAG__</span></div><button class="cb tx">DvP</button></div></header>' +
      (LOADING ? '<main class="lst" aria-busy="true">' + '<div class="sk"></div>'.repeat(7) + "</main>"
      : '<div class="empty" role="alert"><b>Couldn\'t load props</b>' + esc(ERR) + '<br><button class="btn pri" id="retry">Try again</button></div>');
    const r = $("#retry"); if (r) r.onclick = load;
    return;
  }
  if (AUTO_DAY || !ST.date || D.dates.indexOf(ST.date) < 0) {
    const was = ST.date;
    ST.date = slateDay(D.dates, D.games, D.props, AUTO_DAY ? ST.date : null);
    if (was && ST.date !== was && ST.market === "live" && !D.games.some(g => g.date === ST.date && (g.state === "live" || g.state === "final"))) ST.market = "points";
    if (ST.date !== was) save();                               // the URL follows, so a reload or a shared link lands there too
  }
  if (ST.gid !== "all" && !D.games.some(g => g.gid === ST.gid && g.date === ST.date)) ST.gid = "all";
  const mks = availMarkets();
  if (ALL_TABS.indexOf(ST.market) < 0 && mks.length && mks.indexOf(ST.market) < 0) ST.market = mks[0];
  if (!$("#lt")) {
    app.innerHTML = `<header class="lh"><div id="lt">${topRow()}</div><nav class="gcs" id="gcs" aria-label="Games"></nav><div class="ldv"></div>
      <nav class="mt ml" aria-label="Markets"><div class="mt-in" id="mtl"></div></nav></header><div id="ban"></div><main class="lst" id="lst"></main>`;
    bindTop();
  }
  const liveOn = D.games.some(g => g.date === ST.date && (g.state === "live" || g.state === "final")), liveNow = D.games.some(g => g.date === ST.date && g.state === "live");
  $("#mtl").innerHTML = '<span class="pill2"></span>' + MKT_TABS.filter(m => m === "live" ? liveOn || ST.market === "live" : ALL_TABS.indexOf(m) >= 0 || mks.indexOf(m) >= 0).map(m => `<button data-market="${m}" aria-pressed="${m === ST.market}">${m === "live" && !liveNow ? "Results" : TAB[m]}</button>`).join("");
  $("#gcs").innerHTML = cards();
  $("#ban").innerHTML = banners();
  bindHead();
  slide($("#mtl"), true);
  renderList();
  tabbar();
  comboPill();
}
function renderList(ivFrom) {
  if (YES_ONLY.has(ST.market) && ST.side === "under") ST.side = "over";      // a Yes price only: no under side
  renderRows(ivFrom);
  const q = ST.q.trim();
  if (ST.view === "props" && q.length >= 2) searchPlayers(q);
}
// the players a search finds, prop or not, under the props it finds; a tap opens his prop or his player page
const recents = () => { try { return JSON.parse(localStorage.getItem(LS("pickz_recent")) || "[]") || []; } catch (e) { return []; } };
function recentAdd(p) {
  try { const r = recents().filter(x => x[0] !== p.pid); r.unshift([p.pid, p.player, p.team || ""]); localStorage.setItem(LS("pickz_recent"), JSON.stringify(r.slice(0, 8))); } catch (e) {}
}
function recentShow(on) {
  const old = $("#rcn"); if (old) { old.id = ""; if (on) old.remove(); else fold(old, false); }
  const r = recents(), lst = $("#lst");
  if (!on || !r.length || !lst || ST.view !== "props" || ST.q.trim()) return;
  const box = document.createElement("div");
  box.id = "rcn";
  box.innerHTML = '<div class="lhd"><span>Recent</span></div><div class="rcs">' + r.map(([pid, name, team]) =>
    `<button class="rcp" data-vp="${pid}" aria-label="${esc(name)}"><span class="av">${head(pid)}</span><b${fitw(lastName(name), 58 + (VW - 402) / 5, 12, 600)}>${esc(lastName(name))}</b><i>${esc(team)}</i></button>`).join("") + "</div>";
  lst.prepend(box);
  fold(box, true);
}
function searchPlayers(q) {
  const n = ++SRCH_N;
  playerIndex().then(pl => {
    const lst = $("#lst");
    if (n !== SRCH_N || ST.q.trim() !== q || ST.view !== "props" || !lst) return;
    const k = q.toLowerCase(), hits = pl.filter(r => r[1].toLowerCase().indexOf(k) >= 0 || r[2].toLowerCase() === k).slice(0, 15);
    const old = $("#vpl", lst); if (old) old.remove();
    if (!hits.length) return;
    const box = document.createElement("div");
    box.id = "vpl";
    box.innerHTML = '<div class="lhd"><span>Players</span></div>' + hits.map(([pid, name, team, pos]) =>
      `<button class="pr ir ir0 vpr" data-vp="${pid}"><span class="av">${head(pid)}</span><div class="who"><div class="nm">${esc(nameOf(name))}<span class="cd">${esc(team)}</span></div>
        <div class="lin">${esc(POSN[pos] || pos || "")}</div></div><span class="vgo">›</span></button>`).join("");
    lst.appendChild(box);
  });
}
function renderRows(ivFrom) {
  const lst = $("#lst"), ml = $(".ml");
  if (ml) ml.style.display = ST.view === "props" ? "" : "none";
  if (ST.view === "injuries") {
    lst.innerHTML = `<div class="seg ivs" role="group" aria-label="Show"><span class="pill2"></span><button data-iv="" aria-pressed="${ST.iv !== "lu" && ST.iv !== "ro"}">Injuries</button><button data-iv="lu" aria-pressed="${ST.iv === "lu"}">${SPORT === "nfl" ? "Depth" : SPORT === "nhl" ? "Lines" : "Lineups"}</button><button data-iv="ro" aria-pressed="${ST.iv === "ro"}">Roles</button></div>` +
      (ST.iv === "lu" ? (SPORT === "nfl" ? depthView() : SPORT === "nhl" ? nhlLinesView() : lineupsView()) : ST.iv === "ro" ? '<div id="rov"><div class="vsk"><div class="sk"></div><div class="sk"></div></div></div>' : injView());
    if (ST.iv === "ro") rolesView();
    const ivs = $(".ivs", lst);
    if (ivFrom !== undefined) {                               // the pill slides from the view it left; the body rises in
      press("[data-iv]", x => x.dataset.iv === ivFrom, ivs); slide(ivs, true);
      press("[data-iv]", x => x.dataset.iv === ST.iv, ivs); requestAnimationFrame(() => slide(ivs));
      swapIn(ivs.nextElementSibling);
    } else slide(ivs, true);
    $$("[data-ip]", lst).forEach(b => b.onclick = () => { const all = !b.dataset.ip;              // All: no position, new or not
      if (ST.ip !== b.dataset.ip || (all && ST.inew)) { ST.ip = b.dataset.ip; if (all) ST.inew = ""; save(); renderList(); } });
    $$("[data-inew]", lst).forEach(b => b.onclick = () => { ST.inew = ST.inew ? "" : "1"; save(); renderList(); });
    $$("[data-iv]", lst).forEach(b => b.onclick = () => { if (ST.iv !== b.dataset.iv) { const from = ST.iv; ST.iv = b.dataset.iv; save(); renderList(from); } });
    return;
  }
  if (ST.view === "wowy") { if (!$("#wov", lst)) lst.innerHTML = '<div id="wov"><div class="vsk"><div class="sk"></div><div class="sk"></div></div></div>'; wowyView(); return; }
  const onDate = D.props.filter(p => (gameOf(p.gid) || {}).date === ST.date), list = listProps();
  let body = null;
  if (!D.games.some(g => g.date === ST.date)) body = '<div class="empty"><b>No games</b></div>';
  else if (!onDate.length) body = '<div class="empty"><b>No props yet</b></div>';
  else if (ST.gid !== "all" && !onDate.some(p => p.gid === ST.gid)) body = '<div class="empty"><b>No props for this game yet</b></div>';
  else if (!list.length && ST.q.trim().length >= 2) body = '<div class="lhd"><span>No props</span></div>';
  else if (!list.length && ST.market !== "live" && onDate.every(p => p.closed)) {
    const allDone = D.games.filter(g => g.date === ST.date).every(g => g.state === "final" || g.state === "postponed");
    const next = D.dates.find(d => d > ST.date && D.props.some(p => !p.closed && (gameOf(p.gid) || {}).date === d));
    body = allDone ? `<div class="empty"><b>All games final</b><div class="ebt"><button class="btn" id="golive">Results</button>${next ? `<button class="btn pri" id="gonext" data-d="${next}">${esc(dayName(next))}'s props</button>` : ""}</div></div>`
      : '<div class="empty"><b>Games under way</b><button class="btn" id="golive">Live</button></div>';
  }
  else if (!list.length) body = ST.watch ? '<div class="empty"><b>Watchlist empty</b><button class="btn" id="reset2">Reset filters</button></div>'
    : ST.market === "stale" ? '<div class="empty"><b>No stale lines</b></div>'
    : ST.market === "live" ? '<div class="empty"><b>No games under way</b></div>'
    : '<div class="empty"><b>No matches</b><button class="btn" id="reset2">Reset filters</button></div>';
  if (body) { lst.innerHTML = body; const r2 = $("#reset2"); if (r2) r2.onclick = resetFilters;
    const gl = $("#golive"); if (gl) gl.onclick = () => { ST.market = "live"; save(); render(); swapIn($("#lst")); };
    const gn = $("#gonext"); if (gn) gn.onclick = () => { AUTO_DAY = false; ST.date = gn.dataset.d; ST.gid = "all"; save(); render(); swapIn($("#lst")); };
    return; }
  // rows are built once per prop and side, then reused: re-sorting or switching tabs never re-decodes the headshots
  const frag = document.createDocumentFragment(), h = document.createElement("div");
  h.className = "lhd";
  h.innerHTML = `<span>${list.length} props${ST.market === "live" ? ` · <span id="lupd">${ago(D.generated_at)}</span>` : ""}</span><span class="lhr">${ALL_TABS.indexOf(ST.market) >= 0 && SPORT !== "nhl" ? '<button class="lk" id="scb">Scorecard ›</button>' : ""}<span class="ou" role="group" aria-label="Side"><span class="pill2"></span><button data-side="over" aria-pressed="${ST.side !== "under"}">Over</button><button data-side="under" aria-pressed="${ST.side === "under"}"${YES_ONLY.has(ST.market) ? " disabled" : ""}>Under</button></span></span>`;
  const sc = $("#scb", h); if (sc) sc.onclick = scoreSheet;
  $$("[data-side]", h).forEach(b => b.onclick = () => { if (ST.side !== b.dataset.side) { OU_FROM = ST.side; ST.side = b.dataset.side; save(); renderList(); tabbar(); } });
  frag.appendChild(h);
  list.forEach(p => {
    if (ST.market === "live") { const t = document.createElement("template"); t.innerHTML = liveRow(p).trim(); frag.appendChild(t.content.firstChild); return; }
    const k = p.id + "|" + ST.side + "|" + ST.book + (ST.moved ? "|mv" : "") + (ST.market === "stale" && STALE[p.id] ? "|st" + STALE[p.id].t + STALE[p.id].lag_ok + STALE[p.id].lag_now : "") + (sortKey(ST.sort) === "cup" ? "|cup" : "");
    let e = ROWS.get(k);
    if (!e) { const t = document.createElement("template"); t.innerHTML = row(p).trim(); e = t.content.firstChild; ROWS.set(k, e); }
    frag.appendChild(e);
  });
  lst.replaceChildren(frag);
  const ou = $(".ou", h);
  if (OU_FROM && OU_FROM !== ST.side) {                       // a side switched: the pill slides over, the rows rise in
    press("[data-side]", x => x.dataset.side === OU_FROM, ou); slide(ou, true);
    press("[data-side]", x => x.dataset.side === ST.side, ou); requestAnimationFrame(() => slide(ou));
    swapIn(lst);
  } else slide(ou, true);
  OU_FROM = null;
  if (ST.market === "live" && LIVE_IN) { lst.classList.add("lvin"); setTimeout(() => lst.classList.remove("lvin"), 900); }
  LIVE_IN = ST.market !== "live";
}
// ── injuries: the slate's listed rotation players (10+ minutes a game; Out, Doubtful, Questionable), most relevant
// first. Boxes, from the games he missed for his team (nba_research.injury_report): for a starter, who started in his
// place (or by position, with no such games); then the teammates who gained the most minutes a game without him.
const INJ_C = {Out: "to", Doubtful: "to", Questionable: "tq", "Day-To-Day": "tq"};
const INJ_S = {Out: "OUT", Doubtful: "DOUBT", Questionable: "Q", "Day-To-Day": "DTD"};
const INJ_P = {Out: 1, Doubtful: .9, Questionable: .4, "Day-To-Day": .3};      // the chance he sits, until the report has a record (NHL: ESPN's day-to-day)
const injReason = r => String(r || "").replace(/^Injury\/Illness\s*-\s*/i, "").replace(/^G League\s*-\s*/i, "G League · ").replace(/;\s*/g, " ");
const practice = s => /^did not participate/i.test(s) ? "Did not practice" : String(s || "");
// a Roles / WOWY row's height: 16px a line of reasons, as many lines as they measure
const rosH = s => { FITX.font = '400 12.5px -apple-system, "SF Pro Text", system-ui, sans-serif'; const w = FITX.measureText(String(s).replace(/<[^>]*>/g, "")).width, n = w <= VW - 158 ? 1 : Math.ceil(w / (VW - 185));
  return n > 1 ? ` style="height:${66 + 16 * n}px;contain-intrinsic-size:auto ${66 + 16 * n}px"` : ""; };
const injRot = e => e.mpg !== null && e.mpg >= (SPORT === "nfl" ? 30 : 10);    // NFL: 30% of the snaps
function injSits(status) {                       // how often players listed so have sat since 10/22 (proj_meta.availability)
  const a = ((D.proj_meta || {}).availability || {})[status];
  return status === "Out" ? 1 : a && a[1] >= 10 ? 1 - (a[0] + 1) / (a[1] + 2) : INJ_P[status] || 0;
}
// relevance: minutes a game x the chance he sits, halved when he has no game this season (the team is used to it)
const injImpact = e => (e.mpg || 0) * injSits(e.status) * (e.season === D.season ? 1 : .5) *
  (SPORT === "nfl" && !/^(QB|RB|FB|WR|TE)$/.test(e.pos || "") ? .5 : 1);         // NFL: the ball carriers and catchers first
// the NFL Injuries position chips: offense first, then defense and kickers
const INJ_POS = ["QB", "RB", "WR", "TE", "K", "OL", "DL", "LB", "DB"];
// the NEW tag: on tonight's report, changed since the last one (not a team's carried-over last report)
const injNew = e => !!e.fresh && !e.carried;
function injList(anyPos, anyNew) {
  const q = ST.q.trim().toLowerCase(), out = [], ip = SPORT === "nfl" && !anyPos ? ST.ip : "", nw = !anyNew && !!ST.inew;
  D.games.filter(g => g.date === ST.date && (ST.gid === "all" || g.gid === ST.gid)).forEach(g => [g.away, g.home].forEach(t => {
    if (ST.team !== "all" && t !== ST.team) return;
    (((D.inj_report || {})[g.date + "|" + t] || {}).players || []).forEach(e => {
      if (!injRot(e) || !INJ_P[e.status] || (ip && e.pos !== ip) || (nw && !injNew(e))) return;
      const names = [e.name].concat(e.minutes.map(m => m.name), e.starts ? [e.starts.name] : []);
      if (q && t.toLowerCase() !== q && !names.some(n => n.toLowerCase().indexOf(q) >= 0)) return;
      out.push(Object.assign({team: t}, e));
    });
  }));
  return out.sort((a, b) => injImpact(b) - injImpact(a));
}
function injProp(pid) {                          // tonight's prop for a teammate in a box, points first
  return D.props.filter(p => p.pid === pid && (gameOf(p.gid) || {}).date === ST.date)
    .sort((a, b) => ORDER.indexOf(a.market) - ORDER.indexOf(b.market))[0] || null;
}
// a box: the teammate on top, what he took below (a start, from k of n games or "?" by position; or minutes a game)
// a box's name is already in narrow letters (66%, 10.4px): one too long for the box goes narrower still
const ijbFit = s => { FITX.font = '400 10.4px -apple-system, "SF Pro Text", system-ui, sans-serif'; const q = ((VW - 402) / 4 + 78) / FITX.measureText(s).width;
  return q < .85 ? ` style="font-stretch:${Math.max(30, Math.floor(60 - (.82 - q) * 136))}%"` : ""; };
function injBox(m, val, cls) {                      // a tap opens his prop on this slate, else his player page
  const p = injProp(m.pid);
  return `<button class="ijb"${p ? ` data-id="${esc(p.id)}"` : ` data-vp="${m.pid}"`}><i${ijbFit(m.name)}>${esc(m.name)}</i><b class="${cls}">${val}</b></button>`;
}
function injRow(e) {
  const bx = [], s = e.starts;
  if (s) bx.push(injBox(s, s.how === "games" ? `Starts <small>${s.k}/${s.n}</small>` : s.how === "depth" ? "Next up" : "Starts?", s.how === "games" ? "" : "sm"));
  e.minutes.filter(m => !s || m.pid !== s.pid).forEach(m => bx.push(injBox(m, "+" + m.gain.toFixed(1) + ` <small>${SPORT === "nfl" ? "opp" : "min"}</small>`, "up")));   // one box a player (NFL: targets + carries a game)
  const tags = `<span class="tg ${INJ_C[e.status]}">${INJ_S[e.status]}</span>${e.carried ? `<span class="tg tn" title="His team has not filed tonight's report yet: this is its report for its last game">LAST ${esc(iso(e.carried + "T12:00:00Z").toLocaleDateString("en-US", {weekday: "short", timeZone: "UTC"}).toUpperCase())}</span>` : e.fresh ? '<span class="tg tf">NEW</span>' : ""}`;
  const lin = `${SPORT !== "nba" ? (e.pos || "") + " · " : ""}${e.starter ? (SPORT === "nhl" ? "Regular" : "Starter") : SPORT === "nfl" ? "Reserve" : SPORT === "nhl" ? "Depth" : "Bench"}${e.reason ? " · " + injReason(e.reason) : ""}`;
  return `<div class="pr ir${bx.length ? "" : " ir0"}${e.practice ? " irp" : ""}" data-vp="${e.pid}"><span class="av">${head(e.pid)}</span>
    <div class="who"><div class="nm"><span${fitw(nameOf(e.name), VW - 190 - 30 - (e.fresh ? 78 : e.carried ? 100 : 40), 15.4, 600)}>${esc(nameOf(e.name))}</span><span class="cd">${esc(e.team)}</span>${tags}</div>
    <div class="lin"${fitw(lin, 190, 13.6, 400, 45)}>${esc(lin)}</div>${e.practice ? `<div class="ros">Practice: ${esc(practice(e.practice))}</div>` : ""}</div>
    <div class="oc o ocv"><b class="num">${e.mpg.toFixed(1)}</b>${e.season && e.season !== D.season ? `<i>${esc(e.season.slice(2))}</i>` : ""}</div>
    <div class="oc e ocv"><b class="num">${e.missed}</b></div>
    ${bx.length ? `<div class="bx4">${bx.slice(0, 4).join("")}</div>` : ""}</div>` + injStrip(e);
}
// the drop-down under a listed player (nba_research.injury_news): his official-report statuses through the day, then the
// latest posts about him (Underdog NBA, NBA reporters on Bluesky, RotoWire); open ones stay open across a refresh
const INJ_OPEN = new Set();
function injStrip(e) {
  if (!e.hist && !e.news) return "";
  const n = (e.news || []).length, k = e.team + "|" + e.pid, open = INJ_OPEN.has(k);
  return `<button class="ijt" data-ix="${esc(k)}" aria-expanded="${open}"><span>Report${n ? " &amp; news" : ""}</span>${n ? `<b>${n}</b>` : ""}<i aria-hidden="true">▾</i></button>` +
    (open ? injPanel(e) : "");
}
function injPanel(e) {
  const h = (e.hist || []).map(x => `<div class="ijh"><i>${esc(mt(x[0], true))}</i><b class="tg ${INJ_C[x[1]] || "tn"}">${esc(INJ_S[x[1]] || x[1])}</b><span>${esc(injReason(x[2]) || "—")}</span></div>`).join("");
  const n = (e.news || []).map(x => `<div class="ijw"><div class="ijm">${esc(x[1])} · ${esc(mt(x[0], true))}</div><div>${esc(x[2])}</div></div>`).join("");
  return `<div class="ijp" data-ixp="${esc(e.team + "|" + e.pid)}"><div class="ijs">Official report</div>${h || '<div class="ijz">Not on a report yet</div>'}` +
    `<div class="ijs">News · last 10 days</div>${n || '<div class="ijz">No posts about him</div>'}</div>`;
}
function injToggle(b) {
  const k = b.dataset.ix, open = !INJ_OPEN.has(k);
  if (open) INJ_OPEN.add(k); else INJ_OPEN.delete(k);
  b.setAttribute("aria-expanded", open);
  const nx = b.nextElementSibling;
  if (nx && nx.classList.contains("ijp")) { if (open) nx.remove(); else fold(nx, false); }
  if (!open) return;
  const [team, pid] = k.split("|");
  const e = ((((D.inj_report || {})[ST.date + "|" + team]) || {}).players || []).find(x => String(x.pid) === pid);
  if (e) { b.insertAdjacentHTML("afterend", injPanel(Object.assign({team: team}, e))); fold(b.nextElementSibling, true); }
}
function injView() {
  if (!D.games.some(g => g.date === ST.date)) return '<div class="empty"><b>No games</b></div>';
  const rep = (D.sources.report || {})[ST.date];
  if (!rep) return '<div class="empty"><b>No injury report yet</b></div>';
  const list = injList();
  // All (every position, new or not), New (the NEW tags, a toggle), and the NFL a chip a position, each with its count
  const all = injList(true, true), n = {};
  let pos = "";
  if (SPORT === "nfl") {
    injList(true).forEach(e => { n[e.pos] = (n[e.pos] || 0) + 1; });
    const ps = INJ_POS.filter(x => n[x]).concat(Object.keys(n).filter(x => x && INJ_POS.indexOf(x) < 0).sort());
    pos = ps.map(x => `<button class="chip" data-ip="${esc(x)}" aria-pressed="${ST.ip === x}">${esc(x)} ${n[x]}</button>`).join("");
  }
  const chips = `<div class="chips ipc"><button class="chip" data-ip="" aria-pressed="${!ST.ip && !ST.inew}">All ${all.length}</button><button class="chip chn" data-inew aria-pressed="${!!ST.inew}"><span class="tg tf">NEW</span>${all.filter(injNew).length}</button>${pos}</div>`;
  return chips + `<div class="lhd lcol"><span>${list.length} players · ${esc(mt(rep.published, true))}</span><i class="o">${SPORT === "nfl" ? "SNAP%" : SPORT === "nhl" ? "TOI" : "MPG"}</i><i class="e">MISSED</i></div>` +
    (list.length ? list.map(injRow).join("") : `<div class="empty"><b>${ST.inew ? "No new injuries" : "No injuries"}</b></div>`);
}
// ── role changes (docs/player/roles.json, nba_players.roles; the NFL's in its payload, nfl_research.roles): the slate's
// players whose minutes moved 4+ a game over their last 3 games (the NFL's snaps, targets, carries over the last 2)
// against their season average, biggest first: minutes and usage now against before, starts, and the regulars who sat (the likely why) ──
let ROLES = null;
// the Roles switch: [key, chip, unit after the numbers, label under the move]; ROLE_TH stands in for a file without
// thresholds (nba_players.ROLE_MOVE)
let ROLE_ST = [["min", "Minutes", "min", "MIN"], ["fga", "FGA", "FGA", "FGA"], ["fg3a", "3PTA", "3PA", "3PTA"],
                 ["pot_ast", "Potential Assists", "pot. ast", "POT AST"], ["reb_ch", "Rebound Chances", "reb ch.", "REB CH"], ["usg", "Usage", "% usage", "USG%"]];
let ROLE_TH = {min: 4, fga: 3, fg3a: 2, pot_ast: 2.5, reb_ch: 3, usg: 4};
const rolesLoad = () => SPORT !== "nba" ? Promise.resolve(D.roles || null) : ROLES || (ROLES = getf("player/roles.json").then(r => r.ok ? r.json() : null).catch(() => null));
function rolesView(swap) {
  rolesLoad().then(j => {
    const el = $("#rov");
    if (!el || ST.view !== "injuries" || ST.iv !== "ro") return;
    const teams = new Set(D.games.filter(g => g.date === ST.date && (ST.gid === "all" || g.gid === ST.gid)).flatMap(g => [g.away, g.home]));
    const q = ST.q.trim().toLowerCase();
    // the stat the list is about (the switch): its now and before a game, listed if it moved its threshold, biggest move first
    const k = ROLE_ST.some(x => x[0] === ST.rs) ? ST.rs : ROLE_ST[0][0], sd = ROLE_ST.find(x => x[0] === k), th = (j && j.thresholds) || ROLE_TH;
    // a file from before the switch: minutes only; from before usage was a stat: the row's own usg
    const stat = r => r.st && r.st[k] !== undefined ? r.st[k] : k === "min" ? [r.min[0], r.min[1]]
      : k === "usg" && r.usg && r.usg[0] !== null && r.usg[1] !== null ? r.usg : null;
    const tk = th[k] !== undefined ? th[k] : ROLE_TH[k];
    const rows = ((j && j.rows) || []).filter(r => teams.has(r.team) && (ST.team === "all" || r.team === ST.team) && (!q || r.name.toLowerCase().indexOf(q) >= 0))
      .filter(r => { const v = stat(r); return v && Math.abs(v[0] - v[1]) >= tk; })
      .sort((a, b) => Math.abs(stat(b)[0] - stat(b)[1]) - Math.abs(stat(a)[0] - stat(a)[1]));
    // the stat rail: built once, like the market rail up top (a pill slides to the stat, the rail scrolls it into view)
    if (!$(".rrl", el)) {
      el.innerHTML = `<nav class="mt rrl" aria-label="Stat"><div class="mt-in" id="rsl"><span class="pill2"></span>${ROLE_ST.map(([x, lab]) => `<button data-rs="${x}">${lab}</button>`).join("")}</div></nav><div id="rol"></div>`;
      $$("[data-rs]", el).forEach(b => b.onclick = () => { if (b.dataset.rs !== (ST.rs || ROLE_ST[0][0])) { ST.rs = b.dataset.rs === ROLE_ST[0][0] ? "" : b.dataset.rs; save(); rolesView(true); } });
    }
    const rail = $("#rsl", el);
    press("[data-rs]", x => x.dataset.rs === k, rail); slide(rail, !swap);
    const on = $('[aria-pressed="true"]', rail);
    if (on && (on.offsetLeft < rail.scrollLeft || on.offsetLeft + on.offsetWidth > rail.scrollLeft + rail.clientWidth))
      rail.scrollTo({left: on.offsetLeft - (rail.clientWidth - on.offsetWidth) / 2, behavior: swap && !REDUCED ? "smooth" : "auto"});
    const rl = $("#rol", el);
    if (swap) swapIn(rl);
    if (!rows.length) { rl.innerHTML = `<div class="empty"><b>${k === "reb_ch" ? "None yet this season" : "No role changes"}</b></div>`; return; }
    // the comparison (nba_players.roles_mode, nfl_research.roles_mode): early on, his season so far against last season;
    // later, his last 3 games (the NFL's last 2) against his season average
    const cmp = j && j.mode === "season" ? "This season vs last" : SPORT === "nfl" ? "Last 2 games vs season avg" : "Last 3 games vs season avg";
    rl.innerHTML = `<div class="lhd"><span>${rows.length} players</span><span>${cmp}</span></div>` + rows.map(r => {
      const v = stat(r), dv = v[0] - v[1], up = dv > 0, was = r.starts[2] ? r.starts[1] / r.starts[2] : 0, now = r.starts[0] / (r.starts[3] || 3);
      const why = [r.was_team ? `<span>New team</span> (was ${esc(r.was_team)})` : "",
                   k !== ROLE_ST[0][0] && r.min[0] !== null ? `${r.min[1]} → ${r.min[0]} ${SPORT === "nfl" ? "% snaps" : "min"}` : "",
                   SPORT === "nhl" && r.pos === "G" ? `Started ${r.starts[0]} of the last ${r.starts[3]}, ${r.starts[1]} of ${r.starts[2]} before`     // a goalie: his starts
                   : now >= .8 && was < .5 ? "Now starting" : now <= .2 && was >= .5 ? "Lost his start" : "",
                   r.out.length ? `<span>${r.out.map(n => esc(lastName(n))).join(", ")} out</span>` : "",
                   k !== "usg" && r.usg[0] !== null && r.usg[1] !== null ? `USG ${Math.round(r.usg[1])} → ${Math.round(r.usg[0])}%` : ""].filter(Boolean);
      return `<button class="pr ir ir0 ror" data-vp="${r.pid}"${rosH(why.join(" · "))}><span class="av">${head(r.pid)}</span><div class="who"><div class="nm">${esc(nameOf(r.name))}<span class="cd">${esc(r.team)}</span></div>
        <div class="lin">${v[1]} → <b>${v[0]}</b> ${sd[2]}</div>
        <div class="ros">${why.join(" · ")}</div></div>
        <span class="rod ${up ? "up" : "dn"}">${up ? "▲" : "▼"}${Math.abs(dv).toFixed(1)}<i>${sd[3]}</i></span></button>`; }).join("");
  });
}
// ── lineups (nba_research.lineups, NBA.com's daily lineups): each team's five, Confirmed or Expected; a starter outside its
// usual five (its most frequent over the last 10 games) marked NEW, a usual starter not starting listed with his report
// status, the inactive list; a tap opens the player ──
function lineupsView() {
  const gs = D.games.filter(g => g.date === ST.date && (ST.gid === "all" || g.gid === ST.gid)), L = D.lineups || {};
  if (!gs.length) return '<div class="empty"><b>No games</b></div>';
  if (!gs.some(g => L[g.date + "|" + g.home] || L[g.date + "|" + g.away])) return '<div class="empty"><b>Lineups not posted yet</b></div>';
  return gs.map(g => `<div class="lug"><div class="lugh"><span>${esc(g.away)} @ ${esc(g.home)}</span><span>${when(g)}</span></div>${[g.away, g.home].map(t => luTeam(t, L[g.date + "|" + t], g.date + "|" + t)).join("")}</div>`).join("");
}
// Projected minutes (nba_research.projected_minutes, RM2: minutes by role): a team's list stays open through every refresh
const LMN = new Set();
document.addEventListener("toggle", ev => { const d = ev.target; if (d.classList && d.classList.contains("lmn")) { if (d.open) LMN.add(d.dataset.k); else LMN.delete(d.dataset.k); } }, true);
// the five first, in the tiles' order (PG to C), a line, then the bench, the most minutes first
function luMins(e, key) {
  if (!(e.min || []).length) return "";
  const five = e.starters.map(s => s[0]), top = five.map(p => e.min.find(r => r[0] === p)).filter(Boolean),
    bench = e.min.filter(r => !five.includes(r[0]));
  const row = ([pid, name, m, b, st], sep) => { const dv = m - b;
    return `<tr data-vp="${pid}"${sep ? ' class="lsep"' : ""}><td>${esc(nameOf(name))}${INJ_S[st] ? `<span class="tg ${INJ_C[st]}">${INJ_S[st]}</span>` : ""}</td><td>${m.toFixed(1)}</td><td>${b.toFixed(1)}</td><td class="${dv >= 1 ? "up" : dv <= -1 ? "dn" : ""}">${dv >= .05 ? "+" : dv <= -.05 ? "−" : ""}${Math.abs(dv).toFixed(1)}</td></tr>`; };
  const rows = top.map(r => row(r, false)).join("") + bench.map((r, i) => row(r, i === 0 && top.length > 0)).join("");
  return `<details class="lmn" data-k="${esc(key)}"${LMN.has(key) ? " open" : ""}><summary>Projected minutes</summary><div class="lmw"><table class="lmt"><thead><tr><th></th><th>MIN</th><th>L5</th><th>+/−</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
}
// opening and closing glide: the list's height and the table ease together on the sheets' curve, from wherever a
// second tap catches them; reduced motion: instant
document.addEventListener("click", ev => {
  const s = ev.target.closest(".lmn > summary,.log > summary");
  if (!s) return;
  ev.preventDefault();
  const d = s.parentNode, w = d.querySelector(".lmw"), t = w.firstElementChild, shut = d.open && !d.classList.contains("shut");
  if (REDUCED) { d.open = !d.open; return; }
  const h0 = d.open ? w.getBoundingClientRect().height : 0, o0 = d.open ? +getComputedStyle(t).opacity : 0;
  (d._a || []).forEach(a => a.cancel());
  const fade = o => ({opacity: o, transform: `translateY(${(-8 * (1 - o)).toFixed(2)}px)`});
  if (shut) {
    d.classList.add("shut"); LMN.delete(d.dataset.k);
    d._a = [w.animate([{height: h0 + "px"}, {height: "0px"}], {duration: 300, easing: EASE}),
            t.animate([fade(o0), fade(0)], {duration: 220, easing: "ease-out", fill: "forwards"})];
    d._a[0].onfinish = () => { d.open = false; d.classList.remove("shut"); d._a[1].cancel(); d._a = null; };
  } else {
    d.classList.remove("shut"); d.open = true; LMN.add(d.dataset.k);
    d._a = [w.animate([{height: h0 + "px"}, {height: w.scrollHeight + "px"}], {duration: 380, easing: EASE}),
            t.animate([fade(o0), fade(1)], {duration: 380, easing: EASE})];
    d._a[0].onfinish = () => { d._a = null; };
  }
});
// why a projected starter is in: started only the last n games (under 5), back from a missed game, or in for someone out
function luWhy(w) {
  if (!w) return "";
  if (w[0] === "back") return '<s class="bk">BACK</s>';
  if (w[0] === "in") return '<s class="in">FILL-IN</s>';
  return w[1] >= 5 ? "" : `<s>${w[1] === 1 ? "LAST GAME" : w[1] + " IN A ROW"}</s>`;     // 5+ in a row: a settled starter, no label
}
function luTeam(t, e, key) {
  if (!e) return `<div class="lut"><div class="luth">${logo(t, "")}<b>${esc(t)}</b><span class="tg tn">NOT POSTED</span></div></div>`;
  const usual = new Set(e.usual), isNew = pid => usual.size > 0 && !usual.has(pid), proj = e.status === "Projected";
  const tag = st => st ? `<span class="tg ${INJ_C[st] || "tn"}">${INJ_S[st] || esc(String(st).toUpperCase())}</span>` : "";
  // every five carries each starter's report status (Q, DTD, DOUBT, OUT); a projected five: who comes in for whom below
  const tiles = e.starters.map(([pid, name, pos, st]) => `<button class="lus${isNew(pid) ? " new" : ""}" data-vp="${pid}"><span class="av">${head(pid)}</span><b${fitw(lastName(name), 58 + (VW - 402) / 5, 12, 600)}>${esc(lastName(name))}</b><i>${esc(pos)}${isNew(pid) ? " · NEW" : ""}${INJ_S[st] ? ` <span class="tg ${INJ_C[st]}">${INJ_S[st]}</span>` : ""}</i>${proj ? luWhy((e.why || {})[pid]) : ""}</button>`).join("");
  const nm = pid => (e.starters.find(x => x[0] === pid) || [, ""])[1];
  const subs = e.status !== "Confirmed" && (e.subs || []).length ? `<div class="lum"><b>In for</b>${e.subs.map(([pid, out, outName]) =>
    `${esc(lastName(nm(pid)))} for <button data-vp="${out}">${esc(nameOf(outName))}</button>${tag((e.missing.find(m => m[0] === out) || [])[2])}`).join(", ")}</div>` : "";
  const back = proj && (e.back || []).length ? `<div class="lum"><b>Back</b>${e.back.map(([pid, n]) => `${esc(lastName(nm(pid)))} (missed ${n === 1 ? "last game" : n + " games"})`).join(", ")}</div>` : "";
  const ifo = proj && (e.ifout || []).length ? `<div class="lum"><b>If sits</b>${e.ifout.map(([q, pid, name]) => `${esc(lastName(nm(q)))} → <button data-vp="${pid}">${esc(nameOf(name))}</button> starts`).join(", ")}</div>` : "";
  const miss = !proj && e.missing.length ? `<div class="lum"><b>Not starting</b>${e.missing.map(([pid, name, st]) => `<button data-vp="${pid}">${esc(nameOf(name))}</button>${st ? `<span class="tg ${INJ_C[st] || "tn"}">${INJ_S[st] || esc(String(st).toUpperCase())}</span>` : ""}`).join(", ")}</div>` : "";
  const ina = e.inactive.length ? `<div class="lum"><b>Inactive</b>${e.inactive.map(([, name]) => esc(nameOf(name))).join(", ")}</div>` : "";
  const ok = e.status === "Confirmed";
  return `<div class="lut"><div class="luth">${logo(t, "")}<b>${esc(t)}</b><span class="tg ${ok ? "tp" : proj ? "tn" : "tq"}">${ok ? "CONFIRMED" : proj ? "PROJECTED" : "EXPECTED"}</span>${ok && e.at ? `<em>${esc(mt(e.at))}</em>` : ""}</div>
    ${proj ? '<div class="luh">Last game\'s five · injured out · regulars back</div>' : ""}<div class="lur">${tiles}</div>${subs}${back}${ifo}${miss}${ina}${luMins(e, key)}</div>`;
}
function tabbar() {
  const tb = $("#tb"), fo = filtersOn();
  if (!$(".tbc", tb)) tb.innerHTML = `<div class="tbc glass" role="group" aria-label="Views" data-n="${VIEWS.length}" data-pw="${VIEWS.length > 3 ? 64 : 72}"><span class="pill2"></span>${VIEWS.map(([k, l]) => `<button data-view="${k}" aria-pressed="${ST.view === k}">${ICON[k]}<span>${l}</span></button>`).join("")}</div><button class="tbf glass" id="filtb" aria-haspopup="dialog" aria-label="Sort and filter"></button>`;
  press("[data-view]", b => b.dataset.view === ST.view, tb);
  $("#filtb").innerHTML = ICON.menu + (fo ? `<b>${fo}</b>` : "");
  $$("[data-view]", tb).forEach(b => b.onclick = () => { if (ST.view === b.dataset.view) { window.scrollTo({top: 0, behavior: "smooth"}); return; } ST.view = b.dataset.view; save(); tabbar(); renderList(); window.scrollTo(0, 0); swapIn($("#lst")); });
  $("#filtb").onclick = filterSheet;
  slide($(".tbc", tb), !tb.dataset.on); tb.dataset.on = 1;
}
// ── WOWY (nba_onoff, docs/onoff/{TEAM}.json): with or without you. A teammate's production per 36 minutes with the
// chosen player on the court and off it, this season, from every lineup the team has played: for a player who has not
// missed a game, the only "without" there is. The team (the slate's), the player off (tonight's Out first, else the
// most minutes) and the stat are the view's own (ST.wt, ST.wo, ST.ws); a tap on a teammate opens his page ──
const WOWY = new Map();
const WOWY_MIN = 1200;                    // seconds apart (20 min) before a teammate's split is shown as more than a small sample
const WOWY_STATS = [["points", "Points"], ["usg", "Usage"], ["rebounds", "Rebounds"], ["assists", "Assists"], ["threes", "3PM"], ["pra", "PRA"],
                    ["pts_reb", "P+R"], ["pts_ast", "P+A"], ["reb_ast", "R+A"], ["fga", "FGA"]];
let WOWY_ME = null, WOWY_GO = false;     // the player whose prop page sent us here (toWowy): his row marked, scrolled to once
const NHL_WOWY = [["points", "Points"], ["goals", "Goals"], ["assists", "Assists"], ["shots", "SOG"], ["attempts", "Attempts"],
                  ["blocks", "Blocks"], ["hits", "Hits"], ["ppp", "PPP"], ["saves", "Saves"]];
const wowyStats = () => SPORT === "nhl" ? NHL_WOWY : WOWY_STATS;
// the With / Without sheet's shortcut: WOWY for his team with that teammate off the court, the prop's stat
function toWowy(p, off) {
  const g = gameOf(p.gid);
  closeSheet();
  Object.assign(ST, {wt: p.team, wo: String(off), q: ""}, wowyStats().some(x => x[0] === p.market) ? {ws: p.market} : {});
  if (g && (ST.date !== g.date || (ST.gid !== "all" && ST.gid !== p.gid))) { ST.date = g.date; ST.gid = "all"; AUTO_DAY = false; }
  WOWY_ME = p.pid; WOWY_GO = true;
  // WOWY is drawn under the page first, so the page slides away to it (not to the list, swapped a moment later)
  ST.view = "wowy"; render(); window.scrollTo(0, 0);
  setTimeout(() => history.go(-Math.max(1, navDepth())), 60);
  setTimeout(save, 480);                    // the list's own address, once the page has left
}
function wowyLoad(t) {                    // a team's file, again after 10 minutes (it is rebuilt every 20)
  const k = SPORT + t, c = WOWY.get(k);
  if (c && Date.now() - c.at < 600000) return c.p;
  const p = getf(`${SPORT === "nhl" ? "nhlonoff" : "onoff"}/${t}.json?t=${Date.now()}`, {cache: "no-store"}).then(r => r.ok ? r.json() : null).catch(() => null);
  WOWY.set(k, {at: Date.now(), p: p});
  return p;
}
// the NHL's file (nhl_onoff): each player's time and stats in all and with y on the ice; without him is the rest. The
// same shape as wowySplit's
function wowyPairs(doc, y) {
  const W = doc.with[String(y)] || {}, players = {}, zero = doc.stats.map(() => 0);
  Object.keys(doc.toi).forEach(k => {
    const tot = doc.toi[k], w = +k === y ? tot : W[k] || [0, zero];
    players[+k] = {on: [w[0], w[1].slice()], off: [tot[0] - w[0], tot[1].map((v, i) => v - w[1][i])]};
  });
  const T = doc.total, on = doc.team_on[String(y)] || [0, 0, 0];
  return {players: players, team: {on: on, off: [T[0] - on[0], T[1] - on[1], T[2] - on[2]]}};
}
// el's boxes ([element, key]) as they stand: {key: [left, top, width, height] from box's corner}, mid-move included
function spots(box, els) {
  const o = box.getBoundingClientRect(), at = new Map();
  els.forEach(([e, k]) => { const r = e.getBoundingClientRect(); at.set(k, [r.left - o.left, r.top - o.top, r.width, r.height]); });
  return at;
}
// the list's rows from what they showed to what they show: a teammate still on it keeps his row (his picture too) and
// moves to his new place, his changed numbers fade over; a new one rises in, one who left fades where he was
function wowyRows(wl, html, move) {
  const t = document.createElement("template"); t.innerHTML = html;
  const key = n => n.dataset.vp || n.className, live = Array.from(wl.children).filter(n => !n.classList.contains("gone"));
  const at = move ? spots(wl, live.map(n => [n, key(n)])) : null, was = new Map(live.map(n => [key(n), n])), fresh = [], faded = [];
  let o = wl.firstChild;
  Array.from(t.content.children).forEach(n => {
    const m = was.get(key(n));
    if (!m) { fresh.push(n); wl.insertBefore(n, o); return; }
    was.delete(key(n));
    if (move) $$(".lin,.ros,.rod", n).concat(n.dataset.vp ? [] : [n]).forEach(x => {
      const y = x === n ? m : $("." + x.classList[0], m);
      if (y && y.textContent !== x.textContent) faded.push(y); });
    Array.from(n.attributes).forEach(a => { if (m.getAttribute(a.name) !== a.value) m.setAttribute(a.name, a.value); });
    if (m.hasAttribute("style") && !n.hasAttribute("style")) m.removeAttribute("style");
    morphKids(m, n);
    if (m === o) o = o.nextSibling; else wl.insertBefore(m, o);
  });
  Array.from(wl.children).filter(n => n.classList.contains("gone")).forEach(n => n.remove());
  was.forEach((n, k) => {
    if (!move || !n.dataset.vp) { n.remove(); return; }
    n.classList.add("gone"); n.style.top = at.get(k)[1] + "px"; delete n.dataset.vp; wl.appendChild(n);
    const a = n.animate([{opacity: 1}, {opacity: 0}], {duration: 160, easing: "ease-out", fill: "forwards"}); a.finished.then(() => n.remove(), () => n.remove());
  });
  if (!move) return;
  afterWrites(() => {
    const kids = Array.from(wl.children).filter(n => !n.classList.contains("gone")), vh = window.innerHeight;
    kids.forEach(n => { if (n._mv) { n._mv.cancel(); n._mv = null; } });
    const now = spots(wl, kids.map(n => [n, key(n)])), y0 = wl.getBoundingClientRect().top, seen = y => y0 + y < vh + 80 && y0 + y > -160;
    kids.forEach(n => {
      const a = at.get(key(n)), b = now.get(key(n));
      if (!a) { if (seen(b[1])) n.animate([{opacity: 0, transform: "translateY(8px)"}, {opacity: getComputedStyle(n).opacity, transform: "none"}], {duration: 300, easing: EASE}); return; }
      const dy = a[1] - b[1];
      if (Math.abs(dy) < 1 || (!seen(a[1]) && !seen(b[1]))) return;
      // a place or so away: it glides there, solid; further: it fades in on its way (a whole list crossing over itself is a blur)
      const near = Math.abs(dy) <= 100, o = +getComputedStyle(n).opacity;
      if (near) n.classList.add("gld");
      const mv = n._mv = n.animate(near ? [{transform: `translateY(${dy}px)`}, {transform: "none"}]
        : [{opacity: 0, transform: `translateY(${dy > 0 ? 36 : -36}px)`}, {opacity: o, transform: "none"}], {duration: near ? 380 : 340, easing: EASE});
      mv.finished.then(() => { if (n._mv === mv) { n._mv = null; n.classList.remove("gld"); } }, () => { if (!n._mv) n.classList.remove("gld"); });
    });
    faded.forEach(x => x.animate([{opacity: 0}, {opacity: 1}], {duration: 280, easing: "ease-out"}));
  });
}
let WOWY_N = 0;                           // the latest draw: a slower team's file never lands over a later tap
const WOWY_MODE = new Map();              // each chip's last badge (on the court or off), kept while it fades out
function wowyView(swap) {
  const el = $("#wov");
  if (!el) return;
  const n = ++WOWY_N;
  const teams = D.games.filter(g => g.date === ST.date && (ST.gid === "all" || g.gid === ST.gid)).flatMap(g => [g.away, g.home]);
  if (!teams.length) { el.innerHTML = '<div class="empty"><b>No games</b></div>'; return; }
  const t = teams.indexOf(ST.wt) >= 0 ? ST.wt : teams.indexOf(ST.team) >= 0 ? ST.team : teams[0];
  // the team's pill answers the tap at once, its file in hand or not
  const tl = $("#wtl", el);
  if (tl && el.dataset.t !== t) { press("[data-wt]", b => b.dataset.wt === t, tl); slide(tl); el.classList.add("wait"); }
  Promise.all([wowyLoad(t), playerIndex()]).then(([doc, idx]) => {
    const el = $("#wov");
    if (!el || ST.view !== "wowy" || n !== WOWY_N) return;
    // how it moves: "first" (a skeleton until now) rises in; another team, its chips and list rise in; else (a teammate,
    // on / off, a stat, a refresh) everything goes from where it is
    const first = !$("#wtl", el), other = !first && el.dataset.t !== t, still = REDUCED || document.hidden, move = !first && !other && !still;
    el.dataset.t = t;
    const who = new Map((idx || []).map(r => [r[0], r]));
    const nm = p => (who.get(p) || [, (doc && doc.names && doc.names[p]) || "#" + p])[1];
    if (doc && doc.heads) Object.keys(doc.heads).forEach(k => { if (!D.heads[k]) D.heads[k] = doc.heads[k]; });   // the NHL's faces
    const out = p => { const i = D.injuries[ST.date + "|" + p], s = i && i.official && i.official.status; return s === "Out" || s === "Doubtful"; };
    const mins = new Map();
    if (doc && doc.toi) Object.keys(doc.toi).forEach(p => mins.set(+p, doc.toi[p][0]));
    else ((doc && doc.lineups) || []).forEach(L => L[0].forEach(p => mins.set(p, (mins.get(p) || 0) + L[1])));
    // his team now (a player traded away keeps his lineups, not a place on the list), 30+ minutes, most first
    const roster = [...mins.keys()].filter(p => (!who.get(p) || who.get(p)[2] === t) && mins.get(p) >= 1800).sort((a, b) => mins.get(b) - mins.get(a));
    // who is off (or on) the court: one to three teammates (ST.wo, wowySel), the NHL one; none chosen: tonight's Out first
    const hk = SPORT === "nhl", lim = hk ? 1 : 3;
    let sel = wowySel(ST.wo).filter(s => roster.indexOf(s[0]) >= 0).slice(0, lim);
    if (!sel.length && roster.length) sel = [[roster.find(out) || roster[0], false]];
    const ys = sel.map(s => s[0]), y = ys[0];
    const setSel = s => { ST.wo = s.map(x => x[0] + (x[1] ? "+" : "")).join(","); save(); wowyView(true); };
    const WS = wowyStats();
    const ws = WS.some(x => x[0] === ST.ws) ? ST.ws : WS.some(x => x[0] === ST.market) ? ST.market : "points";
    const lab = WS.find(x => x[0] === ws)[1], parts = ws === "fga" ? ["fga"] : MARKET_PARTS[ws] || [ws];
    const mpg = p => doc.gp && doc.gp[p] ? Math.round(mins.get(p) / 60 / doc.gp[p]) + (hk ? " TOI" : " mpg") : Math.round(mins.get(p) / 60) + " min";
    const ice = hk ? "ice" : "court";
    const chip = p => { const k = ys.indexOf(p), s = k >= 0 ? sel[k] : null;
      if (s) WOWY_MODE.set(p, s[1]);
      const on = !!WOWY_MODE.get(p);
      return `<button class="lus" data-wo="${p}" aria-pressed="${!!s}"><s class="wyb${on ? " on" : ""}${s ? "" : " no"}"${s ? "" : ' aria-hidden="true"'}>${on ? "ON" : "OFF"}</s><span class="av">${head(p)}</span><b${fitw(lastName(nm(p)), 60, 12, 600)}>${esc(lastName(nm(p)))}</b><i>${out(p) ? '<em class="lq">OUT</em>' : mpg(p)}</i></button>`; };
    const wm = $(".wym", el), wmH = wm ? wm.offsetHeight : 0, bits = m => $$(".wyt", m).flatMap(x => [[$("b", x), x.dataset.wp + "b"], [$(".mseg", x), x.dataset.wp + "s"]]);
    const wmAt = wm && move ? spots(wm, bits(wm)) : null;
    const html = `<nav class="mt rrl" aria-label="Team"><div class="mt-in" id="wtl"><span class="pill2"></span>${teams.map(x => `<button data-wt="${x}">${logo(x, "wtg")}${esc(x)}</button>`).join("")}</div></nav>` +
      (roster.length ? `<div class="wyp" role="group" aria-label="${hk ? "On or off the ice" : "On or off the court, up to three"}">${roster.map(chip).join("")}</div>
        <div class="wym${sel.length > 2 ? " w3" : ""}">${sel.map((s, i) => `<div class="wyt" data-wp="${s[0]}"><b>${esc(lastName(nm(s[0])))}</b><div class="seg mseg" role="group" aria-label="${esc(lastName(nm(s[0])))} on the ${ice}"><span class="pill2"></span><button data-wn="${i}" data-on="0" aria-pressed="${!s[1]}">Off</button><button data-wn="${i}" data-on="1" aria-pressed="${s[1]}">On</button></div></div>`).join("")}</div>
        <nav class="mt rrl" aria-label="Stat"><div class="mt-in" id="wsl"><span class="pill2"></span>${WS.map(([k, l]) => `<button data-ws="${k}">${l}</button>`).join("")}</div></nav>` : "") +
      `<div id="wol"></div>`;
    if (first) el.innerHTML = html; else morph(el, html);
    el.classList.remove("wait");
    $$("[data-wt]", el).forEach(b => b.onclick = () => { if (b.getAttribute("aria-pressed") !== "true") { ST.wt = b.dataset.wt; ST.wo = ""; WOWY_ME = null; save(); wowyView(true); } });
    // a chip: tapped in, off the court (a fourth replaces the third; the NHL's one replaces his); tapped again, out (not the last)
    $$("[data-wo]", el).forEach(b => b.onclick = () => {
      const p = +b.dataset.wo, k = ys.indexOf(p);
      if (k >= 0) { if (sel.length > 1) setSel(sel.filter((_, i) => i !== k)); return; }
      setSel(sel.slice(0, lim - 1).concat(sel.length < lim ? sel.slice(lim - 1) : [], [[p, false]]));
    });
    $$("[data-wn]", el).forEach(b => b.onclick = () => { const i = +b.dataset.wn, on = b.dataset.on === "1";
      if (sel[i] && sel[i][1] !== on) setSel(sel.map((s, j) => j === i ? [s[0], on] : s)); });
    $$("[data-ws]", el).forEach(b => b.onclick = () => { if (b.dataset.ws !== ws) { ST.ws = b.dataset.ws; save(); wowyView(true); } });
    // each rail scrolled to its pressed button, once the list below is written too (one layout)
    const centre = rl => { const b = $('[aria-pressed="true"]', rl), x = rl.scrollLeft;
      if (b && (b.offsetLeft < x || b.offsetLeft + b.offsetWidth > x + rl.clientWidth)) railTo(rl, !first); };
    [["#wtl", "[data-wt]", b => b.dataset.wt === t], ["#wsl", "[data-ws]", b => b.dataset.ws === ws]].forEach(([r, sl, on]) => {
      const rl = $(r, el); if (!rl) return;
      press(sl, on, rl); slide(rl, first || !$(".pill2", rl).style.width); afterWrites(() => centre(rl));
    });
    $$(".wym .mseg", el).forEach(m => slide(m, !$(".pill2", m).style.width));
    const wy = $(".wyp", el), wm1 = $(".wym", el), wl = $("#wol", el);
    if (wy) afterWrites(() => { if (other) wy.scrollLeft = 0; centre(wy); });
    if (first) { if (!$("#lst").getAnimations().length) swapIn(el); } else if (other) [wy, wm1, wl].forEach(swapIn);
    else if (wmAt && wm1) {                 // the Off / On switches glide to their new places as a teammate joins or leaves
      afterWrites(() => {
        const now = spots(wm1, bits(wm1));
        bits(wm1).forEach(([e, k]) => {
          const a = wmAt.get(k), b = now.get(k);
          if (e._mv) { e._mv.cancel(); e._mv = null; }
          if (!a) { e.animate([{opacity: 0, transform: "scale(.94)"}, {opacity: 1, transform: "none"}], {duration: 260, delay: 120, easing: EASE, fill: "backwards"}); return; }
          if (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]) < 1) return;
          const w = k.slice(-1) === "s" ? [{width: a[2] + "px"}, {width: b[2] + "px"}] : [{}, {}];
          const dx = a[0] - b[0] + (w[0].width && !wm1.classList.contains("w3") ? a[2] - b[2] : 0);     // beside its name, it grows leftward
          e._mv = e.animate([{transform: `translate(${dx}px,${a[1] - b[1]}px)`, ...w[0]}, {transform: "none", ...w[1]}], {duration: 360, easing: EASE});
        });
      });
      resize(wm1, () => {}, wmH);
    }
    if (!doc || !roster.length) { wl.innerHTML = '<div class="empty"><b>No lineups yet</b></div>'; return; }
    const at = {}; doc.stats.forEach((k, i) => { at[k] = i; });
    // "in": the time they are where they are wanted; "out": the rest of the team's time
    const sp = doc.with ? (() => { const r = wowyPairs(doc, y), a = sel[0][1] ? "on" : "off", z = sel[0][1] ? "off" : "on", P = {};
        Object.keys(r.players).forEach(k => { P[k] = {"in": r.players[k][a], out: r.players[k][z]}; });
        return {players: P, team: {"in": r.team[a], out: r.team[z]}}; })()
      : wowyCombo(doc.lineups, sel, doc.stats.length, ["fga", "fta", "tov"].map(k => at[k]));
    // Usage: his share of the possessions his five used (usgOf), not a per-36 count
    const ug = ws === "usg", use = ["fga", "fta", "tov"].map(k => at[k]);
    const rate = s => ug ? usgOf(s, use) : s[0] ? parts.reduce((a, k) => a + s[1][at[k]], 0) / s[0] * (hk ? 3600 : 2160) : null;      // per 36 (NHL: per 60)
    const net = s => s[0] ? (s[1] - s[2]) / s[0] * (hk ? 3600 : 2880) : null, sgn = v => (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(1);
    const per = ug ? "%" : hk ? "per 60" : "per 36", PER = ug ? "USG%" : hk ? "PER 60" : "PER 36";
    const mm = s => String(Math.round(s / 60)).replace(/\B(?=(\d{3})+$)/g, ",");   // 1,234 (toLocaleString is slow a row)
    const q = ST.q.trim().toLowerCase(), si = doc.stats.indexOf("saves");
    // the NHL: the skaters' stats list the skaters, saves the goalies (a goalie not on the slate: his saves say so)
    const gk = p => (who.get(p) || [])[3] === "G" || (si >= 0 && !!doc.toi && !!doc.toi[p] && doc.toi[p][1][si] > 0);
    const rows = roster.filter(p => ys.indexOf(p) < 0 && sp.players[p] && (!hk || gk(p) === (ws === "saves")) && (!q || nm(p).toLowerCase().indexOf(q) >= 0)).map(p => {
      const o = sp.players[p], a = rate(o.in), b = rate(o.out);
      return {p: p, a: a, b: b, inS: o.in[0], outS: o.out[0], d: a !== null && b !== null ? a - b : null};
    });
    const sure = r => r.d !== null && r.outS >= WOWY_MIN && r.inS >= WOWY_MIN;
    rows.sort((a, b) => (sure(b) - sure(a)) || (sure(a) ? b.d - a.d : b.inS - a.inS));
    // the words: one ("without Brunson", against "With") or more ("without Brunson & Towns", "with Hart, without Towns & Bridges", against "Rest")
    const T = sp.team, L = s => esc(lastName(nm(s[0]))), one = sel.length === 1, s0 = sel[0];
    const ons = sel.filter(s => s[1]), offs = sel.filter(s => !s[1]), and = a => a.length < 2 ? a.map(L).join("") : a.slice(0, -1).map(L).join(", ") + " & " + L(a[a.length - 1]);
    const filt = one ? `${s0[1] ? "with" : "without"} ${L(s0)}`
      : !offs.length ? `with ${and(sel)}` : !ons.length ? `without ${and(sel)}` : `with ${and(ons)}, without ${and(offs)}`;
    const base = one ? (s0[1] ? "Without" : "With") : "Rest";
    const title = one ? `<b>${esc(nameOf(nm(y)))}</b> ${s0[1] ? "on" : "off"} the ${ice} ${mm(T.in[0])} min, ${s0[1] ? "off" : "on"} ${mm(T.out[0])}`
      : `<b>${filt.charAt(0).toUpperCase() + filt.slice(1)}</b> ${mm(T.in[0])} min, the rest ${mm(T.out[0])}`;
    const wyWhy = r => `${r.inS ? `${mm(r.inS)} min ${one ? filt : "then"} · ${mm(r.outS)} ${base.toLowerCase()}` : `Never on the ${ice} ${filt}`}${sure(r) || !r.inS ? "" : " · small sample"}`;
    const nets = net(T.in) !== null && net(T.out) !== null ? ` · ${esc(t)} ${sgn(net(T.in))} ${one ? (s0[1] ? "with him" : "without him") : "then"}, ${sgn(net(T.out))} ${one ? (s0[1] ? "without" : "with") : "the rest"} (net ${hk ? "goals per 60" : "per 48"})` : "";
    wowyRows(wl, `<div class="wyh">${title}${nets}</div>
      <div class="lhd wyl"><span>${rows.length} teammates · ${esc(lab)} ${per}</span><span>${base} → ${filt}</span></div>` +
      (rows.length ? rows.map(r => `<button class="pr ir ir0 ror${sure(r) ? "" : " wys"}${r.p === WOWY_ME ? " wme" : ""}" data-vp="${r.p}"${rosH(wyWhy(r))}><span class="av">${head(r.p)}</span><div class="who"><div class="nm">${esc(nameOf(nm(r.p)))}<span class="cd">${esc(t)}</span></div>
        <div class="lin">${r.b === null ? "—" : r.b.toFixed(1)} → <b>${r.a === null ? "—" : r.a.toFixed(1)}</b> ${ug ? "% usage" : esc(lab.toLowerCase())}</div>
        <div class="ros">${esc(wyWhy(r))}</div></div>
        ${r.d === null ? "" : `<span class="rod ${r.d >= 0 ? "up" : "dn"}">${r.d >= 0 ? "▲" : "▼"}${Math.abs(r.d).toFixed(1)}<i>${PER}</i></span>`}</button>`).join("")
      : '<div class="empty"><b>No teammates</b></div>'), move);
    const me = $(".wme", wl);
    if (me && WOWY_GO) { WOWY_GO = false; requestAnimationFrame(() => me.scrollIntoView({block: "center", behavior: REDUCED || CUR ? "auto" : "smooth"})); }
  });
}
function bindTop() {
  const q = $("#q"), sx = q.closest(".sx"), qx = $("#qx");
  let t = null;
  q.oninput = () => { ST.q = q.value; if (ST.q) recentShow(false); sx.classList.toggle("has", !!ST.q); qx.hidden = !ST.q; clearTimeout(t); t = setTimeout(() => { save(); renderList(); }, 90); };
  q.onkeydown = e => { if (e.key === "Enter") q.blur(); };
  q.onfocus = () => recentShow(true);
  q.onblur = () => setTimeout(() => { if (document.activeElement !== q) recentShow(false); }, 250);
  qx.onclick = e => { e.preventDefault(); q.value = ""; q.oninput(); };
  bindSport($("#lgb"));
  $("#dvpb").onclick = () => dvpSheet();
}
function bindHead() {
  $$("[data-market]").forEach(b => b.onclick = () => { if (ST.market === b.dataset.market) return; ST.market = b.dataset.market; save(); press("[data-market]", x => x === b); slide($("#mtl")); renderList(); swapIn($("#lst")); afterWrites(() => railTo($("#mtl"), true)); });
  const gcs = $("#gcs");
  const toDay = (d, gid) => { AUTO_DAY = false; ST.date = d; ST.gid = gid; save(); render(); swapIn($("#lst"));
    const on = $('.gc[aria-pressed="true"]', gcs); afterWrites(() => { gcs.scrollLeft = on ? on.offsetLeft - 60 : 0; }); };
  $$("[data-gid]", gcs).forEach(b => b.onclick = () => {
    if (b.dataset.gd && b.dataset.gd !== ST.date) return toDay(b.dataset.gd, b.dataset.gid);
    ST.gid = ST.gid === b.dataset.gid ? "all" : b.dataset.gid; save(); press("[data-gid]", x => x.dataset.gid === ST.gid, gcs); renderList(); swapIn($("#lst")); });
  $$("[data-date]", gcs).forEach(b => b.onclick = () => toDay(b.dataset.date, "all"));
  $("#dayb").onclick = daySheet;
}
function resetFilters() { Object.assign(ST, {team: "all", book: "all", lmin: "", lmax: "", omin: "", omax: "", watch: "", trend: "", moved: "", q: "", gid: "all"}); const q = $("#q"); if (q) { q.value = ""; q.closest(".sx").classList.remove("has"); $("#qx").hidden = true; } save(); render(); }
// ── sheets ──
let SHEET_FOCUS = null, SHEET_T = null, SHEET_N = 0;
function openSheet(html, bind) {
  SHEET_FOCUS = document.activeElement;
  const s = $("#sheet"), sc = $("#scrim");
  clearTimeout(SHEET_T);
  SHEET_N++; delete s.dataset.kind; delete s.dataset.closing; s.getAnimations().forEach(a => a.cancel());
  s.innerHTML = '<div class="grab" aria-hidden="true"></div>' + html;
  s.style.transform = "";
  s.classList.remove("on");
  s.hidden = sc.hidden = false;
  s.scrollTop = 0;
  bind(s);
  // as with the player page: lay out first, then rise as a Web Animation (the timer covers a background tab)
  const go = () => {
    if (s.hidden || s.classList.contains("on")) return;
    s.classList.add("on"); sc.classList.add("on");
    if (!REDUCED && !document.hidden) glide(s, "Y", "none", 420);
  };
  requestAnimationFrame(() => requestAnimationFrame(go)); setTimeout(go, 150);
  const f = TOUCH ? s : s.querySelector("button, select, input, [tabindex]"); if (f) f.focus({preventScroll: true});
}
function closeSheet() {
  const s = $("#sheet"), sc = $("#scrim");
  if (s.hidden || s.dataset.closing) return;
  s.dataset.closing = 1;
  const out = REDUCED || document.hidden ? null : glide(s, "Y", "off", 340);      // from where it is: at rest, dragged, or still rising
  s.classList.remove("on"); sc.classList.remove("on"); s.style.transform = "";
  const n = SHEET_N, done = () => { if (n !== SHEET_N || !s.dataset.closing) return; delete s.dataset.closing; s.hidden = sc.hidden = true; s.innerHTML = ""; };
  // the timer also ends it where animations are held (a background tab), so a clear scrim can never be left blocking taps
  if (!out) done();
  else { out.finished.then(done, done); SHEET_T = setTimeout(done, 400); }
  if (!TOUCH && SHEET_FOCUS && document.body.contains(SHEET_FOCUS)) SHEET_FOCUS.focus({preventScroll: true});
}
// drag a sheet down from its top (or anywhere once it is scrolled to the top) to dismiss it
function sheetDrag() {
  const s = $("#sheet");
  let y0 = null, t0 = 0, dy = 0, live = false;
  s.addEventListener("touchstart", e => {
    if (e.touches.length !== 1 || s.scrollTop > 0 || e.target.closest(".dual,.dual2,select,input")) { y0 = null; return; }
    y0 = e.touches[0].clientY; t0 = e.timeStamp; dy = 0; live = false;
  }, {passive: true});
  s.addEventListener("touchmove", e => {
    if (y0 === null) return;
    dy = e.touches[0].clientY - y0;
    if (!live && dy > 6 && s.scrollTop <= 0) { live = true; s.classList.add("drag"); $("#scrim").style.transition = "none"; }
    if (live) { e.preventDefault(); s.style.transform = `translateY(${Math.max(0, dy)}px)`; $("#scrim").style.opacity = Math.max(0, 1 - dy / 400); }
  }, {passive: false});
  const end = e => {
    if (y0 === null) return;
    y0 = null;
    if (!live) return;
    s.classList.remove("drag"); $("#scrim").style.transition = $("#scrim").style.opacity = "";
    const v = dy / Math.max(1, e.timeStamp - t0);
    if (dy > 110 || v > .45) closeSheet();
    else { const from = s.style.transform; s.style.transform = ""; if (!REDUCED) s.animate([{transform: from}, {transform: "none"}], {duration: 300, easing: EASE}); }
  };
  s.addEventListener("touchend", end); s.addEventListener("touchcancel", end);
}
function filterSheet() {
  const dr = Object.assign({}, ST, {sort: sortKey(ST.sort)}), teams = {};
  D.props.forEach(p => { if ((gameOf(p.gid) || {}).date === ST.date && p.team) teams[p.team] = 1; });
  openSheet(`<h2 id="sht">Sort &amp; filter</h2>
    <div class="sg"><span>Side</span><div class="seg" role="group" aria-label="Side"><span class="pill2"></span><button data-sd="over" aria-pressed="${dr.side === "over"}">Over</button><button data-sd="under" aria-pressed="${dr.side === "under"}">Under</button></div></div>
    <div class="sg"><span>Sportsbook</span><div class="seg" role="group" aria-label="Sportsbook"><span class="pill2"></span>${[["all", "Both"], ["fd", "FanDuel"], ["dk", "DraftKings"]].map(([k, lab]) => `<button data-fb="${k}" aria-pressed="${dr.book === k}">${lab}</button>`).join("")}</div></div>
    <div class="sg"><span>Show only</span><div class="chips">${[["watch", ICON.star + "Watchlist"], ["trend", "Trending"], ["moved", "Line moved"]].map(([k, lab]) => `<button class="chip" data-only="${k}" aria-pressed="${!!dr[k]}">${lab}</button>`).join("")}</div></div>
    <div class="sg"><span>Sort by</span><div class="chips">${SORTS.filter(([k]) => k !== "cup" || cupSort()).map(([k, lab]) => `<button class="chip" data-sort="${k}" aria-pressed="${k === dr.sort}">${lab.replace(" hit rate", "").replace("Head-to-head", "H2H")}<span class="ar">${k === dr.sort ? (dr.dir === "desc" ? " ↓" : " ↑") : ""}</span></button>`).join("")}</div></div>
    <div class="sg"><span>Team</span><div class="chips frl2">${["all"].concat(Object.keys(teams).sort()).map(t => `<button class="chip" data-ft="${esc(t)}" aria-pressed="${dr.team === t}">${t === "all" ? "All" : logo(t, "") + esc(t)}</button>`).join("")}</div></div>
    <div class="two">${[["l", "Line", "decimal", ' step="0.5"', "Min", "Max"], ["o", "Odds", "numeric", "", "-200", "+150"]].map(([k, lab, im, st, a, b]) => `<div class="sg"><span>${lab}</span><div class="seg frg"><input id="f-${k}min" type="number" inputmode="${im}"${st} placeholder="${a}" aria-label="${lab} from" value="${esc(dr[k + "min"])}"><i>to</i><input id="f-${k}max" type="number" inputmode="${im}"${st} placeholder="${b}" aria-label="${lab} to" value="${esc(dr[k + "max"])}"></div></div>`).join("")}</div>
    <div class="acts stk"><button class="btn" id="f-reset">Reset</button><button class="btn pri" id="f-ok"></button></div>`, s => {
    s.dataset.kind = "filt";
    const segs = now => $$(".seg", s).forEach(b => slide(b, now)), read = () => { ["lmin", "lmax", "omin", "omax"].forEach(k => dr[k] = $("#f-" + k, s).value); };
    const upd = () => { read(); const f = favs(), n = sortProps(onlyShow(filterProps(D.props, Object.assign({}, dr, {market: ALL_TABS.indexOf(dr.market) >= 0 ? "all" : dr.market}), gameOf, logsOf).filter(p => !dr.watch || f.indexOf(p.pid) >= 0), dr), dr.sort, dr.dir, logsOf, dr.side, D.season, dr.book, D.cup).length; $("#f-ok", s).textContent = ALL_TABS.indexOf(ST.market) >= 0 ? "Apply" : `Show ${n} prop${n === 1 ? "" : "s"}`; };
    $$("[data-sd]", s).forEach(b => b.onclick = () => { dr.side = b.dataset.sd; press("[data-sd]", x => x === b, s); segs(); upd(); });
    $$("[data-fb]", s).forEach(b => b.onclick = () => { dr.book = b.dataset.fb; press("[data-fb]", x => x === b, s); segs(); upd(); });
    $$("[data-ft]", s).forEach(b => b.onclick = () => { dr.team = b.dataset.ft; press("[data-ft]", x => x === b, s); upd(); });
    const tr = $(".frl2", s), t0 = $('[aria-pressed="true"]', tr); segs(true); if (t0) tr.scrollLeft = t0.offsetLeft - 60;
    $$("[data-only]", s).forEach(b => b.onclick = () => { const k = b.dataset.only; dr[k] = dr[k] ? "" : "1"; b.setAttribute("aria-pressed", !!dr[k]); upd(); });
    $$("[data-sort]", s).forEach(b => b.onclick = () => {
      const k = b.dataset.sort;
      if (k === dr.sort) dr.dir = dr.dir === "desc" ? "asc" : "desc"; else { dr.sort = k; dr.dir = k === "player" || k === "line" ? "asc" : "desc"; }
      press("[data-sort]", x => x.dataset.sort === dr.sort, s); $$("[data-sort] .ar", s).forEach(a => a.textContent = a.parentNode.dataset.sort === dr.sort ? (dr.dir === "desc" ? " ↓" : " ↑") : "");
    });
    $$("input", s).forEach(e => e.onchange = e.oninput = upd);
    $("#f-ok", s).onclick = () => { read(); Object.assign(ST, {side: dr.side, sort: dr.sort, dir: dr.dir, team: dr.team, book: dr.book, lmin: dr.lmin, lmax: dr.lmax, omin: dr.omin, omax: dr.omax, watch: dr.watch, trend: dr.trend, moved: dr.moved}); save(); closeSheet(); renderList(); tabbar(); };
    $("#f-reset", s).onclick = () => { Object.assign(ST, {side: "over", sort: "hit10", dir: "desc"}); closeSheet(); resetFilters(); };
    upd();
  });
}
// Today / Tomorrow / Yesterday by the phone's calendar (the payload keeps last night's slate until 6 AM ET)
function dayName(d) {
  const t = new Date(), iso_ = x => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
  const off = k => { const x = new Date(t); x.setDate(x.getDate() + k); return iso_(x); };
  if (SPORT === "nfl" && d !== off(0) && d !== off(1)) return iso(d + "T12:00:00Z").toLocaleDateString("en-US", {weekday: "short", timeZone: "UTC"}) + " " + (+d.slice(5, 7)) + "/" + (+d.slice(8));
  return d === off(0) ? "Today" : d === off(1) ? "Tomorrow" : d === off(-1) ? "Yesterday" : d.slice(5).replace("-", "/");
}
function daySheet() {
  openSheet('<h2 id="sht">Day</h2>' + D.dates.filter(d => /^\d{4}-/.test(d)).map((d, i) => {
    const n = D.games.filter(g => g.date === d).length;
    return `<button class="opt" data-date="${d}"><span>${dayName(d)} · ${n} game${n === 1 ? "" : "s"}</span><span class="ck">${d === ST.date ? "✓" : ""}</span></button>`;
  }).join(""), s => {
    $$("[data-date]", s).forEach(b => b.onclick = () => { AUTO_DAY = false; if (ST.date !== b.dataset.date) { ST.date = b.dataset.date; ST.gid = "all"; save(); render(); swapIn($("#lst")); } closeSheet(); });
  });
}
// what the nightly replay (nba_research_score.py) found: each of the page's signals against what the price said
function scoreSheet() {
  openSheet('<h2 id="sht">Scorecard <span class="tg tf">NOT A BET</span></h2><div class="note" style="font-size:14px">Loading…</div>', () => {});
  const s = $("#sheet"), n = SHEET_N;
  s.dataset.kind = "score";
  const fill = html => { if (SHEET_N === n && !s.hidden) { sheetSize(s, () => { s.innerHTML = '<div class="grab" aria-hidden="true"></div><h2 id="sht">Scorecard <span class="tg tf">NOT A BET</span></h2>' + html; }); const d = $("#sc-ok", s); if (d) d.onclick = closeSheet; } };
  const pc = x => (x * 100).toFixed(1) + "%";
  getf(SPORT + "_research_score.json?t=" + Date.now(), {cache: "no-store"}).then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).then(j => {
    if (!j.props) { fill('<div class="empty"><b>No graded games yet</b></div><div class="acts stk"><button class="btn pri" id="sc-ok">Done</button></div>'); return; }
    const b = j.brier || {};
    const rows = j.signals.filter(x => x.signal !== "Value > 0").map(x => `<div class="scr"><div><b>${esc(x.signal)}</b><i class="vd ${x.verdict === "helps" ? "g" : x.verdict === "hurts" ? "r" : ""}">${esc(x.verdict)}${x.followed !== undefined ? ` · followed ${pc(x.followed)}` : ""}</i></div><div class="num">${x.n || "–"}</div><div class="num">${x.n ? `${pc(x.rate)}<span>vs ${pc(x.implied)}</span>` : "–"}</div><div class="num ${x.roi > 0 ? "up" : x.roi < 0 ? "mu" : ""}">${x.n ? (x.roi > 0 ? "+" : "") + pc(x.roi) : "–"}</div></div>`).join("");
    fill(`<div class="ssl">${j.props.toLocaleString()} props · ${j.nights} ${esc(j.nights_label || "nights")} · ${esc(j.from.slice(5).replace("-", "/"))}–${esc(j.to.slice(5).replace("-", "/"))}</div>
      <div class="scr hd"><div>Signal</div><div class="num">Picks</div><div class="num">Won</div><div class="num">Return</div></div>${rows}
      <div class="sg"><span>Accuracy · lower is better</span></div><div class="kv"><span>Price</span><b class="num">${b["price (no-vig)"]}</b></div><div class="kv"><span>L10 hit rate</span><b class="num">${b["L10 hit rate"]}</b></div><div class="kv"><span>Coin flip</span><b class="num">${b["coin flip"]}</b></div>
      <div class="acts stk"><button class="btn pri" id="sc-ok">Done</button></div>`);
  }).catch(e => fill(`<div class="note" style="font-size:14px">Couldn't load the scorecard (${esc(e.message || e)}).</div><div class="acts stk"><button class="btn pri" id="sc-ok">Done</button></div>`));
}
function leagueSheet() {
  if (SPORT === "nfl") return nflLeagueSheet();
  if (SPORT === "nhl") return nhlLeagueSheet();
  const b = D.sources.books, bk = k => b[k] ? (b[k].stale ? `${Math.round(b[k].age_min)} min old` : "live") : "—";
  openSheet(`<h2 id="sht">Pickz</h2><div class="kv"><span>League</span><b>NBA ✓</b></div>
    <div class="kv"><span>Props updated</span><b id="upd">${ago(D.generated_at)}</b></div>
    <div class="kv"><span>FanDuel prices</span><b>${bk("fd")}</b></div><div class="kv"><span>DraftKings prices</span><b>${bk("dk")}</b></div>
    <button class="opt" id="lg-sc">Scorecard<span class="ck">›</span></button>
    ${(() => { const M = D.proj_meta || {}, c = M.coverage || {};
      return `<div class="kv"><span>Projection model</span><b>${M.error ? esc(M.error) : `${esc(M.version || "")} · ${c.projected || 0}/${c.props || 0} props${M.stale ? ' · <span class="tg tq">STALE</span>' : ""}${M.refresh_pending ? " · updating" : ""}`}</b></div>
        <div class="kv"><span>Box scores through</span><b>${esc(M.logs_through || "—")}</b></div>
        <div class="kv"><span>Picks or bets</span><b><span class="tg tf" style="margin:0">NONE · RESEARCH ONLY</span></b></div>
        <button class="opt" id="lg-pj">Model scorecard<span class="ck">›</span></button>`; })()}
    <div class="acts"><a class="btn" href="index.html" style="display:flex;align-items:center;justify-content:center;text-decoration:none">Back to Pickz</a><button class="btn pri" id="lg-ok">Done</button></div>`, s => { $("#lg-ok", s).onclick = closeSheet; $("#lg-sc", s).onclick = scoreSheet; $("#lg-pj", s).onclick = projScoreSheet; });
}
function dvpSheet(grp, mkt) {
  const rk = (D.ranks || {})[ST.date] || {}, tbl = rk.dvp || {}, n = rk.teams || 0;
  grp = grp || DVP_GRPS()[0][0];
  const mks = ORDER.filter(m => tbl[grp] && tbl[grp][m]);
  mkt = mkt && mks.indexOf(mkt) >= 0 ? mkt : mks.indexOf(ST.market) >= 0 ? ST.market : mks[0];
  const t = (tbl[grp] || {})[mkt] || {}, order = Object.keys(t).sort((a, b) => t[b] - t[a]);
  const rows = order.map(team => { const r = t[team], cl = {good: "up", bad: "dn", mid: "md"}[rankCls(r, n, "over")];
    const val = ((rk.val || {})[grp] || {})[mkt] || {};
    return `<div class="dvt"><b class="${cl}">${ord(r)}</b><span>${logo(team, "").replace("<img ", '<img loading="lazy" ')}${esc((TEAMS[team] || [team])[0])}</span><span>${val[team] !== undefined ? `<em class="dvv">${SPORT === "nhl" ? (+val[team]).toFixed(1) : r1(val[team])}</em>` : ""}${team}</span></div>`; }).join("");
  const html = `<h2 id="sht">Defense vs Position</h2>
    <div class="seg" role="group" aria-label="Position">${DVP_GRPS().map(([k, l]) => `<button data-dg="${k}" aria-pressed="${k === grp}">${l}</button>`).join("")}</div>
    <div class="chips">${mks.map(m => `<button class="chip" data-dm="${m}" aria-pressed="${m === mkt}">${TAB[m]}</button>`).join("")}</div>
    ${rows || '<div class="empty"><b>No games</b></div>'}<div class="acts stk"><button class="btn pri" id="dv-ok">Done</button></div>`;
  const bind = s => {
    $$("[data-dg]", s).forEach(b => b.onclick = () => redraw(b.dataset.dg, mkt));
    $$("[data-dm]", s).forEach(b => b.onclick = () => redraw(grp, b.dataset.dm));
    $("#dv-ok", s).onclick = closeSheet;
  };
  const redraw = (g2, m2) => { const s = $("#sheet"), y = s.scrollTop; dvpSheet(g2, m2); s.scrollTop = y; };
  if (!$("#sheet").hidden && $("#sheet").dataset.kind === "dvp") { sheetSize($("#sheet"), () => morph($("#sheet"), '<div class="grab" aria-hidden="true"></div>' + html)); bind($("#sheet")); }
  else { openSheet(html, bind); $("#sheet").dataset.kind = "dvp"; }
}
// ── player page ──
function allLines(p) {
  const s = {};
  ["fd", "dk"].forEach(b => { if (p.books[b]) p.books[b].rungs.forEach(r => s[r[0]] = 1); });
  return Object.keys(s).map(Number).sort((a, b) => a - b);
}
// ── any player's page, prop or not: docs/player/{pid}.json (nba_players), charted like a prop's with a line he sets
// (his average, to the half below), no books; reached from search, a box score row or the Injuries list ──
const VPL = new Map();
let PIDX = null, VP = new Map(), SRCH_N = 0;
function playerIndex() {
  if (SPORT !== "nba") return Promise.resolve(nflIndex());
  if (!PIDX) PIDX = getf("player/index.json").then(r => r.ok ? r.json() : null).catch(() => null).then(j => j ? j.players : []);
  return PIDX;
}
function playerLoad(pid) {
  if (SPORT !== "nba") return nflPlayerLoad(pid);
  if (VPL.has(pid)) return Promise.resolve(VPL.get(pid));
  return getf(`player/${pid}.json`).then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).then(j => { VPL.set(pid, j); return j; });
}
// a prop by id, or a player page: "v|<pid>|<market>" (his next game on the slate, if any, for the opponent and ranks)
function propFor(id) {
  const real = D.props.find(x => x.id === id);
  if (real || !String(id).startsWith("v|")) return real;
  if (VP.has(id)) return VP.get(id);
  const [, pidS, market] = String(id).split("|"), pid = +pidS, v = VPL.get(pid);
  if (!v || !NAME[market]) return null;
  const g = D.games.filter(x => (x.home === v.team || x.away === v.team) && x.state !== "final" && x.state !== "postponed")
    .sort((a, b) => a.tip < b.tip ? -1 : 1)[0];
  const opp = g ? (g.home === v.team ? g.away : g.home) : null, rk = g ? (D.ranks || {})[g.date] || {} : {};
  // his spot in the game's lineup, else his usual one, as nba_research.tonight_spots
  const st = SPORT === "nba" && g ? (((D.lineups || {})[g.date + "|" + v.team] || {}).starters || []).find(x => x[0] === pid) : null;
  const spot = st && st[2] || v.pos, grp = SPORT === "nba" && GRPN[spot] ? spot : MU_GROUP(v.pos);
  const vp = {id: id, v: true, gid: g ? g.gid : "none:" + v.team, pid: pid, market: market, player: v.name, team: v.team, opp: opp,
    home: g ? g.home === v.team : null, books: {}, main: null, hist: {}, proj: null, flag: null, live: null, summary: null,
    ctx: {pos: v.pos, group: grp, teams: rk.teams || 0, rank_n: g && rk.n ? rk.n[opp] : null,
          dvp_rank: g && grp && rk.dvp && rk.dvp[grp] && rk.dvp[grp][market] ? rk.dvp[grp][market][opp] || null : null,
          def_rank: g && rk.def ? rk.def[opp] || null : null}};
  VP.set(id, vp);
  return vp;
}
// a player page's starting line: his average for the stat (this season with 3+ games, else his last 10), to the half below
function vLine(p) {
  const logs = logsOf(p), cur = logs.filter(l => seasonOf(l.date) === D.season), use = (cur.length >= 3 ? cur : logs.slice(-10))
    .map(l => statValue(l, p.market)).filter(x => x !== null);
  return use.length ? Math.floor(use.reduce((a, b) => a + b, 0) / use.length) + .5 : .5;
}
// open a player: his prop on the slate's date (this stat, else his first), else his player page
function openPlayer(pid, market) {
  const m = market || (NAME[ST.market] ? ST.market : defaultMarket(pid));
  const ps = D.props.filter(p => p.pid === pid && (gameOf(p.gid) || {}).date === ST.date);
  const real = ps.find(p => p.market === m) || ps.sort((a, b) => ORDER.indexOf(a.market) - ORDER.indexOf(b.market))[0];
  const go = () => openProp(real ? real.id : `v|${pid}|${m}`);
  if (!$("#sheet").hidden) closeSheet();
  if (MUP) { history.back(); setTimeout(go, 450); } else go();
}
function openProp(id, push) {
  if (String(id).startsWith("v|") && !VPL.has(+String(id).split("|")[1])) {
    const tok = ++OPEN_N, at = CUR;
    busy(true);
    playerLoad(+String(id).split("|")[1]).then(() => { busy(false); if (tok === OPEN_N && CUR === at) openProp(id, push); }, () => { busy(false); if (tok === OPEN_N) toast("Couldn't load that player"); });
    return;
  }
  OPEN_N++;
  const p = propFor(id);
  if (!p) return;
  recentAdd(p);
  const fresh = CUR !== id, was = !!CUR, who = x => String(x).split("|").slice(0, 2).join("|");
  const same = was && who(CUR) === who(id);              // another stat of the same player: his filters and window stay
  CUR = id;
  if (fresh) Object.assign(DT, {line: p.v ? vLine(p) : p.main !== null ? p.main : allLines(p)[0], fresh: null}, same ? {} : {
                                 win: windowed(logsOf(p), "season", D.season).length ? "season" : "l10", home: null, starter: null, blow: null, fav: null, wind: null,
                                 result: null, rest: null, cup: null, cupWin: null, ranges: {}, without: {}, with: {}, def: false,
                                 open: {}, ovs: [], q: null, qFrom: null});
  if (fresh && same && DT.q) { DT.qFrom = DT.line; DT.line = quarterLine(DT.line); }   // the quarter stays: its line too
  if (push !== false) history.pushState({p: id, d: navDepth() + 1}, "", hashState());
  const pg = $("#pg");
  pg.hidden = false;                        // (off-screen until it slides in; it must lay out for the pills to measure)
  if (fresh) { renderProp(was ? undefined : "open"); afterWrites(() => { pg.scrollTop = 0; }); }
  if (was) return;
  // the page lays out off-screen for a frame, then slides in as a Web Animation (on the compositor, no forced layout);
  // the timer covers a background tab, where no frames come
  const go = () => {
    if (!CUR || pg.classList.contains("on")) return;
    pg.classList.add("on"); $(".shade").classList.add("on");
    if (!REDUCED && !document.hidden) glide(pg, "X", "none", 440);
  };
  requestAnimationFrame(() => requestAnimationFrame(go)); setTimeout(go, 150);
  if (!TOUCH) setTimeout(() => { const b = $("#pg .bk"); if (b) b.focus({preventScroll: true}); }, 50);
}
// an iOS push: the page slides in from the right while the list drifts a third left under a shade. Safari's edge swipe
// back animates by itself, so after one the page closes with no second slide
let EDGE_T = 0;
const EASE = "cubic-bezier(.32,.72,0,1)", REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
// new content rises into place: a tab, a side, a view or a stat switched (not a background refresh)
const swapIn = el => { if (el && !REDUCED && !document.hidden) el.animate([{opacity: 0, transform: "translateY(6px)"}, {opacity: 1, transform: "none"}], {duration: 260, easing: EASE}); };
function closeProp(instant) {
  const pg = $("#pg"), sh = $(".shade");
  clearTimeout(PX && PX.lazy);
  // hidden at once; its DOM torn down when the phone is idle (a big page freed in the slide's last frame drops frames)
  const done = () => { if (!CUR && !pg.hidden) { pg.hidden = true; PX = null; idle(() => { if (!CUR && pg.hidden) pg.innerHTML = ""; }); } };
  pg.classList.remove("on");
  if (instant || REDUCED) { sh.classList.add("snap"); sh.classList.remove("on"); void sh.offsetWidth; sh.classList.remove("snap"); done(); }
  else { sh.classList.remove("on"); glide(pg, "X", "off", 380).finished.then(done, done); setTimeout(done, 440); }
  const id = CUR; CUR = null;
  const b = !TOUCH && id && document.querySelector(`.pr[data-id="${CSS.escape(id)}"]`); if (b) b.focus({preventScroll: true});
}
let TEAMS = {ATL: ["Atlanta Hawks", "#C8102E"], BOS: ["Boston Celtics", "#007A33"], BKN: ["Brooklyn Nets", "#2a2a2a"],
  CHA: ["Charlotte Hornets", "#00788C"], CHI: ["Chicago Bulls", "#CE1141"], CLE: ["Cleveland Cavaliers", "#860038"],
  DAL: ["Dallas Mavericks", "#00538C"], DEN: ["Denver Nuggets", "#0E2240"], DET: ["Detroit Pistons", "#C8102E"],
  GSW: ["Golden State Warriors", "#1D428A"], HOU: ["Houston Rockets", "#CE1141"], IND: ["Indiana Pacers", "#002D62"],
  LAC: ["LA Clippers", "#1D428A"], LAL: ["Los Angeles Lakers", "#552583"], MEM: ["Memphis Grizzlies", "#5D76A9"],
  MIA: ["Miami Heat", "#98002E"], MIL: ["Milwaukee Bucks", "#00471B"], MIN: ["Minnesota Timberwolves", "#0C2340"],
  NOP: ["New Orleans Pelicans", "#0C2340"], NYK: ["New York Knicks", "#006BB6"], OKC: ["Oklahoma City Thunder", "#007AC1"],
  ORL: ["Orlando Magic", "#0077C0"], PHI: ["Philadelphia 76ers", "#006BB6"], PHX: ["Phoenix Suns", "#1D1160"],
  POR: ["Portland Trail Blazers", "#E03A3E"], SAC: ["Sacramento Kings", "#5A2D81"], SAS: ["San Antonio Spurs", "#2b2b2b"],
  TOR: ["Toronto Raptors", "#CE1141"], UTA: ["Utah Jazz", "#4B2C82"], WAS: ["Washington Wizards", "#002B5C"]};
let POSN = {PG: "Point Guard", SG: "Shooting Guard", SF: "Small Forward", PF: "Power Forward", C: "Center", G: "Guard",
  F: "Forward", "G-F": "Guard-Forward", "F-G": "Forward-Guard", "F-C": "Forward-Center", "C-F": "Center-Forward"};
let TAB_ORDER = ["points", "assists", "rebounds", "threes", "pts_ast", "pts_reb", "reb_ast", "pra", "double_double"];
let TAB = {live: "Live", stale: "Stale", points: "Points", rebounds: "Rebs", assists: "Assists", threes: "3PTM", pra: "PRA", pts_reb: "P+R", pts_ast: "P+A", reb_ast: "R+A", double_double: "Dbl-Dbl"};
let GRPN = {G: "guards", F: "forwards", C: "centers", PG: "point guards", SG: "shooting guards", SF: "small forwards", PF: "power forwards"};
const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>',
  share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M21 3 3 10.5l7 2.5 2.5 7L21 3Z"/><path d="m10 13 4.5-4.5"/></svg>',
  star: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3Z"/></svg>',
  pm: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M8 1.5v8M4 5.5h8M4 14h8"/></svg>',
  cup: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3.5h10V9a5 5 0 0 1-10 0V3.5Z"/><path d="M7 5.5H3.5a3.5 3.5 0 0 0 4 4.4M17 5.5h3.5a3.5 3.5 0 0 1-4 4.4M12 14v4.5M8 20.5h8"/></svg>',
  bars: '<svg viewBox="0 0 18 16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M1.5 1.5v13h15"/><path stroke-width="2.2" d="M5.5 11.5v-4M9 11.5v-7M12.5 11.5v-5M16 11.5V9"/></svg>',
  menu: '<svg viewBox="0 0 22 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M2 3h18M5 8h12M8 13h6"/></svg>',
  search: '<svg viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="7.5" cy="7.5" r="5.5"/><path d="m12 12 4.5 4.5"/></svg>',
  props: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M8.5 5.5H21M8.5 12H21M8.5 18.5H21"/><circle cx="3.6" cy="5.5" r=".6" fill="currentColor"/><circle cx="3.6" cy="12" r=".6" fill="currentColor"/><circle cx="3.6" cy="18.5" r=".6" fill="currentColor"/></svg>',
  people: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5"/><circle cx="17" cy="9" r="2.6"/><path d="M15.8 14.2c2.6-.3 4.3 1.3 4.8 4.3"/></svg>',
  wowy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="8.8" cy="12" r="6.3"/><circle cx="15.2" cy="12" r="6.3"/></svg>',
  injuries: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><rect x="2.5" y="2.5" width="19" height="19" rx="5"/><path d="M10 6.5h4V10h3.5v4H14v3.5h-4V14H6.5v-4H10z"/></svg>',
  ham: '<svg viewBox="0 0 22 16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M2 2.5h18M2 8h18M2 13.5h18"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 10.5v8"/><circle cx="12" cy="6.2" r=".9" fill="currentColor" stroke="none"/></svg>',
  combo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="13" height="14" rx="3"/><path d="M8 3h10a3 3 0 0 1 3 3v10"/><path d="M9.5 11v6M6.5 14h6"/></svg>',
  down: '<svg viewBox="0 0 12 8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m2 2 4 4 4-4"/></svg>'};
const favs = () => { try { return JSON.parse(localStorage.getItem(LS("pickz_fav")) || "[]"); } catch (e) { return []; } };
function toggleFav(pid) {
  try { const f = favs(), i = f.indexOf(pid); if (i >= 0) f.splice(i, 1); else f.push(pid); localStorage.setItem(LS("pickz_fav"), JSON.stringify(f)); } catch (e) {}
}
// tier of a rank among n teams: thirds (1 = the toughest defense)
const tierOf = (r, n) => !r || !n ? null : r <= Math.ceil(n / 3) ? "tough" : r > n - Math.ceil(n / 3) ? "soft" : "mid";
function rankCls(r, n, side) {
  const t = tierOf(r, n);
  if (!t || t === "mid") return "mid";
  return (t === "soft") === (side !== "under") ? "good" : "bad";
}
function oppSet(table, tier, n) {
  const out = [];
  Object.keys(table || {}).forEach(t => { if (tierOf(table[t], n) === tier) out.push(t); });
  return out;
}
function grade(p, side) {
  const c = p.ctx || {}, dvp = !!c.dvp_rank, r = c.dvp_rank || c.def_rank, n = c.teams;
  if (!r || !n || n < 2) return null;
  const q = (r - 1) / (n - 1), k = rankCls(r, n, side);        // q: 0 = the toughest defense, 1 = the softest (flipped for an under)
  return {q: side === "under" ? 1 - q : q, r: r, n: n, k: k, c: {good: "up", mid: "md", bad: "dn"}[k], w: {good: "Good", mid: "Average", bad: "Tough"}[k] + " matchup",
          vs: `${p.opp || ""} vs ${dvp ? GRPN[c.group] || "his position" : "everyone"}`};
}
// the player page's wheel: the opponent's rank, in the matchup's color, and the arc filled by how good it is for the side shown
function muWheel(gr) {
  const R = 35, C = 2 * Math.PI * R, arc = C * .75, fill = gr ? arc * Math.max(.06, gr.q) : 0;
  const ring = (col, len) => `<circle cx="39" cy="39" r="${R}" fill="none" stroke="${col}" stroke-width="5" stroke-linecap="round" stroke-dasharray="${len.toFixed(1)} ${C.toFixed(1)}"/>`;
  return `<svg class="${gr ? gr.c : ""}" viewBox="0 0 78 78" aria-hidden="true"><g transform="rotate(135 39 39)">${ring("#3a3a3a", arc)}${gr ? ring("currentColor", fill) : ""}</g>` +
    `<text class="gn num" x="39" y="46.5">${gr ? ord(gr.r) : "–"}</text></svg>`;
}
const muTrack = gr => `<div class="mus-t" aria-hidden="true">${["bad", "mid", "good"].map(k => `<i class="${k}${k === gr.k ? " on" : ""}"></i>`).join("")}<u style="left:${(gr.q * 100).toFixed(1)}%"></u></div>`;
// how good the matchup is for the side shown, in words and on a Tough - Good scale: the opponent's rank against his
// position in this stat, colored by thirds as the list's DvP box is
function muScale(gr) {
  if (!gr) return '<div class="mus"><div class="mus-h"><b>Matchup</b><span>Not ranked yet</span></div></div>';
  return `<div class="mus"><div class="mus-h"><b class="${gr.c}">${gr.w}</b><span>${esc(gr.vs)}</span></div>
    ${muTrack(gr)}
    <div class="mus-f"><span>Tough</span><b class="num">${ord(gr.r)} of ${gr.n}</b><span>Good</span></div></div>`;
}
// ov = the log key drawn as white outline boxes over the stat bars (min / fga / fg3a / fta / usg), or null
function chart2(logs, market, line, ov, grow) {
  const n = logs.length;
  if (!n) return '<div class="empty" style="padding:40px 0"><b>No games</b>Nothing matches this window and these filters.</div>';
  const vals = logs.map(l => statValue(l, market)), ovs = ov ? logs.map(l => l[ov]) : [];
  const num = x => x !== null && x !== undefined;
  // the white boxes share the bars' scale when their numbers are like the stat's (targets on receptions, minutes on
  // points); NFL overlays on another scale (snap %, target share, the spread, the total, the margin, or volume far off
  // the stat's size) get their own: the tallest box near the top, each box labelled with its own value (signed ones by size)
  const stTop = Math.max(line, ...vals.filter(num), 1), oMax = Math.max(0, ...ovs.filter(num).map(Math.abs));
  const own = SPORT !== "nba" && !!ov && oMax > 0 && (OWN_OV.has(ov) || oMax > stTop * 1.25 || oMax < stTop * .35);
  const top = own ? stTop : Math.max(stTop, ...ovs.filter(num));
  // measured from the reference: bars start 35 pt in and the plot is 144.6 pt tall; a slot is a fifth of the width until
  // there are more than 5 games (5 or fewer: 69 pt slots, 8.3 pt gaps; 10: 34 pt, 3 pt; 20 scroll sideways)
  // T: room for the line's own number (it sits above the line) when the line is over every bar
  const W0 = Math.min(VW, 520) - 30.6, AX = 35, ne = Math.max(n, 5);
  const gap = Math.max(2.4, 8.3 - (ne - 5) * 1.06), slot = Math.max(30, (W0 - AX + gap) / ne);
  const W = Math.max(W0, AX + n * slot - gap), T = 18, B = T + 144.6, H = B + 38;
  const y = v => B - v / top * (B - T), ym = own ? v => B - Math.abs(v) / (oMax / .86) * (B - T) : y;
  const oname = ov ? OVL[ov] : "";
  const o = [`<svg class="c2${grow ? " grow" : ""}" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(NAME[market])}${ov ? " and " + oname : ""} by game, ${n} games, line ${line}">`];
  // the top label stays off when the line sits at the top: its own label is there
  const axis = `${y(line) - y(top) < 14 ? "" : `<text class="ax" x="0" y="${y(top) + 7.1}">${r1(top)}</text>`}<text class="ax" x="0" y="${B - 3.5}">0</text>`;
  const pin = W > W0;                                   // it scrolls: the labels go in a strip that stays put
  if (!pin) o.push(axis);
  logs.forEach((l, i) => {
    const v = vals[i], m = ov ? ovs[i] : null, x = AX + i * slot, w = slot - gap, cx = x + w / 2;
    const res = v === null ? "none" : v > line ? "over" : v < line ? "under" : "push";
    const fill = res === "over" ? "var(--grn)" : res === "under" ? "var(--red)" : "#8e8e93";
    const d = iso(l.date + "T12:00:00Z").toLocaleDateString("en-US", {month: "numeric", day: "numeric", timeZone: "UTC"});
    const ovTxt = ov && num(m) ? `, ${r1(m)} ${oname}` : "";
    const desc = l.dnp ? `${d} ${l.home ? "vs" : "at"} ${l.opp}: did not play (0 snaps), not in the hit rate` : `${d} ${l.home ? "vs" : "at"} ${l.opp}: ${v === null ? "no value" : v} ${short(market)}${ovTxt || (SPORT === "nfl" ? (l.snap_pct !== null && l.snap_pct !== undefined ? `, ${l.snap_pct}% of snaps` : "") : ` in ${l.min} minutes`)}, ${res} ${line}`;
    let g = `<g class="br" tabindex="0" role="button" aria-label="${esc(desc)}, box score" data-gid="${esc(l.gid)}" data-tm="${esc(l.team)}" style="--d:${Math.min(i, 19) * 14}ms"><title>${esc(desc)}</title>`;
    const hv = v !== null && v > 0 ? B - y(v) : 0;
    if (hv) g += `<rect class="bv" x="${x}" y="${y(v)}" width="${w}" height="${hv}" fill="${fill}"/>`;
    // the stat's label: inside the bar's foot when it fits, else just above the bar
    const vin = hv >= 18, vy = vin ? B - 3.5 : B - hv - 4;
    if (num(m)) {
      const hm = B - ym(m);
      g += hm > 0 ? `<rect class="bm" x="${x + .65}" y="${ym(m) + .65}" width="${w - 1.3}" height="${Math.max(0, hm - .65)}" fill="none" stroke="#fff" stroke-width="1.1"/>`
        : `<line class="bm" x1="${x}" x2="${x + w}" y1="${B - .55}" y2="${B - .55}" stroke="#fff" stroke-width="1.1"/>`;
      // its label: inside the box's top when the box clears the bar by 34+, else just above the box's top
      let my = hm - hv >= 34 ? ym(m) + 18 : ym(m) - 5;
      if (hm < hv && hm >= 34) my = ym(m) + 17;           // a tall box inside the bar: its label at its top
      else if (hm < hv && vin) {                         // a short box: its label just above it, clear of the stat's,
        my = Math.min(ym(m) - 5, B - 19);                // which is always at the foot
        if (B - my + 11 > hv) my = B - hv - 5;           // no room left in the bar: above the bar
      }
      if (!vin && Math.abs(my - vy) < 13) my = Math.min(my, vy) - 13;   // both above a short bar: stack them
      if (v === null && l.dnp) my = Math.min(my, B - 20);                // above the DNP
      my = Math.max(my, T + 9);                                          // never above the plot
      g += `<text class="mn" x="${cx}" y="${my}" text-anchor="middle">${ov === "min" || ov === "usg" ? r1(m) : SIGNED_OV.has(ov) && m > 0 ? "+" + r1(m) : r1(m)}</text>`;
    }
    if (v !== null) g += `<text class="${vin ? "vv" : "vw"}" x="${cx}" y="${vy}" text-anchor="middle">${v}</text>`;
    else if (l.dnp) g += `<rect class="bdn" x="${x}" y="${B - 2}" width="${w}" height="2"/><text class="vw dnl" x="${cx}" y="${B - 7}" text-anchor="middle">DNP</text>`;
    g += `<text class="xl" x="${cx}" y="${B + 17.4}" text-anchor="middle">${d}</text><text class="xl" x="${cx}" y="${B + 30.5}" text-anchor="middle">${l.home ? "" : "@"}${esc(l.opp)}</text></g>`;
    o.push(g);
  });
  const ln = `<g class="ln" style="transform:translateY(${y(line).toFixed(2)}px)">`;
  o.push(`${ln}<line x1="0" x2="${W}" y1="0" y2="0" stroke="#fff" stroke-width=".9"/>`);
  const lab = `<text class="lx" x="0" y="-5.2">${line}</text>`;
  if (!pin) { o.push(lab + "</g></svg>"); return o.join(""); }
  o.push("</g></svg>");
  // the strip covers the scroller's side margin too (15.3), so nothing scrolls past on its left
  return `<div class="c2s"><svg class="c2 c2y" width="${AX + 15.3}" height="${H}" aria-hidden="true"><g transform="translate(15.3 0)">${axis}${ln}<line x1="0" x2="${AX}" y1="0" y2="0" stroke="#fff" stroke-width=".9"/>${lab}</g></g></svg>${o.join("")}</div>`;
}
// every rung either book posts: the hit rate there (this window and filters), the fair price, each book's price on
// the side. Tap a rung to use it. Green = better than fair; the HIT colors follow the list's rule (hbox).
function ladder(p, win, side, cur, winLab) {
  const vals = win.map(l => statValue(l, p.market)), k = side === "under" ? 2 : 1, Ls = allLines(p);
  // only the columns with something in them: no FAIR without a two-sided price, no MODEL without a projection, a book only if posted
  const has = {fv: Ls.some(L => fairSide(p, L, side) !== null), mo: Ls.some(L => !!projAt(p, L, side)), fd: !!p.books.fd, dk: !!p.books.dk};
  const cols = [["", "46px"], ["", "56px"], ["fv", "54px"], ["mo", "50px"], ["fd", "1fr"], ["dk", "1fr"]].filter(c => !c[0] || has[c[0]]);
  const grid = ` style="grid-template-columns:${cols.map(c => c[1]).join(" ")}"`;
  const rows = Ls.map(L => {
    const s = hitSummary(vals, L), hits = side === "under" ? s.under : s.over;
    const fs = fairSide(p, L, side), h = hbox({n: s.n, rate: s.n ? hits / s.n : null}, chanceSide(p, L, side));
    const px = b => { const r = rungAt(p.books[b], L); return r && r[k] ? `<span class="${fs !== null && r[k] * fs > 1 ? "best" : ""}">${american(r[k])}</span>` : '<span class="na">—</span>'; };
    const pj = projAt(p, L, side), mo = !pj ? "—" : pct(pj.model);   // model alone on every rung: one monotone column
    return `<button class="lr${L === cur ? " on" : ""}" data-ll="${L}" aria-pressed="${L === cur}"${grid}><span>${L}</span><span class="${h.c}">${h.t}</span>${has.fv ? `<span class="fv">${fs === null ? "—" : american(1 / fs)}</span>` : ""}${has.mo ? `<span class="mo">${mo}</span>` : ""}${has.fd ? px("fd") : ""}${has.dk ? px("dk") : ""}</button>`;
  }).join("");
  return `<div class="ldr"><div class="lh2"${grid}><span>LINE</span><span>HIT ${esc(winLab)}</span>${has.fv ? "<span>FAIR</span>" : ""}${has.mo ? "<span>MODEL</span>" : ""}${has.fd ? "<span>FD</span>" : ""}${has.dk ? "<span>DK</span>" : ""}</div>${rows}</div>
`;
}
// the projection engine's card: a model estimate, kept apart from the book prices and never a pick
const STATN = {pts: "Points", reb: "Rebounds", ast: "Assists", fg3m: "3-pointers"};
function projCard(p, line, side) {
  const M = D.proj_meta || {}, pr = p.proj, unit_ = esc(short(p.market));
  const head = `<h3>Model Projection <span class="tg tf" style="margin-left:6px">MODEL ESTIMATE · NOT A BET</span>${M.stale ? ' <span class="tg tq">STALE</span>' : ""}</h3>`;
  if (M.error || !pr) return head + `<div class="box0 pj"><div class="note" style="margin:0">${esc(M.error ? "Unavailable" : "Not projected yet")}</div></div>`;
  const at = projAt(p, line, side), sd = side === "under" ? "Under" : "Over";
  // the pmf as bars, the selected line marked
  const vals = pr.pmf[1], start = pr.pmf[0], mx = Math.max(...vals), W = Math.min(VW, 520) - 56, H = 54;
  const bw = W / vals.length, xL = (line - start + .5) * bw;
  const bars = vals.map((v, i) => { const k = start + i, h = mx ? v / mx * (H - 4) : 0, win = side === "under" ? k < line : k > line;
    return `<rect x="${(i * bw).toFixed(2)}" y="${(H - h).toFixed(2)}" width="${Math.max(bw - 1, .6).toFixed(2)}" height="${h.toFixed(2)}" fill="${win ? "#4a8f6f" : "#3a3a3c"}"/>`; }).join("");
  const svg = `<svg class="pjh" width="${W}" height="${H + 14}" viewBox="0 0 ${W} ${H + 14}" role="img" aria-label="projected ${unit_} distribution">${bars}<line x1="${xL}" x2="${xL}" y1="0" y2="${H}" stroke="#fff" stroke-width="1.2" stroke-dasharray="3 2"/><text x="0" y="${H + 12}">${start}</text><text x="${W}" y="${H + 12}" text-anchor="end">${start + vals.length - 1}</text></svg>`;
  const pl = D.proj_players && D.proj_players[String(p.pid)];
  const other = pl && pl.min ? `<div class="kv"><span>Minutes</span><b>${(+pl.min.mean).toFixed(1)} <small>(${pl.min.q10}–${pl.min.q90})</small></b></div>` : "";
  const inj = (D.injuries[gameOf(p.gid).date + "|" + p.pid] || {}).official, av = inj && M.availability && M.availability[inj.status];
  const avail = inj ? `<div class="kv"><span>Plays tonight?</span><b>${esc(inj.status)}${av && av[1] ? ` · ${Math.round((av[0] + 1) / (av[1] + 2) * 100)}% <small>(${av[0]}/${av[1]})</small>` : ""}</b></div>` : "";
  return head + `<div class="box0 pj">
    <div class="pjt"><div><b class="num">${(+pr.mean).toFixed(1)}</b> <i>${unit_} · mean</i></div><div class="pjr num">median ${pr.q50} · 80% range ${pr.q10}–${pr.q90}</div></div>
    ${svg}
    <div class="kv"><span>${sd} ${line} · model + market</span><b>${at.blend === null ? "— <small>no two-sided price here</small>" : pct(at.blend)}</b></div>
    <div class="kv mo1"><span>${sd} ${line} · model alone</span><b>${pct(at.model)}${at.push > .001 ? ` <small>· push ${pct(at.push)}</small>` : ""}</b></div>
    <div class="kv"><span>Held-out 2024-25 vs FanDuel close</span><b class="dn">Lost</b></div>
    <div class="kv"><span>Blend with the price</span><b>Added nothing</b></div>
    ${other}${avail}
    <button class="lk" id="pjsc" style="padding:12px 16px 6px 0;font-size:13px">Model scorecard ›</button></div>`;
}
// the projection engine's record: the pre-registered held-out test (proj_meta.backtest) and the forward record
function projScoreSheet() {
  openSheet('<h2 id="sht">Model scorecard <span class="tg tf">NOT A BET</span></h2><div class="note" style="font-size:14px">Loading…</div>', () => {});
  const s = $("#sheet"), n = SHEET_N, M = D.proj_meta || {}, B = M.backtest || {};
  const pc = x => x == null ? "–" : (x * 100).toFixed(1) + "%", f4 = x => x == null ? "–" : x.toFixed(4);
  const ci = c => c ? `${c[0] > 0 ? "+" : ""}${c[0].toFixed(4)} <small>(${c[1].toFixed(4)} to ${c[2].toFixed(4)})</small>` : "–";
  const per = Object.entries(B.periods || {}).map(([season, p]) => {
    const m = p.market;
    return `<div class="kv"><span>${esc(season)}${season === M.tuned_on ? ' <span class="tg tq">TUNING · IN-SAMPLE</span>' : ""} · ${p.n ? p.n.toLocaleString() : 0} player-games</span><b>CRPS vs recent form ${ci(p.crps_vs_b2)}</b></div>` +
      (p.label ? `<div class="kv"><span>${esc(p.label)}</span></div>` : "") +
      (m ? `<div class="kv"><span>${esc(season)} · ${m.n.toLocaleString()} FanDuel lines</span><b>log loss: model ${f4(m.model_ll)} · blend ${f4(m.blend_ll)} · close ${f4(m.close_ll)}</b></div>
            <div class="kv"><span>blend − close</span><b>${ci(m.blend_minus_close)}</b></div>` : "");
  }).join("");
  const vds = (B.verdicts || []).map(v => { const m = /^(.*):\s*(YES|NO)\b\s*(.*?)\.?$/.exec(v);
    return m ? `<div class="kv"><span>${esc(m[1])}${m[3] ? ` <small>${esc(m[3])}</small>` : ""}</span><b class="${m[2] === "YES" ? "up" : "dn"}">${m[2]}</b></div>` : `<div class="kv"><span>${esc(v)}</span></div>`; }).join("");
  const fill = html => { if (SHEET_N === n && !s.hidden) { sheetSize(s, () => { s.innerHTML = '<div class="grab" aria-hidden="true"></div><h2 id="sht">Model scorecard <span class="tg tf">NOT A BET</span></h2>' + html; }); const d = $("#ps-ok", s); if (d) d.onclick = closeSheet; } };
  getf("nba_proj_score.json?t=" + Date.now(), {cache: "no-store"}).then(r => r.ok ? r.json() : null).catch(() => null).then(j => {
    const fwd = j && j.graded ? `<div class="kv"><span>graded since ${esc(j.from || "")}</span><b>${j.graded} props</b></div>
      <div class="kv"><span>log loss</span><b>model ${f4(j.model_logloss)} · blend ${f4(j.blend_logloss)}${j.close_logloss != null ? " · close " + f4(j.close_logloss) : ""}</b></div>
      ${j.blend_minus_close ? `<div class="kv"><span>blend − close</span><b>${ci(j.blend_minus_close)}</b></div>` : ""}
      ${j.clv ? `<div class="kv"><span>CLV · close moved toward model</span><b>${pc(j.clv.mean)} · ${pc(j.clv.share_positive)} of ${j.clv.n}</b></div>` : ""}
      ${[["reliability_model", "model"], ["reliability_blend", "blend"], ["reliability_close", "close"]].filter(([k]) => j[k]).map(([k, lab]) =>
        `<div class="kv"><span>Calibration · ${lab}</span><b class="cal">${j[k].filter(b => b[0]).map(b => `${pc(b[1])}→${pc(b[2])}`).join(" · ")}</b></div>`).join("")}`
      : '<div class="empty"><b>No graded forecasts yet</b></div>';
    fill(`<div class="sg"><span>Backtest</span></div>${per || '<div class="empty"><b>No results yet</b></div>'}
      ${vds ? `<div class="sg"><span>Pre-registered verdicts</span></div>${vds}` : ""}
      <div class="sg"><span>Forward record</span></div>${fwd}
      <div class="acts stk"><button class="btn pri" id="ps-ok">Done</button></div>`);
  });
}
// each book's main line over time (a step per change), its open and its price now
function histChart(p) {
  const H = p.hist || {}, books = [["fd", "FanDuel", "#2d9bff"], ["dk", "DraftKings", "#62d26f"]].filter(([b]) => (H[b] || []).length);
  if (!books.length) return '<div class="empty" style="padding:16px 0"><b>No history yet</b></div>';
  // a point's time: minutes since the payload's hist_t0 (nba_research's compact history), or an ISO string (older files)
  const T0 = D.hist_t0 ? iso(D.hist_t0).getTime() : 0, ms = t => typeof t === "number" ? T0 + t * 60000 : iso(t).getTime();
  const end = Math.max(Date.now() - 60000, ...books.map(([b]) => ms(H[b][H[b].length - 1][0])));
  const t0 = Math.min(...books.map(([b]) => ms(H[b][0][0])));
  const vals = books.flatMap(([b]) => H[b].map(x => x[1]));
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi - lo < 1) { lo -= .5; hi += .5; }
  const W = Math.min(VW, 520) - 30.6, Hh = 92, AX = 30, x = t => AX + (W - AX - 6) * (ms(t) - t0) / Math.max(1, end - t0);
  const y = v => 10 + (Hh - 22) * (hi - v) / (hi - lo);
  const o = [`<svg class="hc" width="${W}" height="${Hh}" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Main line over time">`];
  [hi, lo].forEach(v => o.push(`<text x="0" y="${y(v) + 4}">${v}</text><line x1="${AX}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="#262626"/>`));
  books.forEach(([b, , col]) => {
    const h = H[b];
    let d = `M${x(h[0][0])} ${y(h[0][1])}`;
    h.slice(1).forEach(pt => { d += ` H${x(pt[0])} V${y(pt[1])}`; });
    d += ` H${AX + (W - AX - 6)}`;
    o.push(`<path d="${d}" fill="none" stroke="${col}" stroke-width="2"/>`);
    h.forEach((pt, i) => { if (!i || pt[1] !== h[i - 1][1]) o.push(`<circle cx="${x(pt[0])}" cy="${y(pt[1])}" r="2.6" fill="${col}"/>`); });
  });
  o.push(`<text x="${AX}" y="${Hh - 1}">${esc(mt(new Date(t0).toISOString(), true))}</text><text x="${W}" y="${Hh - 1}" text-anchor="end">now</text></svg>`);
  const sum = books.map(([b, name, col]) => {
    const h = H[b], a = h[0], z = h[h.length - 1], lines = h.filter((pt, i) => !i || pt[1] !== h[i - 1][1]).length - 1;
    return `<div class="hl"><i style="background:${col}"></i><b>${name}</b><span class="num">${a[1]} ${american(a[2])} → ${z[1]} ${american(z[2])}</span></div>`;
  }).join("");
  return o.join("") + sum;
}
// a bar's <title> only shows on hover, so a tap pins its game above the bar (tap it again, or the chart, to clear)
// a game's box score (docs/box/{gid}.json, nba_boxscore), opened from a chart bar: the team he played for first, his
// row and the prop's stat columns marked; the name column stays put while the stats scroll sideways
const BXC = ["MIN", "PTS", "REB", "AST", "FG", "3PT", "FT", "STL", "BLK", "TO", "PF", "+/-"];
const BX_HI = {points: ["PTS"], rebounds: ["REB"], assists: ["AST"], threes: ["3PT"], pra: ["PTS", "REB", "AST"],
               pts_reb: ["PTS", "REB"], pts_ast: ["PTS", "AST"], reb_ast: ["REB", "AST"], double_double: ["PTS", "REB", "AST", "STL", "BLK"]};
// a player row [pid, name, starter, min, pts, reb, ast, fgm, fga, fg3m, fg3a, ftm, fta, stl, blk, tov, pf, pm]; a team's
// tot [pts, reb, ast, fgm, fga, fg3m, fg3a, ftm, fta, stl, blk, tov, pf]
const bxRow = r => [r[3], r[4], r[5], r[6], r[7] + "-" + r[8], r[9] + "-" + r[10], r[11] + "-" + r[12], r[13], r[14], r[15], r[16], (r[17] > 0 ? "+" : "") + r[17]];
const bxTot = t => ["", t[0], t[1], t[2], t[3] + "-" + t[4], t[5] + "-" + t[6], t[7] + "-" + t[8], t[9], t[10], t[11], t[12], ""];
function bxTable(t, p) {
  if (SPORT === "nfl") return nflBxTable(t, p);
  if (SPORT === "nhl") return nhlBxTable(t, p);
  const hi = BX_HI[p.market] || [], td = (v, i) => `<td${hi.indexOf(BXC[i]) >= 0 ? ' class="hi"' : ""}>${v}</td>`;
  const row = r => `<tr data-vp="${r[0]}"${r[0] === p.pid ? ' class="me"' : ""}><td>${esc(nameOf(r[1]))}</td>${bxRow(r).map(td).join("")}</tr>`;
  const st = t.players.filter(r => r[2]), bn = t.players.filter(r => !r[2]);
  return `<div class="bxw"><table class="bx"><thead><tr><th>${st.length ? "STARTERS" : "PLAYER"}</th>${BXC.map((c, i) => `<th${hi.indexOf(c) >= 0 ? ' class="hi"' : ""}>${c}</th>`).join("")}</tr></thead>
    <tbody>${st.map(row).join("")}${bn.length ? `<tr class="bxd"><td colspan="${BXC.length + 1}">BENCH</td></tr>${bn.map(row).join("")}` : ""}
    <tr class="tot"><td>Team</td>${bxTot(t.tot).map(td).join("")}</tr></tbody></table></div>
    ${t.dnp.length ? `<div class="bxn"><b>DNP</b>${t.dnp.map(([nm, why]) => esc(nameOf(nm)) + (why !== "DNP" ? ` <small>(${esc(injReason(why))})</small>` : "")).join(", ")}</div>` : ""}`;
}
// box scores are fetched once and kept: a finger landing on a bar starts its fetch, and the bars on screen are
// fetched while the page is idle, so a tap usually finds the box already here
const BOXC = new Map();
function boxGet(gid) {
  if (!BOXC.has(gid)) BOXC.set(gid, getf(`${SPORT === "nfl" ? "nflbox" : SPORT === "nhl" ? "nhlbox" : "box"}/${encodeURIComponent(gid)}.json`)
    .then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .catch(e => { BOXC.delete(gid); throw e; }));
  return BOXC.get(gid);
}
let BOX_WARM = 0;
function boxWarm(logs) {
  clearTimeout(BOX_WARM);
  BOX_WARM = setTimeout(() => logs.slice(-12).reverse().forEach((l, i) => setTimeout(() => boxGet(l.gid).catch(() => {}), i * 60)), 900);
}
function boxHtml(b, cur, p) {
  const [a, h] = b.teams;
  const d = iso(b.date + "T12:00:00Z").toLocaleDateString("en-US", {weekday: "short", month: "numeric", day: "numeric", timeZone: "UTC"});
  return `<div class="bxh">${logo(a.tri, "")}<b>${esc(a.tri)}</b><span class="num${a.pts > h.pts ? "" : " lo"}">${a.pts}</span><i>–</i><span class="num${h.pts > a.pts ? "" : " lo"}">${h.pts}</span><b>${esc(h.tri)}</b>${logo(h.tri, "")}</div>
    <div class="bxs">${esc(d)} · ${esc(b.status)}</div>
    <div class="seg" role="group" aria-label="Team"><span class="pill2"></span>${b.teams.map(t => `<button data-bt="${esc(t.tri)}" aria-pressed="${t.tri === cur}">${logo(t.tri, "")}${esc(t.tri)}</button>`).join("")}</div>
    <div id="bxt">${bxTable(b.teams.find(t => t.tri === cur), p)}</div>`;
}
// The sheet rises once, at its full height, with the box in it: when the box is not here within 140 ms it rises with a
// skeleton of the same shape and the box fades in over it, so nothing changes size while it moves
function boxSheet(gid, team, p) {
  const pr = boxGet(gid), wait = new Promise(r => setTimeout(r, 140, null));
  const frame = body => `<h2 id="sht">Box Score</h2><div class="bxb">${body}</div><div class="acts stk"><button class="btn pri" id="bx-ok">Done</button></div>`;
  const bind = (s, b) => {
    $("#bx-ok", s).onclick = closeSheet;
    if (!b) return;
    let cur = b.teams.some(t => t.tri === team) ? team : b.teams[1].tri;
    const seg = $(".seg", s);
    slide(seg, true);
    $$("[data-bt]", s).forEach(btn => btn.onclick = () => {
      if (cur === btn.dataset.bt) return;
      cur = btn.dataset.bt; press("[data-bt]", x => x === btn, s); slide(seg);
      const t = $("#bxt", s);
      t.innerHTML = bxTable(b.teams.find(x => x.tri === cur), p);
      if (!REDUCED) t.animate([{opacity: .35}, {opacity: 1}], {duration: 200, easing: "ease-out"});
    });
  };
  const missing = '<div class="empty"><b>Box score not available yet</b></div>';
  const cur0 = b => b.teams.some(t => t.tri === team) ? team : b.teams[1].tri, n0 = SHEET_N, at = CUR, mu = MUP;
  Promise.race([pr, wait]).then(b => {
    if (SHEET_N !== n0 || CUR !== at || MUP !== mu) return;
    if (b) { openSheet(frame(boxHtml(b, cur0(b), p)), s => { s.dataset.kind = "box"; bind(s, b); }); return; }    // its .seg placed before the pill is measured
    openSheet(frame('<div class="bxsk"><i></i><i></i><i></i>' + "<b></b>".repeat(12) + "</div>"), s => bind(s, null));
    const s = $("#sheet"), n = SHEET_N;
    s.dataset.kind = "box";
    const put = html => {
      if (SHEET_N !== n || s.hidden) return null;
      const box = $(".bxb", s);
      box.innerHTML = html;
      if (!REDUCED) box.animate([{opacity: 0}, {opacity: 1}], {duration: 220, easing: "ease-out"});
      return box;
    };
    pr.then(b2 => { if (put(boxHtml(b2, cur0(b2), p))) bind(s, b2); }, () => put(missing));
  }, () => openSheet(frame(missing), s => bind(s, null)));
}
// The page is built once per prop (header, tabs, hero, availability) and its live parts — cells, chart, window capsule,
// chips, books, game log — are redrawn in place on every change, so the photo never reloads and the scroll never jumps.
let PX = null;
function renderProp(mode) {
  const p = propFor(CUR), pg = $("#pg");
  if (!p) { PX = null; pg.innerHTML = `<div class="ph"><button class="cb bk" aria-label="Back">${ICON.back}</button></div><div class="empty"><b>No longer posted</b></div>`; $("#pg .bk").onclick = () => history.back(); return; }
  const g = gameOf(p.gid), logs = logsOf(p), c = p.ctx || {};
  const team = TEAMS[p.team] || [p.team || "", "#333"];
  const without = (D.absences[g.date + "|" + p.team] || []).map(a => ({key: String(a.pid), name: a.name || "teammate", played: a.played, since: a.since, team: p.team, status: a.status, fresh: a.fresh}));
  const mkts = p.v ? TAB_ORDER : TAB_ORDER.filter(m => D.props.some(x => x.gid === p.gid && x.pid === p.pid && x.market === m));
  const fav = favs().indexOf(p.pid) >= 0;
  // the games window: this season, head to head, the last 5 / 10 / 20, and last season at the end (every game before this
  // season: the logs hold two seasons)
  const wins = [["season", D.season.slice(0, 4)], ["h2h", "H2H"], ["l5", "L5"], ["l10", "L10"], ["l20", "L20"], ["last", String(+D.season.slice(0, 4) - 1)]];
  // availability
  const rpE = p.v && (((D.inj_report || {})[g.date + "|" + p.team] || {}).players || []).find(e => e.pid === p.pid);
  const inj = D.injuries[g.date + "|" + p.pid] || (rpE ? {official: {status: rpE.status, reason: rpE.reason}, listed_team: true} : {}), rep = D.sources.report[g.date];
  const prac = SPORT === "nfl" && inj.official && inj.official.practice ? `<div class="kv"><span>Practice</span><b>${esc(practice(inj.official.practice))}</b></div>` : "";
  const arows = [`<div class="kv"><span>Injury report${rep ? ` <small>${mt((inj.official || {}).published || rep.published, true)}</small>` : ""}</span><b>${inj.official ? esc(inj.official.status) + (inj.official.reason ? " · " + esc(inj.official.reason.replace("Injury/Illness - ", "")) : "") : rep ? (inj.listed_team ? "Not listed" : "Team not listed yet") : "Not out yet"}</b></div>`];
  if (prac) arows.push(prac);
  if (SPORT === "nfl") arows.push(nflDepthRow(p));
  if (SPORT === "nhl") arows.push(nhlDepthRow(p));
  (inj.news || []).forEach(n => arows.push(`<div class="kv nws"><span>News · ${esc(n.source)} <small>${mt(n.detected)}</small></span><p>${esc(n.headline || n.status || "")}</p></div>`));
  if (without.length) arows.push(`<div class="kv"><span>Teammates out</span><b>${without.map(w => esc(w.name) + (w.status === "Out" ? "" : " (" + esc(w.status) + ")")).join(", ")}</b></div>`);
  const rel = (D.related[p.id] || []).map(r => {
    const o = D.props.find(x => x.id === r.id); if (!o) return "";
    return `<button class="rc" data-rel="${esc(o.id)}"><div class="nm">${esc(o.player.split(" ").slice(-1)[0])} ${esc(short(o.market))}</div><div class="sub">${o.main === null ? "alt lines" : "O/U " + o.main}</div></button>`;
  }).join("");
  const live = p.live && g.state !== "pregame" ? `<div class="box0" style="margin:12px 15.3px 0" role="status"><div class="live"><span class="tg ${g.state === "live" ? "tl" : "tn"}">${g.state === "live" ? "LIVE" : "FINAL"}</span>${p.live.value} ${esc(short(p.market))}${SPORT === "nfl" ? "" : ` in ${p.live.min} min`}</div><div class="note">${esc(g.label || "")}${g.score ? " · " + esc(g.away) + " " + g.score[0] + " – " + esc(g.home) + " " + g.score[1] : ""} · box score ${ago(g.updated)}</div></div>` : "";
  const body = `<div class="ph"><button class="cb bk" aria-label="Back">${ICON.back}</button>
      <div class="ph-t"><b>${esc(p.player)}</b><span>${esc(team[0])}</span></div><span class="sp2"></span>
      ${p.v ? "" : `<button class="cb" id="cmb" aria-label="Add to combo" aria-pressed="${inCombo(p.id)}">${ICON.combo}</button>`}<button class="cb" id="shr" aria-label="Share">${ICON.share}</button><button class="cb${fav ? " fav" : ""}" id="fav" aria-label="Favorite" aria-pressed="${fav}">${ICON.star}</button></div>
    <nav class="mt" aria-label="Markets"><div class="mt-in" id="pml"><span class="pill2"></span>${mkts.map(m => `<button data-mk="${m}" aria-pressed="${m === p.market}">${TAB[m]}</button>`).join("")}</div></nav>
    <div class="hro"><div class="hro-l"><h2>${esc(p.player)}</h2><div class="hro-s">${esc(team[0])}</div><div class="hro-s">${esc((SPORT === "nba" && VS_GRP.some(x => x[0] === c.group) ? POSN[c.group] : POSN[c.pos]) || c.pos || "")}</div>
      <div class="tlg" style="background:${team[1]}">${logo(p.team, "")}</div></div>
      <img class="hro-i" alt="" decoding="async" src="${heroSrc(p.pid)}" onerror="this.style.visibility='hidden'"></div>
    <div class="sg2" id="pcells"></div>
    ${live}
    <div class="c2w" id="chw"></div>
    <div class="wrow"><div class="wcap" id="wcap" role="group" aria-label="Games window"><span class="pill2"></span>${wins.map(([k, lab]) => `<button class="wc" data-win="${k}"><i>${lab}</i><b></b></button>`).join("")}</div><button class="cb fb" id="pf" aria-label="All filters">${ICON.menu}</button></div>
    ${SPORT === "nba" ? `<div class="qrow"><div class="wcap qcap" id="qcap" role="group" aria-label="Quarter"><span class="pill2"></span>${QTRS.map(([q, lab]) => `<button class="wc" data-q="${q}" aria-label="${q ? ord(q) + " quarter" : "Full game"}" aria-pressed="${(DT.q || 0) === q}"><i>${lab}</i></button>`).join("")}</div></div>` : ""}
    <div class="sr" id="psr" role="status"></div>
    <div class="cf" id="pcf"></div>
    ${trendCard(p)}
    <div class="sec2" id="pgs"></div>
    <div class="sec2" id="psc"></div>
    <div class="sec2" id="pproj"></div>
    <div class="bkt" id="pbk"></div>
    <div id="pstat"></div>
    <div class="sec2" id="plog"></div>
    <div class="end"></div>`;
  // another stat of the same player, or a refresh: the page stays and only what differs changes
  const kept = mode !== "open" && !!PX && PX.p.pid === p.pid && !!$("#pml", pg);
  if (kept) morph(pg, body); else pg.innerHTML = body;
  slide($("#pml"), !kept); afterWrites(() => railTo($("#pml"), kept));
  const stat = `<div class="sec2"><h3>Availability</h3><div class="box0">${arows.join("")}</div></div>
    ${rel ? `<div class="sec2"><h3>Related Props</h3><div class="rel" style="margin:0;padding:0">${rel}</div></div>` : ""}
    ${p.flag ? `<div class="sec2"><h3>Engine</h3><div class="box0"><span class="tg tf" style="margin:0 6px 0 0">SHADOW · NOT A BET</span>${esc(p.flag.tier)} at ${p.flag.line} · ${p.flag.card === 1 ? "on the card" : "logged only" + (p.flag.why ? " (" + esc(p.flag.why.toLowerCase()) + ")" : "")}</div></div>` : ""}
    ${flagsOf(p.id).length ? `<div class="sec2"><h3>Flags</h3><div class="box0"><span class="tg tf" style="margin:0 0 4px">SHADOW · NOT A BET</span>${flagsOf(p.id).map(f =>
      `<div class="kv shr"><span>🔵 UNDER<small>${esc(flagInfo(f))}${f.at ? " · " + esc(flagWhen(f.at)) : ""}</small></span><b>Under ${f.line} · ${f.price ? american(f.price) : "–"}</b></div>`).join("")}</div></div>` : ""}`;
  clearTimeout(PX && PX.lazy);
  if (DT.q && !QD.get(p.pid)) { DT.line = DT.qFrom === null ? DT.line : DT.qFrom; Object.assign(DT, {q: null, qFrom: null}); }
  PX = {p: p, g: g, full: logs, logs: DT.q ? quarterLogs(logs, QD.get(p.pid), DT.q) : logs, c: c, without: without, wins: wins, stat: stat, statDone: false};
  $("#pg .bk").onclick = () => history.back();
  const ph = $(".ph", pg); pg.onscroll = () => ph.classList.toggle("tt", pg.scrollTop > 150); if (kept) pg.onscroll();
  ph.onclick = e => { if (!e.target.closest("button")) pg.scrollTo({top: 0, behavior: REDUCED ? "auto" : "smooth"}); };
  $("#fav", pg).onclick = () => { toggleFav(p.pid); const f = $("#fav", pg), on = favs().indexOf(p.pid) >= 0; f.classList.toggle("fav", on); f.setAttribute("aria-pressed", on); f.classList.remove("pop"); void f.offsetWidth; f.classList.add("pop"); if (ST.watch && ST.view !== "injuries") renderList(); };
  const cmb = $("#cmb", pg);
  if (cmb) cmb.onclick = () => { const on = comboToggle(p); if (on === null) return; cmb.setAttribute("aria-pressed", on); toast(on ? `Added to combo · ${comboLegs().length}` : "Removed from combo"); };
  $("#shr", pg).onclick = () => {
    const url = location.href, title = `${p.player} ${NAME[p.market]} ${DT.line}`;
    if (navigator.share) navigator.share({title: title, url: url}).catch(() => {});
    else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => toast("Link copied"));
  };
  $$("[data-mk]", pg).forEach(b => b.onclick = () => { const id = (p.v ? "v" : p.gid) + "|" + p.pid + "|" + b.dataset.mk; if (id !== p.id) { openProp(id, false); history.replaceState({p: id}, "", hashState()); } });
  $$("[data-win]", pg).forEach(b => b.onclick = () => { if (DT.win === b.dataset.win || b.disabled) return; DT.win = b.dataset.win; updateProp(); });
  $("#pf", pg).onclick = () => playerFilters(p, PX.logs, without);
  $$("[data-q]", pg).forEach(b => b.onclick = () => quarterTo(+b.dataset.q || null));
  const qc = $("#qcap", pg); if (qc) qc.onpointerdown = () => { quarterLoad(p.pid); };
  const cw = $("#chw");
  cw.onclick = e => { const gb = e.target.closest("g.br"); if (gb) boxSheet(gb.dataset.gid, gb.dataset.tm, p); };
  cw.onpointerdown = e => { const gb = e.target.closest("g.br"); if (gb) boxGet(gb.dataset.gid).catch(() => {}); };
  updateProp(mode || true);
  paceLoad();
}
// ── the quarter filter (Full · 1Q · 2Q · 3Q · 4Q): the page's logs become that quarter's (quarterLogs, docs/quarters,
// nba_quarters): the chart, the hit rates, the cards and the game log. The line starts at about a quarter of the game's
// (quarterLine) and goes back when Full is picked; the range filters are cleared both ways (their units change). The
// books, alt lines and the projection are the full game's, so a quarter hides them ──
const QTRS = [[0, "Full"], [1, "1Q"], [2, "2Q"], [3, "3Q"], [4, "4Q"]];
const QD = new Map(), QP = new Map();                     // pid -> his quarter file; the fetches, every 10 minutes
let Q_N = 0;
function quarterLoad(pid) {
  const t = Math.floor(Date.now() / 600000), k = pid + "|" + t;
  if (!QP.has(k)) QP.set(k, getf(`quarters/${pid}.json?t=${t}`).then(r => r.ok ? r.json() : null).catch(() => null)
    .then(d => { if (d && d.games) QD.set(pid, d); return QD.get(pid) || null; }));
  return QP.get(k);
}
function quarterTo(q) {
  if (!PX || (DT.q || null) === q) return;
  const p = PX.p, tok = ++Q_N;
  if (q && !QD.get(p.pid)) {
    busy(true);
    quarterLoad(p.pid).then(d => {
      busy(false);
      if (tok !== Q_N || !PX || PX.p !== p) return;
      if (d && quarterLogs(PX.full, d, q).length) quarterTo(q);
      else toast("No quarter stats for him yet");
    });
    return;
  }
  const was = DT.q;
  if (!was && q) { DT.qFrom = DT.line; DT.line = quarterLine(DT.line); }
  if (was && !q) { if (DT.qFrom !== null) DT.line = DT.qFrom; DT.qFrom = null; }
  if (!was !== !q) { const keep = o => Object.fromEntries(Object.entries(o).filter(([k]) => isRk(k)));   // the opponent's ranks mean the same in a quarter
    Object.assign(DT, {ranges: keep(DT.ranges), open: keep(DT.open), ovs: []}); }
  DT.q = q;
  PX.logs = q ? quarterLogs(PX.full, QD.get(p.pid), q) : PX.full;
  updateProp();
}
// teammates on his team now, most minutes first: [{key, pid, name, since, played, mpg, gp, team}] (D.mates,
// nba_research.team_mates), then any teammate out tonight the roster list lacks (D.absences)
function matesAll(p, without) {
  const T = (D.mates || {})[p.team];
  if (T && !T.list) T.list = T.mates.map(m => ({key: String(m.pid), pid: m.pid, name: m.name, since: m.since, mpg: m.mpg, gp: m.gp,
    team: p.team, played: T.gids.filter((g, i) => m.on[i] === "1")}));
  const ms = (T ? T.list : []).filter(m => m.pid !== p.pid);
  return ms.concat(without.filter(a => !ms.some(m => m.key === a.key)));
}
// every team's DvP (k "dvp": at his position and the prop's stat) or pace rank, this season and last: {cur, prev: {team:
// rank}, n, r: tonight's opponent's}; null where there is none. The NBA's pace ranks come in the payload (ranks[date].pace),
// or from docs/nba_pace.json while the payload has none
let PACE = null;
const paceLoad = () => SPORT !== "nba" || PACE || Object.keys(D.ranks || {}).some(d => D.ranks[d].pace) ? null
  : PACE = getf("nba_pace.json?t=" + Math.floor(Date.now() / 3600000)).then(r => r.ok ? r.json() : null).catch(() => null)
    .then(j => { PACE = {then: 1, j: j}; if (j && PX && CUR && SPORT === "nba") updateProp(); });
function rankOf(p, k) {
  const c = p.ctx || {}, R = D.ranks || {}, prevS = (+D.season.slice(0, 4) - 1) + "-" + D.season.slice(2, 4);
  const now = R[(gameOf(p.gid) || {}).date] || R[(D.dates || [])[0]] || {}, was = R[prevS] || {};
  const at = (t, s) => k === "dvp" ? ((t.dvp || {})[c.group] || {})[p.market] : t.pace || (SPORT === "nba" && PACE && PACE.j && PACE.j[s]);
  const cur = at(now, D.season), n = cur ? Object.keys(cur).length : 0;
  return n < 2 ? null : {cur: cur, prev: at(was, prevS), n: n, r: k === "dvp" ? c.dvp_rank : c.pace_rank};
}
// a range slider's ends: the ranks 1 to the number of teams, else the least and most of the stat in his logs
const rangeEnds = (p, logs, k) => { if (!isRk(k)) return bounds(logs, k); const R = rankOf(p, k); return R ? [1, R.n] : null; };
const endLabs = (k, b) => { const x = RK_RANGES.find(r => r[0] === k); return `<span>${b[0]}${x ? ` <small>${x[3]}</small>` : ""}</span><span>${x ? `<small>${x[4]}</small> ` : ""}${b[1]}</span>`; };
// the teammates out tonight who matter: starters, and bench players of 20+ minutes a game (NFL: 40%+ of the snaps), the most
// minutes first (D.absences: the NBA's 20+ minute players over two seasons). Only ones with games for the team to compare
function keyOut(p, g, ms, without, logs) {
  const rep = ((D.inj_report || {})[g.date + "|" + p.team] || {}).players || [], big = SPORT === "nfl" ? 40 : SPORT === "nhl" ? 14 : 20;
  const of = m => rep.find(e => e.pid === +m.key), 
    old = m => logs.some(l => seasonOf(l.date) === D.season && m.played.indexOf(l.gid) >= 0) ? 0 : 1;   // no game beside him this season (his chip changes nothing there): last
  return ms.filter(m => { const e = of(m), a = without.find(w => w.key === m.key);
    return (e && (e.status === "Out" || e.status === "Doubtful") && (e.starter || e.mpg >= big)) || (a && SPORT === "nba"); })
    .sort((a, b) => old(a) - old(b) || ((of(b) || b).mpg || 0) - ((of(a) || a).mpg || 0));
}
// the chart's filters from DT; dr overrides keys (a sheet's draft). with / without: {teammate key: true}
function chartF(p, g, c, without, dr) {
  const x = Object.assign({}, DT, dr || {});
  const prevS = (+D.season.slice(0, 4) - 1) + "-" + D.season.slice(2, 4);
  const rkCur = (D.ranks || {})[g.date] || {}, rkPrev = (D.ranks || {})[prevS] || {};
  const defT = tierOf(c.def_rank, c.teams);
  const oppSets = [];
  RK_RANGES.forEach(([k]) => { const r = x.ranges[k], R = r && rankOf(p, k); if (!R) return;      // the opponent's rank that season is in the range
    const s = {}, within = t => Object.keys(t || {}).filter(o => t[o] >= r[0] && t[o] <= r[1]);
    s[D.season] = within(R.cur); s[prevS] = within(R.prev); oppSets.push(s); });
  if (x.def && defT) { const s = {}; s[D.season] = oppSet(rkCur.def, defT, rkCur.teams);
    if (rkPrev.def && rkPrev.teams) s[prevS] = oppSet(rkPrev.def, defT, rkPrev.teams); oppSets.push(s); }
  const ms = matesAll(p, without), ranges = {};
  Object.keys(x.ranges).forEach(k => { if (!isRk(k) && forMarket(k, p.market)) ranges[k] = x.ranges[k]; });   // potential assists: kept, off on points
  return {home: x.home, starter: x.starter, blow: x.blow, fav: x.fav, wind: x.wind, wx: D.wx || null, result: x.result, rest: x.rest, ranges: ranges, oppSets: oppSets,
          cup: x.cup && D.cup ? D.cup : null, with: ms.filter(m => x.with[m.key]), without: ms.filter(m => x.without[m.key])};
}
// the NBA Cup filter: shown for a player with a Cup game in his logs (D.cup: {gid: group or round}, NBA only)
const hasCup = logs => !!D.cup && logs.some(l => D.cup[l.gid]);
// his Cup games are few and span two seasons, so turning the filter on widens a window that would hide some of them to
// L20 (every Cup game he has), and turning it off puts that window back: the window ({win, cupWin}) after the filter
// goes from was to now. A sheet counts its games with it, so its Show button says what the chart will show
function cupWin(was, now) {
  const w = {win: DT.win, cupWin: DT.cupWin};
  if (!PX || !was === !now) return w;
  if (now) {
    const all = filterLogs(PX.logs, {cup: D.cup});
    return windowed(all, DT.win, D.season, PX.p.opp).length < all.length ? {win: "l20", cupWin: DT.win} : w;
  }
  return DT.cupWin ? {win: DT.win === "l20" ? DT.cupWin : DT.win, cupWin: null} : w;
}
const cupWindow = was => Object.assign(DT, cupWin(was, DT.cup));
function updateProp(mode) {
  if (!PX) return;
  const first = !!mode && mode !== "rest", opening = mode === "open", rest = mode === "rest";
  const {p, g, logs, c, without, wins} = PX, pg = $("#pg"), line = DT.line, side = ST.side;
  const cw = $("#chw"), sl = first ? 0 : cw.scrollLeft, atEnd = first || sl + cw.clientWidth >= cw.scrollWidth - 4;   // reads, before any write
  const fl = $$("#pcf .fcs").map(x => x.scrollLeft), fh = first ? 0 : $("#pcf").offsetHeight;
  const f = chartF(p, g, c, without);
  const base = filterLogs(logs, f);
  const win = windowed(base, DT.win, D.season, p.opp);
  const s = hitSummary(win.map(l => statValue(l, p.market)), line);
  const rate = sideRate(s, side);
  const winLab = (wins.find(w => w[0] === DT.win) || ["", "L10"])[1];
  const tri = up => `<span class="tri ${up ? "up" : "dn"}">${up ? "▲" : "▼"}</span>`;
  const fs = chanceSide(p, line, side), hr = hbox({n: s.n, rate: rate}, fs);
  const gr = grade(p, side);
  const opp = g.state === "none" ? "No game" : `<span class="vs">${p.home ? "vs" : "@"}</span>${esc(p.opp || "")}\u200a·\u200a${g.state === "pregame" ? mt(g.tip).replace(" ", "") : esc(g.state === "live" ? "LIVE" : g.state === "final" ? "Final" : g.label || "")}`;
  const ovOn = k => forMarket(k, p.market) && !!(DT.open[k] || DT.ranges[k]);
  const ov = DT.ovs.slice().reverse().find(ovOn) || Object.keys(OVL).find(ovOn) || null;
  // cells
  if (!rest) morph($("#pcells"), `<div class="lnr"><button class="lstp" data-lst="-1" aria-label="Lower the line">−</button>
      <button id="lnb" aria-haspopup="dialog" aria-label="Line ${line}, all lines">${side === "under" ? "Under" : "Over"} <b>${line}</b> ${esc(NAME[p.market])}${ICON.down}</button>
      <button class="lstp" data-lst="1" aria-label="Raise the line">+</button></div>
    <div class="stm"><div class="cells">
      <div><i>${esc(winLab)}${DT.q ? " " + DT.q + "Q" : ""} AVG</i><b>${s.avg === null ? "–" : tri(s.avg > line) + r1(s.avg)}</b></div>
      <div><i>HIT RATE</i><b class="${hr.c === "sm" ? "sm" : ""}">${hr.c === "up" ? tri(true) : hr.c === "dn" ? tri(false) : ""}${hr.t}</b></div>
      <button id="psb"><i>POS RANK</i><b>${c.pos_rank ? ord(c.pos_rank) : "–"}<span class="cv">›</span></b></button>
      <div><i>OPPONENT</i><b>${opp}</b></div></div>
    <button class="muc" id="mub" aria-label="Matchup${gr ? ": " + esc(gr.w) + ", " + ord(gr.r) + " of " + gr.n : ""}">${muWheel(gr)}<span>MATCHUP<span class="cv">›</span></span></button></div>`);
  // chart
  if (!rest) {
  // the same games again (a line, a stat, an overlay): the bars and the line move to their new places; other games grow in
  const games = win.map(l => l.gid).join(), again = !!win.length && cw.dataset.g === games && !!$("svg", cw);
  if (again) morph(cw, chart2(win, p.market, line, ov, false)); else cw.innerHTML = chart2(win, p.market, line, ov, !first);
  cw.dataset.g = games;
  afterWrites(() => { cw.scrollLeft = atEnd ? cw.scrollWidth : sl; });
  boxWarm(win);
  // window capsule
  wins.forEach(([k]) => {
    const w = windowed(base, k, D.season, p.opp), ss = hitSummary(w.map(l => statValue(l, p.market)), line), r = sideRate(ss, side);
    const b = $(`[data-win="${k}"]`, pg), v = $("b", b), h = hbox({n: ss.n, rate: r}, fs);
    b.setAttribute("aria-pressed", k === DT.win); b.disabled = !w.length;
    v.textContent = h.t; v.className = h.c;
  });
  slide($("#wcap"), first);
  $$("[data-q]", pg).forEach(b => b.setAttribute("aria-pressed", (DT.q || 0) === +b.dataset.q));
  slide($("#qcap"), first);
  $("#psr").textContent = `${DT.q ? ord(DT.q) + " quarter · " : ""}${side === "under" ? "Under" : "Over"} ${line}: ${rate === null ? "no games" : Math.round(rate * 100) + "% of " + s.n + (s.n === 1 ? " game" : " games")}.${ov ? " White boxes = " + OVL[ov] + "." : ""}`;
  }
  // chart filters in three scrolling rows: the adjustable ones (a tap opens a slider), the on / off ones, then the teammates:
  // the With / Without button, a W/O chip for every regular out tonight (keyOut), and the ones set in its sheet
  const on = (k, v) => DT[k] === v;
  const chip = (attrs, lab, active) => `<button class="fc${active ? " on" : ""}" ${attrs} aria-pressed="${!!active}">${lab}</button>`;
  const rangeOn = k => !!DT.ranges[k];
  const rchips = [], chips = [], mchips = [];
  const rchip = k => { if (!forMarket(k, p.market)) return; const b = bounds(logs, k), abbr = RANGES.find(r => r[0] === k)[2]; if (b && b[0] !== b[1]) rchips.push(chip(`data-r="${k}"`, `${OVL[k] ? ICON.bars : ICON.pm}${abbr}`, rangeOn(k) || DT.open[k])); };
  const tchip = (k, v, lab) => chips.push(chip(`data-k="${k}" data-v="${v}"`, lab, on(k, v)));
  const kchip = k => { const R = rankOf(p, k), abbr = RK_RANGES.find(r => r[0] === k)[2]; if (R) rchips.push(chip(`data-r="${k}"`, `${ICON.pm}${abbr}${R.r ? ` <em class="${rankCls(k === "pace" ? R.n + 1 - R.r : R.r, R.n, side)}">${ord(R.r)}</em>` : ""}`, rangeOn(k) || DT.open[k])); };
  rangeOrder().forEach(k => isRk(k) ? kchip(k) : rchip(k));
  if (hasCup(logs)) chips.push(chip('data-k="cup" data-v="true"', `${ICON.cup}NBA Cup`, on("cup", true)));   // his NBA Cup games only
  if (logs.some(l => l.starter === 1)) tchip("starter", true, "Starter");     // only the games he started
  if (logs.some(l => Math.abs(l.margin) >= 15)) tchip("blow", "b", "Blowouts"); // only games decided by 15+
  if (c.def_rank) chips.push(chip('data-t="def"', `Def Rank <em class="${rankCls(c.def_rank, c.teams, side)}">${ord(c.def_rank)}</em>`, DT.def));
  tchip("home", true, "Home"); tchip("home", false, "Away");
  tchip("result", "W", "Win"); tchip("result", "L", "Loss");
  if (SPORT === "nfl" && logs.some(l => l.spr !== null && l.spr !== undefined && l.spr !== 0)) { tchip("fav", "f", "Favored"); tchip("fav", "d", "Underdog"); }
  if (SPORT === "nfl" && D.wx && logs.some(l => D.wx[l.gid])) { tchip("wind", "w", "Windy"); tchip("wind", "c", "Not windy"); }
  if (SPORT === "nfl") { if (logs.some(l => l.rest !== null && l.rest <= 4)) tchip("rest", "short", "Short wk"); if (logs.some(l => l.rest >= 10)) tchip("rest", "bye", "Off bye"); }
  else tchip("rest", "b2b", "B2B");
  const ms = matesAll(p, without), outs = keyOut(p, g, ms, without, logs), auto = k => outs.some(m => m.key === k);
  if (ms.length) mchips.push(chip('id="mts" aria-haspopup="dialog"', `${ICON.people}With / Without`, false));
  outs.forEach(m => mchips.push(chip(`data-wo="${m.key}"`, "W/O " + esc(lastName(m.name)), DT.without[m.key])));
  // the With / Without filters set in the teammates sheet show as chips that are on (a tap clears one)
  ms.filter(m => DT.with[m.key]).forEach(m => mchips.push(chip(`data-mw="${m.key}"`, "With " + esc(lastName(m.name)), true)));
  ms.filter(m => DT.without[m.key] && !auto(m.key)).forEach(m => mchips.push(chip(`data-mo="${m.key}"`, "W/O " + esc(lastName(m.name)), true)));
  const panels = allRanges().filter(([k]) => (DT.open[k] || rangeOn(k)) && forMarket(k, p.market)).map(([k, lab]) => {
    const b = rangeEnds(p, logs, k); if (!b || b[0] === b[1]) return "";
    const cur = DT.ranges[k] || b;
    return `<div class="rp${DT.fresh === k ? " in" : ""}" data-rk="${k}" data-lo="${b[0]}" data-hi="${b[1]}"><div class="rp-h"><span>${allRanges().find(r => r[0] === k)[2]}</span><b class="rv"${DT.ranges[k] ? "" : " hidden"}>${cur[0]} – ${cur[1]}</b></div>
      <div class="dual2"><div class="fil"></div>${thumbs(lab, b)}</div>
      <div class="rp-b">${endLabs(k, b)}</div></div>`;
  }).join("");
  DT.fresh = null;
  const anyF = DT.def || DT.home !== null || DT.starter !== null || DT.blow !== null || DT.fav !== null || DT.wind !== null || DT.result !== null || DT.rest !== null || !!DT.cup ||
    Object.keys(DT.ranges).some(k => forMarket(k, p.market)) || Object.keys(DT.without).some(k => DT.without[k]) ||
    Object.keys(DT.with).some(k => DT.with[k]) || Object.keys(DT.open).some(k => DT.open[k] && forMarket(k, p.market));
  if (!rest) {
    const cf = `<div class="cf-h"><h3>Chart Filters</h3><button class="ca" id="clr"${anyF ? "" : " hidden"}>Clear All</button></div>
      ${rchips.length ? `<div class="fcs">${rchips.join("")}</div>` : ""}<div class="fcs${rchips.length ? " fcw" : ""}">${chips.join("")}</div>${mchips.length ? `<div class="fcs fcw">${mchips.join("")}</div>` : ""}${panels}`;
    if (first) morph($("#pcf"), cf); else resize($("#pcf"), () => morph($("#pcf"), cf), fh);
    const fx = $$("#pcf .fcs"); afterWrites(() => fx.forEach((x, i) => { x.scrollLeft = fl[i] || 0; })); }   // each row keeps its place when a chip re-renders it
  // below the fold: drawn once the page has slid in (opening), so the tap's frame holds only what shows
  if (!opening) { $("#pgs").innerHTML = gameScript(p, g, logs, line, side); $("#psc").innerHTML = schedCard(p, g, logs, line, side); if (SPORT === "nba") refsRow(p, g); }
  if (opening) { PX.lazy = setTimeout(() => idle(() => { if (PX && PX.p === p) updateProp("rest"); }), 500); bindLive(p, logs, without); return; }
  if (!PX.statDone) { $("#pstat").innerHTML = PX.stat; PX.statDone = true; $$("[data-rel]", pg).forEach(b => b.onclick = () => openProp(b.dataset.rel)); }
  if (p.v) { $("#pproj").innerHTML = ""; $("#pbk").innerHTML = ""; }      // a player page: no line posted, no books
  else if (DT.q) { $("#pproj").innerHTML = ""; $("#pbk").innerHTML = `<div class="sec2"><div class="box0 qnt">The books, alt lines and projection are for the full game. Tap <b>Full</b> to see them.</div></div>`; }
  else {
  // books
  const fair = fairAt(p, line);
  const beats = (sd, price) => fair.p !== null && price * (sd === "over" ? fair.p : 1 - fair.p) > 1;
  const bk = [["fd", "FanDuel"], ["dk", "DraftKings"]].map(([b, name]) => {
    const q = p.books[b];
    if (!q) return "";
    const here = rungAt(q, line), r = here || rungAt(q, q.main), l = here ? line : q.main;
    const px = (sd, i) => r && r[i] ? `<button class="${here && beats(sd, r[i]) ? "best" : ""}" data-ps="${sd}" data-pl="${l}" aria-pressed="${!!here && side === sd}" aria-label="${sd === "over" ? "Over" : "Under"} ${l}, ${name} ${american(r[i])}">${american(r[i])}</button>` : '<span class="na">—</span>';
    return `<div class="bkr2${here ? "" : " alt"}"><span>${name}${D.sources.books[b] && D.sources.books[b].stale ? ' <span class="tg tq">STALE</span>' : ""}</span><button class="bl" data-pl="${l}" aria-label="Use line ${l}">${l === null ? "—" : l}</button>${px("over", 1)}${px("under", 2)}</div>`;
  }).join("");
  const fr = fair.p === null ? "" : `<div class="bkr2 fr"><span>Fair</span><span class="bl">${line}</span><span>${american(1 / fair.p)}</span><span>${american(1 / (1 - fair.p))}</span></div>`;
  $("#pproj").innerHTML = SPORT === "nfl" ? nflUsageCard(p, win) : SPORT === "nhl" ? nhlUsageCard(p, win) : projCard(p, line, side);
  morph($("#pbk"), `<div class="bkh"><span>BOOKS</span><button class="lnp" id="lnp" aria-haspopup="dialog" aria-label="Line ${line}">LINE${ICON.down}</button><span>OVER</span><span>UNDER</span></div>${bk}${fr}
    <div class="sec2"><h3>Alt Lines · ${side === "under" ? "Under" : "Over"}</h3>${ladder(p, win, side, line, (wins.find(w => w[0] === DT.win) || ["", "L10"])[1])}</div>
    <div class="sec2"><h3>Line Movement</h3>${histChart(p)}</div>`);
  }
  // game log
  const logRows = win.slice().reverse().map(l => {
    const v = statValue(l, p.market), r = v === null ? "–" : v > line ? '<span class="ov">O</span>' : v < line ? '<span class="un">U</span>' : '<span class="pu">P</span>';
    const lc = logCols(p);
    return `<tr><td>${esc(l.date.slice(5).replace("-", "/"))}</td><td>${l.home ? "" : "@"}${esc(l.opp)}${l.team !== p.team ? " <span style='color:var(--l3)'>(" + esc(l.team) + ")</span>" : ""}</td><td class="r">${lc[0][1](l) ?? "–"}</td><td class="r">${lc[1][1](l) ?? "–"}</td><td class="r"><b>${v === null ? "–" : v}</b></td><td class="r">${r}</td></tr>`;
  }).join("");
  const lg = $("#plog"), wasOpen = !!$("details", lg) && $("details", lg).open;
  lg.innerHTML = `<details class="log"${wasOpen ? " open" : ""}><summary>Game Log${DT.q ? " · " + DT.q + "Q" : ""} · ${win.length}</summary><div class="lmw"><table><thead><tr><th>Date</th><th>Opp</th><th class="r">${logCols(p)[0][0]}</th><th class="r">${logCols(p)[1][0]}</th><th class="r">${esc(short(p.market))}</th><th class="r">${line}</th></tr></thead><tbody>${logRows || '<tr><td colspan="6">No games.</td></tr>'}</tbody></table></div></details>`;
  bindLive(p, logs, without);
}
// game script: tonight's spread (FanDuel) and how he does in lopsided games: a final margin of 15+ against 10 or less
function gameScript(p, g, logs, line, side) {
  if (SPORT === "nfl") return nflGameScript(p, g, logs, line, side);
  if (SPORT === "nhl") return nhlGameScript(p, g, logs, line, side);
  const L = g.lines || {}, sh = L.spread_home;
  if (sh === undefined || sh === null || !p.team) return "";
  const st = l => statValue(l, p.market), avg = xs => xs.length ? r1(xs.reduce((a, b) => a + b, 0) / xs.length) : "–";
  const blow = logs.filter(l => Math.abs(l.margin) >= 15), close = logs.filter(l => l.margin !== null && l.margin !== undefined && Math.abs(l.margin) <= 10);
  const rate = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? Math.round(v.filter(x => side === "under" ? x < line : x > line).length / v.length * 100) + "%" : "–"; };
  const row = (lab, f) => `<tr><td>${lab}</td><td>${f(close)}</td><td>${f(blow)}</td></tr>`;
  return `<h3>Game Script${Math.abs(sh) >= 10 ? ' <span class="tg tf">BLOWOUT RISK</span>' : ""}</h3><div class="box0">
    <div class="kv"><span>Spread</span><b>${sh === 0 ? "PK" : esc(sh < 0 ? g.home : g.away) + " −" + Math.abs(sh)}${L.total ? " · Total " + L.total : ""}</b></div>
    <table class="gst"><thead><tr><th></th><th>Close <small>≤10</small></th><th>Blowout <small>15+</small></th></tr></thead><tbody>
    ${row("Games", xs => xs.length)}${row("Minutes", xs => avg(xs.map(l => l.min)))}${row(esc(NAME[p.market]), xs => avg(xs.map(st).filter(x => x !== null)))}
    ${row(`${side === "under" ? "Under" : "Over"} ${line}`, rate)}</tbody></table><div id="gsr"></div></div>`;
}
// schedule spot: both teams' rest tonight, and how he has done on no rest, one day and two or more (his logs' rest)
function spotText(s) {
  if (!s) return "—";
  const a = [s.rest === null ? "First game" : s.rest === 0 ? "Back-to-back" : s.rest === 1 ? "1 day rest" : s.rest + " days rest"];
  if (s.g3in4) a.push("3 in 4 nights"); else if (s.g4in6) a.push("4 in 6 nights");
  if (s.trip && s.trip[1] >= 3) a.push(`Road game ${s.trip[0]} of ${s.trip[1]}`);
  return a.join(" · ");
}
function schedCard(p, g, logs, line, side) {
  if (SPORT === "nfl") return nflSchedCard(p, g, logs, line, side);
  const S = g.spots || {}, me = S[p.team], op = S[p.opp];
  if (!me) return "";
  const st = l => statValue(l, p.market), avg = xs => xs.length ? r1(xs.reduce((a, b) => a + b, 0) / xs.length) : "–";
  const cols = [["0", "B2B", l => l.rest === 0], ["1", "1 day", l => l.rest === 1], ["2", "2+ days", l => l.rest >= 2]];
  const cur = me.rest === 0 ? "0" : me.rest === 1 ? "1" : "2", grp = cols.map(c => logs.filter(c[2]));
  const rate = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? Math.round(v.filter(x => side === "under" ? x < line : x > line).length / v.length * 100) + "%" : "–"; };
  const row = (lab, f) => `<tr><td>${lab}</td>${grp.map((xs, i) => `<td${cols[i][0] === cur ? ' class="on"' : ""}>${f(xs)}</td>`).join("")}</tr>`;
  return `<h3>Schedule${me.b2b ? ' <span class="tg tf">BACK-TO-BACK</span>' : ""}</h3><div class="box0">
    <div class="kv"><span>${esc(p.team)}</span><b>${spotText(me)}</b></div>${op ? `<div class="kv"><span>${esc(p.opp)}</span><b>${spotText(op)}</b></div>` : ""}
    <table class="gst"><thead><tr><th></th>${cols.map(c => `<th${c[0] === cur ? ' class="on"' : ""}>${c[1]}</th>`).join("")}</tr></thead><tbody>
    ${row("Games", xs => xs.length)}${row(SPORT === "nhl" ? "TOI" : "Minutes", xs => avg(xs.map(l => l.min)))}${row(esc(NAME[p.market]), xs => avg(xs.map(st).filter(x => x !== null)))}
    ${row(`${side === "under" ? "Under" : "Over"} ${line}`, rate)}</tbody></table></div>`;
}
// ── assists and rebounds by court zone (docs/pbp/{season}.json, nba_pbp), on the Matchup page of a prop with assists or
// rebounds in it: where his assists turn into baskets (or his rebounds come from: the zone of the miss) against how many
// the opponent gives up there a game, over the league's average for a team. This season once the opponent has 10 games ──
const AST_M = new Set(["assists", "pts_ast", "reb_ast", "pra"]), REB_M = new Set(["rebounds", "pts_reb", "reb_ast", "pra"]);
const SHOT_M = new Set(["points", "threes", "pts_reb", "pts_ast", "pra"]);     // the shot chart: props with points or threes in them
// the side files a season at a time (docs/pbp, nba_pbp; docs/rebd, nba_rebd), fetched again every 10 minutes
const sideJson = (dir, M) => s => { const t = Math.floor(Date.now() / 600000), k = s + "|" + t;
  if (!M.has(k)) M.set(k, getf(`${dir}/${encodeURIComponent(s)}.json?t=${t}`).then(r => r.ok ? r.json() : null).catch(() => null)); return M.get(k); };
const pbpLoad = sideJson("pbp", new Map()), rebdLoad = sideJson("rebd", new Map());
// the rebound rings (docs/rebd, NBA.com's tracking): where he secured his rebounds, 0-3 / 3-6 / 6-10 / 10+ ft from the
// hoop, each shaded by his share against the players with rebound lines; a close-up of the court around the rim. The
// defense view (teams: every team's row): where the opponent's opponents secured theirs, a game, shaded against the
// league's average for a team and ranked (1st = the fewest allowed, as the court)
const RD_C = r => `M0,-${r}A${r},${r} 0 1 1 0,${r}A${r},${r} 0 1 1 0,-${r}Z`;
const RD_PATH = [RD_C(30), RD_C(60) + RD_C(30), RD_C(100) + RD_C(60), `M-150,-47.5H150V115H-150Z` + RD_C(100)];
const RD_X = [0, 44, 79, 125], RD_FT = ["0–3", "3–6", "6–10", "10+"];
function rebRings(r, avg, teams, opp) {                // r: [g, reb, oreb, contested, dist x4, shot x4, miss3]
  const def = !!teams, pc = x => Math.round(x * 100) + "%", all = def ? Object.values(teams).filter(x => x[0]) : [];
  const sum = i => all.reduce((a, x) => a + x[i], 0), gp = sum(0), v = k => r[4 + k] / (def ? r[0] : r[1]);
  const fill = k => def ? shFill(gp && sum(4 + k) ? (v(k) / (sum(4 + k) / gp) - 1) * 50 : null)
    : shFill(avg.dist[k] == null ? null : (v(k) - avg.dist[k]) * 100);
  const t = k => def ? v(k).toFixed(1) : pc(v(k)), rk = (k, x, y) => def ? `<text x="${x}" y="${y}" class="rds">${ord(1 + all.filter(q => q[4 + k] / q[0] < v(k)).length)}</text>` : "";
  const marks = RD_PATH.map((d, k) => `<path d="${d}" fill="${fill(k)}" fill-rule="evenodd"/>`).join("");
  const labs = RD_PATH.map((_, k) => k ? `<text x="-${RD_X[k]}" y="${def ? 11 : 15}" class="rdv">${t(k)}</text>${rk(k, -RD_X[k], 23)}<text x="${RD_X[k]}" y="13" class="rds">${RD_FT[k]} ft</text>`
    : `<text x="0" y="${def ? 18 : 25}" class="rdv">${t(0)}</text>${rk(0, 0, 27)}<text x="0" y="-15" class="rds">0–3 ft</text>`).join("");
  const vs = (x, a) => `${pc(x)}<small>${def ? "league" : "avg"} ${a == null ? "–" : pc(a)}</small>`;
  const head = def ? `How far from the hoop ${esc(opp)}'s opponents grab them<small>NBA.com tracking · ${r[0]} games · a game, shaded against the league's average for a team · 1st = the fewest</small>`
    : `How far from the hoop he grabs them<small>NBA.com tracking · ${r[1]} boards · shaded against the players with rebound lines</small>`;
  return `<h3 class="shw">${head}</h3>
    <svg class="shct rdct" viewBox="-150 -50 300 165" role="img" aria-label="${def ? esc(opp) + "'s opponents' rebounds" : "rebounds"} by distance from the hoop"><defs><clipPath id="rdclip"><rect x="-150" y="-47.5" width="300" height="162.5"/></clipPath></defs>
      <g clip-path="url(#rdclip)">${marks}${[30, 60, 100].map(x => `<path d="${RD_C(x)}" fill="none" class="shz"/>`).join("")}</g>
      <g class="shl"><path d="M-150,-47.5H150"/><path d="M-30,-7.5H30"/><circle cx="0" cy="0" r="7.5"/></g>${labs}</svg>
    <div class="kv shr"><span>Contested</span><b>${vs(r[3] / r[1], def ? (sum(1) ? sum(3) / sum(1) : null) : avg.contested)}</b></div>
    ${def ? "" : `<div class="kv shr"><span>Off missed threes</span><b>${vs(r[12] / r[1], avg.miss3)}</b></div>`}`;
}
// the Assists and Rebounds cards: a court of the shot chart's six zones (a rebound by the zone of the miss it came off),
// the player's view (his a game in each zone, shaded by his share there against the league's share) or the opponent's
// (allowed a game, shaded against the league's average for a team, ranked: 1st = the fewest allowed, the toughest),
// then the opponent's zones against the league as a list; rebounds add the rings (both views) and the opponent's missed threes.
// The Matchup view (the default): his share in each zone over the opponent's allowed a game against the league's, his
// spots outlined, a star where his share there is also over the league's and the opponent allows ZN_SOFT more (the over;
// under and less for the under), ZN_Z standard errors (a count's) clear of the league; the read above it
const ZN_SOFT = .15, ZN_Z = 1.5;
function zoneCard(kind) {
  const el = $(kind === "ast" ? "#asc" : "#rbc"); if (!el || !MUP) return;
  const p = MUP.p, key = kind + "Season", vkey = kind + "View", ast = kind === "ast";
  const top = `<div class="shh"><span class="av">${head(p.pid)}</span><b>${ast ? "ASSISTS" : "REBOUNDS"}</b>${logo(p.opp, "shl0")}</div>`;
  if (!el.innerHTML) el.innerHTML = top + '<div class="vsk"><div class="sk"></div><div class="sk"></div></div>';
  const draw = (fresh, view) => Promise.all([pbpLoad(MUP[key]), ast ? null : rebdLoad(MUP[key])]).then(([j, rd]) => {
    if (!MUP || MUP.p !== p) return;
    if (!j) { el.innerHTML = top + '<div class="empty"><b>Not available yet</b></div>'; return; }
    const nz = j.zones.length, Z = ast ? j.zones : j.zones.concat(["Free Throw"]), off = ast ? 1 : 1 + nz, L = j.league, Lk = L[kind];
    const me = j.players[String(p.pid)], t = j.teams[p.opp], gp = me ? me[0] : 0;
    const mine = me ? Z.map((_, k) => me[off + k]) : null, tot = mine ? mine.reduce((a, b) => a + b, 0) : 0;
    const rows = Z.map((nm, k) => ({nm: nm, k: k, a: t && t[0] ? t[off + k] / t[0] : null, d: t && t[0] && L.gp ? t[off + k] / t[0] - Lk[k] / L.gp : null}))
      .filter(r => r.d !== null).sort((x, y) => y.d - x.d);
    const zv = MUP[vkey] || "m", def = zv === "def", mu = zv === "m", over = ST.side !== "under";
    const sub = def ? (t && t[0] ? t[0] + " games" : "") : gp ? `${r1(tot / gp)} a game${ast ? "" : ` · ${r1(me[me.length - 1] / gp)} offensive`}` : "No games";
    const court = () => {
      const all = Object.values(j.teams).filter(x => x[0]), lt = Lk.reduce((a, b) => a + b, 0), none = {fill: shFill(null), t: "–", sub: ""};
      if (mu) {
        const ok = t && t[0] && L.gp, noun = ast ? "assists" : "rebounds", nm = lastName(p.player), pc = x => Math.round(x * 100) + "%";
        const rd = SH_Z.map(nm_ => { const k = j.zones.indexOf(nm_), la = k < 0 ? 0 : Lk[k] / L.gp, sh = k >= 0 && tot ? mine[k] / tot : 0;
          if (k < 0) return {k: k, sh: 0, me: null, d: null, z: null, a: null};
          return {k: k, sh: sh, me: tot && lt ? sh - Lk[k] / lt : null, d: ok && la ? t[off + k] / t[0] / la - 1 : null,
            z: ok && la ? (t[off + k] - la * t[0]) / Math.sqrt(la * t[0]) : null, a: ok ? t[off + k] / t[0] : null, la: la}; });
        const R = courtRead(rd, ST.side, ZN_SOFT, ZN_Z), place = i => (ast ? "" : "misses from ") + SH_PLACE[i];
        const gap = i => `${signed(rd[i].a - rd[i].la, 1)} vs avg`, rank = i => ord(1 + all.filter(x => x[off + rd[i].k] / x[0] < rd[i].a).length);
        const box = courtBox(R, over, p.opp, nm, {verb: ast ? "assists most" : "rebounds most",
          soft: i => `${place(i)}, ${rd[i].a.toFixed(1)} a game (${gap(i)}, ${rank(i)}).${tot ? ` ${esc(nm)}: ${pc(rd[i].sh)} of his ${noun} there.` : ""}`,
          busy: i => `${place(i)}, ${pc(rd[i].sh)} of his ${noun}.${rd[i].a !== null ? ` ${esc(p.opp)} there: ${rd[i].a.toFixed(1)} a game (${gap(i)}).` : ""}`},
          `No ${noun} for ${nm} in ${MUP[key].slice(0, 4)}`);
        const zs = rd.map((z, i) => z.k < 0 ? none : {fill: shFill(z.d === null ? null : (over ? z.d : -z.d) * 50), t: tot ? pc(z.sh) : "–",
          sub: z.a === null ? "" : signed(z.a - z.la, 1), subCls: z.d === null || Math.abs(z.d) < .05 ? "" : (z.d > 0) === over ? "up" : "dn", hi: R.his[i], star: R.star[i]});
        return box + `<svg class="shct" viewBox="-252 -50 504 352" role="img" aria-label="${esc(p.player)} vs ${esc(p.opp)}, ${noun} by zone, ${esc(MUP[key])}">${zoneMarks(zs)}</svg>` +
          courtKey(over, p.opp, noun, `${esc(p.opp)}'s ${ast ? "assisted baskets" : "opponents' rebounds"} a game vs avg`);
      }
      const zs = SH_Z.map(nm => {
        const k = j.zones.indexOf(nm);
        if (k < 0) return none;
        if (def) {
          if (!t || !t[0] || !L.gp) return none;
          const a = t[off + k] / t[0], la = Lk[k] / L.gp;
          return {fill: shFill(la ? (a / la - 1) * 50 : null), t: a.toFixed(1), sub: ord(1 + all.filter(x => x[off + k] / x[0] < a).length)};
        }
        return tot ? {fill: shFill(lt ? (mine[k] / tot - Lk[k] / lt) * 100 : null), t: (mine[k] / gp).toFixed(1), sub: Math.round(mine[k] / tot * 100) + "%"} : none;
      });
      const what = ast ? (def ? "assisted baskets allowed" : "assists") : def ? "opponents' rebounds" : "rebounds by the miss's zone";
      let extra = "";
      if (!ast) {                                      // free throws have no zone on the court; then the rings, or the misses
        extra = `<div class="zft">Off missed free throws: ${def ? (t && t[0] ? (t[off + nz] / t[0]).toFixed(1) + " a game" : "–") : tot ? (mine[nz] / gp).toFixed(1) + " a game · " + Math.round(mine[nz] / tot * 100) + "%" : "–"}</div>`;
        const r = rd && (def ? rd.teams && rd.teams[p.opp] : rd.players[String(p.pid)]);
        extra += r && r[1] ? rebRings(r, rd.avg, def ? rd.teams : null, p.opp) : `<div class="zft">How far from the hoop: not tracked for ${def ? esc(p.opp) : "him"} yet</div>`;
        if (def && t && t.length >= 1 + nz + 2 * Z.length && L.miss) {
          const m3 = x => (x[off + Z.length + 3] + x[off + Z.length + 4] + x[off + Z.length + 5]) / x[0], lg = (L.miss[3] + L.miss[4] + L.miss[5]) / L.gp;
          extra += `<div class="kv shr"><span>${esc(p.opp)}'s missed threes<small>long misses, long rebounds</small></span><b><em class="${m3(t) > lg ? "up" : "dn"}">${m3(t).toFixed(1)} a game</em><small>league ${lg.toFixed(1)}</small></b></div>`;
        }
      }
      return `<svg class="shct" viewBox="-252 -50 504 352" role="img" aria-label="${def ? esc(p.opp) : esc(p.player)} ${what} by zone, ${esc(MUP[key])}">${zoneMarks(zs)}</svg>
        <div class="shk"><span>Below league ${def ? "avg" : "share"}</span><i></i><span>Above</span></div>${extra}`;
    };
    if (view) { const v = $(".zcv", el); if (v) { v.innerHTML = court(); swapIn(v); } $(".shy > span", el).textContent = sub; return; }
    el.innerHTML = top + `<div class="seg" role="group" aria-label="View"><span class="pill2"></span>${[["m", "Matchup"], ["player", esc(lastName(p.player))], ["def", esc(p.opp) + " D"]].map(([k, l]) =>
        `<button data-zv="${k}" aria-pressed="${zv === k}">${l}</button>`).join("")}</div>
      <div class="shy" role="group" aria-label="Season">${[D.season, prevSeason(D.season)].map(x => `<button class="chip" data-pbs="${x}" aria-pressed="${x === MUP[key]}">${x.slice(0, 4)}</button>`).join("")}<span>${esc(sub)}</span></div>
      <div class="zbd"><div class="zcv">${court()}</div><h3 class="shw">${ast ? `Where ${esc(p.opp)} gives up assisted baskets` : `Where ${esc(p.opp)}'s opponents rebound`}<small>${ast ? "by where the basket was made" : "by where the missed shot came from"}</small></h3>
      ${rows.length ? rows.map(r => `<div class="kv shr"><span>${r.nm}<small>${tot ? Math.round(mine[r.k] / tot * 100) + `% of his ${ast ? "assists" : "rebounds"} · ` + (mine[r.k] / gp).toFixed(1) + "/g" : "none"}</small></span>
        <b><em class="${r.d > 0 ? "up" : "dn"}">${r.d > 0 ? "+" : ""}${r.d.toFixed(1)}/g</em><small>${r.a.toFixed(1)} a game</small></b></div>`).join("") : '<div class="empty"><b>No games yet</b></div>'}</div>`;
    if (fresh) swapIn($(".zbd", el));
    $$("[data-pbs]", el).forEach(b => b.onclick = () => { if (MUP[key] !== b.dataset.pbs) { MUP[key] = b.dataset.pbs; draw(true); } });
    const seg = $(".seg", el);                 // the view switch slides its pill and redraws the court alone
    slide(seg, true);
    $$("[data-zv]", el).forEach(b => b.onclick = () => { if ((MUP[vkey] || "m") === b.dataset.zv) return;
      MUP[vkey] = b.dataset.zv; $$("[data-zv]", el).forEach(x => x.setAttribute("aria-pressed", x === b)); slide(seg); draw(false, true); });
  });
  if (MUP[key]) { draw(); return; }
  // this season once the opponent has 10 games, else last season, unless he has games this season and none last (a rookie)
  Promise.all([pbpLoad(D.season), pbpLoad(prevSeason(D.season))]).then(([j, q]) => {
    if (!MUP || MUP.p !== p) return;
    const t = j && j.teams[p.opp], me = x => !!(x && x.players[String(p.pid)]);
    MUP[key] = (t && t[0] >= 10) || (me(j) && !me(q)) ? D.season : prevSeason(D.season);
    draw();
  });
}
// ── referees (docs/refs.json, nba_refs): tonight's crew and how each official's games have run against the league's,
// both teams together a game: fouls, free throw attempts, points, possessions ──
let REFS = null;
const refsLoad = () => REFS || (REFS = getf("refs.json?t=" + Math.floor(Date.now() / 600000)).then(r => r.ok ? r.json() : null).catch(() => null));
const signed = (x, d) => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d === undefined ? 1 : d);
function crewOf(j, gid) {
  const c = j && j.games && j.games[gid];
  if (!c || !c.length) return null;
  const L = j.league, rows = c.map(([pid, name, role]) => { const r = pid != null && j.refs[String(pid)];
    return {pid: pid, name: name, role: role, n: r ? r[1] : 0, d: r && r[1] >= 10 ? [r[3] - L[2], r[4] - L[3], r[2] - L[1], r[5] - L[4]] : null}; });
  const k = rows.filter(r => r.d);                                // fouls, FTA, points, pace; 10+ games or left out
  return {rows: rows, avg: k.length ? [0, 1, 2, 3].map(i => k.reduce((a, r) => a + r.d[i], 0) / k.length) : null};
}
function refsRow(p, g) {
  refsLoad().then(j => {
    const el = $("#gsr"), c = crewOf(j, g.gid);
    if (!el || !PX || PX.p !== p || !c || !c.avg) return;
    el.innerHTML = `<div class="kv"><span>Refs</span><b>Fouls ${signed(c.avg[0])} · FTA ${signed(c.avg[1])} · Pts ${signed(c.avg[2])}</b></div>`;
    swapIn(el);
  });
}
function refCard() {
  const el = $("#rfc"); if (!el || !MUP) return;
  const p = MUP.p, g = gameOf(p.gid);
  if (!el.innerHTML) el.innerHTML = '<div class="shh"><b>REFEREES</b></div><div class="vsk"><div class="sk"></div><div class="sk"></div></div>';
  refsLoad().then(j => {
    if (!MUP || MUP.p !== p) return;
    requestAnimationFrame(() => swapIn(el.querySelector("table, .empty")));
    const c = crewOf(j, g.gid), cell = (d, i) => d ? `<td class="${d[i] > .05 ? "up" : d[i] < -.05 ? "dn" : ""}">${signed(d[i])}</td>` : "<td>–</td>";
    const head = '<div class="shh"><b>REFEREES</b></div>';
    if (!c) { el.innerHTML = head + '<div class="empty"><b>Not posted yet</b></div>'; return; }
    el.innerHTML = head + `<div class="shy"><span>vs league average a game</span></div>
      <table class="vs rft"><colgroup><col style="width:40%"><col><col><col><col></colgroup>
      <thead><tr><th>OFFICIAL</th><th>FOULS</th><th>FTA</th><th>PTS</th><th>PACE</th></tr></thead><tbody>
      ${c.rows.map(r => `<tr><td>${esc(initialName(r.name))}<small>${esc(r.role)}${r.n ? ` · ${r.n} game${r.n === 1 ? "" : "s"}` : " · new"}</small></td>${[0, 1, 2, 3].map(i => cell(r.d, i)).join("")}</tr>`).join("")}
      ${c.avg ? `<tr class="cr"><td>Crew</td>${[0, 1, 2, 3].map(i => cell(c.avg, i)).join("")}</tr>` : ""}</tbody></table>`;
  });
}
// ── combo checker: 2-4 props kept on the phone (pickz_combo: [{id, side, line}]), how often they all hit together ──
const COMBO_MAX = 4;
let CMB_W = "l10";
const comboLegs = () => { try { return (JSON.parse(localStorage.getItem(LS("pickz_combo")) || "[]") || []).filter(l => D && propFor(l.id)); } catch (e) { return []; } };
const inCombo = id => comboLegs().some(l => l.id === id);
function comboSave(legs) { try { localStorage.setItem(LS("pickz_combo"), JSON.stringify(legs)); } catch (e) {} comboPill(); }
// add the open prop at the line and side on screen, or take it out: true added, false removed, null full
function comboToggle(p) {
  const legs = comboLegs(), i = legs.findIndex(l => l.id === p.id);
  if (i >= 0) legs.splice(i, 1);
  else if (legs.length >= COMBO_MAX) { toast("A combo holds " + COMBO_MAX + " props"); return null; }
  else legs.push({id: p.id, side: ST.side, line: DT.line});
  comboSave(legs);
  return i < 0;
}
function comboPill() {
  let b = $("#cbp");
  const n = D ? comboLegs().length : 0;
  if (!b) { b = document.createElement("button"); b.id = "cbp"; b.className = "cbp glass"; b.setAttribute("aria-haspopup", "dialog"); b.onclick = comboSheet; document.body.appendChild(b); }
  const was = b.hidden ? 0 : +(b.dataset.n || 0);
  if (!n && was && !REDUCED && !document.hidden) {                    // emptied: it drops away as it came
    document.body.classList.remove("cbon"); b.dataset.n = 0;
    b.animate([{opacity: 1, transform: "none"}, {opacity: 0, transform: "translateY(16px) scale(.9)"}], {duration: 240, easing: EASE}).onfinish = () => { b.hidden = !comboLegs().length; };
    return;
  }
  b.hidden = !n; document.body.classList.toggle("cbon", n > 0);       // room under the last row for the button
  b.innerHTML = `${ICON.combo}<span>Combo</span><b>${n}</b>`; b.dataset.n = n;
  if (REDUCED || document.hidden || !n || n === was) return;
  if (!was) b.animate([{opacity: 0, transform: "translateY(16px) scale(.9)"}, {opacity: 1, transform: "none"}], {duration: 420, easing: EASE});
  else $("b", b).animate([{transform: "scale(1)"}, {transform: "scale(1.35)"}, {transform: "scale(1)"}], {duration: 320, easing: "ease-out"});
}
function comboSheet() {
  const draw = (s, from) => {
    const legs = comboLegs().map(l => ({l: l, p: propFor(l.id)}));
    if (!legs.length) { closeSheet(); return; }
    const L = legs.map(({l, p}) => ({logs: logsOf(p).map(x => ({gid: x.gid, date: x.date, v: statValue(x, p.market)})), line: l.line, side: l.side}));
    const C = comboStats(L, CMB_W, D.season);
    if (!C.n) { C.each = L.map(x => comboStats([x], CMB_W, D.season).each[0]); C.indep = C.each.every(e => e !== null) ? C.each.reduce((a, b) => a * b, 1) : null; }   // no shared games: each leg on its own
    const wins = [["l10", "L10"], ["l20", "L20"], ["season", D.season.slice(0, 4)], ["all", "All"]];
    const legRow = ({l, p}, i) => `<div class="cbl"><span class="av">${head(p.pid)}</span><div><b>${esc(nameOf(p.player))}</b><span>${YES_ONLY.has(p.market) ? "Double-double" : `${l.side === "under" ? "Under" : "Over"} ${l.line} ${esc(unit(p.market))}`}</span></div><em class="num">${C.each[i] === null ? "–" : Math.round(C.each[i] * 100) + "%"}</em><button class="x" data-rm="${esc(l.id)}" aria-label="Remove ${esc(p.player)}">×</button></div>`;
    const tbl = C.n ? `<table class="gst cbt"><thead><tr><th>Game</th>${legs.map(({p}) => `<th>${esc(lastName(p.player))} <small>${esc(short(p.market))}</small></th>`).join("")}<th></th></tr></thead><tbody>
      ${C.games.slice().reverse().map(x => { const lg = logsOf(legs[0].p).find(y => y.gid === x.gid) || {};
        return `<tr><td>${esc(x.date.slice(5).replace("-", "/"))} <small>${lg.home ? "" : "@"}${esc(lg.opp || "")}</small></td>${x.vals.map((v, i) => `<td class="${x.hits[i] ? "up" : "dn"}">${v}</td>`).join("")}<td>${x.all ? "✓" : ""}</td></tr>`; }).join("")}</tbody></table>` : "";
    const body = `<div class="grab" aria-hidden="true"></div><h2 id="sht">Combo</h2>${legs.map(legRow).join("")}
      <div class="seg cbw" role="group" aria-label="Games"><span class="pill2"></span>${wins.map(([k, lab]) => `<button data-cw="${k}" aria-pressed="${k === CMB_W}">${lab}</button>`).join("")}</div>
      <div class="cbres">${legs.length < 2 ? '<div class="empty"><b>Add another prop</b></div>' : !C.n ? `<div class="cbr"><div><b class="num">–</b><span>No games together</span></div><div><b class="num">${C.indep === null ? "–" : Math.round(C.indep * 100) + "%"}</b><span>If unrelated</span></div></div>` : `
      <div class="cbr"><div><b class="num">${C.k}/${C.n}</b><span>All hit</span></div><div><b class="num">${Math.round(C.rate * 100)}%</b><span>Together</span></div><div><b class="num">${Math.round(C.indep * 100)}%</b><span>If unrelated</span></div></div>${tbl}`}</div>
      <div class="acts stk"><button class="btn" id="cb-clr">Clear</button><button class="btn pri" id="cb-ok">Done</button></div>`;
    sheetSize(s, () => { s.innerHTML = body; });
    $$("[data-rm]", s).forEach(b => b.onclick = () => { comboSave(comboLegs().filter(l => l.id !== b.dataset.rm)); syncCmb(); draw(s); });
    const seg = $(".cbw", s);
    if (from && from !== CMB_W) {                              // the pill slides from the window it left; the numbers rise in
      press("[data-cw]", x => x.dataset.cw === from, seg); slide(seg, true);
      press("[data-cw]", x => x.dataset.cw === CMB_W, seg); requestAnimationFrame(() => slide(seg));
      swapIn($(".cbres", s));
    } else slide(seg, true);
    $$("[data-cw]", s).forEach(b => b.onclick = () => { if (CMB_W !== b.dataset.cw) { const f = CMB_W; CMB_W = b.dataset.cw; draw(s, f); } });
    $("#cb-clr", s).onclick = () => { comboSave([]); syncCmb(); closeSheet(); };
    $("#cb-ok", s).onclick = closeSheet;
  };
  openSheet("", draw);
}
const syncCmb = () => { const b = $("#cmb"); if (b && PX) b.setAttribute("aria-pressed", inCombo(PX.p.id)); };
function bindLive(p, logs, without) {
  const pg = $("#pg"), c = p.ctx || {};
  const keep = sel => { const e = !TOUCH && $(sel, pg); if (e) e.focus({preventScroll: true}); };
  $$("[data-t]", pg).forEach(b => b.onclick = () => { const k = b.dataset.t; DT[k] = !DT[k]; updateProp(); keep(`[data-t="${k}"]`); });
  $$("[data-r]", pg).forEach(b => b.onclick = () => {
    const k = b.dataset.r;
    DT.ovs = DT.ovs.filter(x => x !== k);
    if (DT.ranges[k] || DT.open[k]) { delete DT.ranges[k]; DT.open[k] = false; } else { DT.open[k] = true; DT.fresh = k; if (OVL[k]) DT.ovs.push(k); }
    updateProp(); keep(`[data-r="${k}"]`);
  });
  $$("[data-k]", pg).forEach(b => b.onclick = () => { const k = b.dataset.k, raw = b.dataset.v, v = raw === "true" ? true : raw === "false" ? false : raw, was = DT.cup; DT[k] = DT[k] === v ? null : v; cupWindow(was); updateProp(); keep(`[data-k="${k}"][data-v="${raw}"]`); });
  $$("[data-wo]", pg).forEach(b => b.onclick = () => { const k = b.dataset.wo; DT.without[k] = !DT.without[k]; if (DT.without[k]) delete DT.with[k]; updateProp(); keep(`[data-wo="${k}"]`); });
  $$("[data-mw]", pg).forEach(b => b.onclick = () => { delete DT.with[b.dataset.mw]; updateProp(); });
  $$("[data-mo]", pg).forEach(b => b.onclick = () => { delete DT.without[b.dataset.mo]; updateProp(); });
  const mts = $("#mts", pg); if (mts) mts.onclick = () => mateSheet(p, logs, without);
  $$("[data-ps]", pg).forEach(b => b.onclick = () => {
    const l = +b.dataset.pl, sd = b.dataset.ps;
    if (ST.side === sd && DT.line === l) return;
    DT.line = l;
    if (ST.side !== sd) { ST.side = sd; save(); renderList(); tabbar(); }
    updateProp(); keep(`[data-ps="${sd}"]`);
  });
  $$("button.bl", pg).forEach(b => b.onclick = () => { const l = parseFloat(b.dataset.pl); if (isFinite(l) && DT.line !== l) { DT.line = l; updateProp(); } });
  $$("[data-ll]", pg).forEach(b => b.onclick = () => { const l = +b.dataset.ll; if (DT.line !== l) { DT.line = l; updateProp(); keep(`[data-ll="${l}"]`); } });
  const clr = $("#clr", pg); if (clr) clr.onclick = () => { const was = DT.cup; Object.assign(DT, {home: null, starter: null, blow: null, fav: null, wind: null, result: null, rest: null, cup: null, ranges: {}, without: {}, with: {}, def: false, open: {}, ovs: []}); cupWindow(was); updateProp(); };
  $("#lnb", pg).onclick = () => lineSheet(p);
  // the LINE cell's − / +: half a point a tap (NFL yards from 20: 5), the hit rates, chart and books with it
  $$("[data-lst]", pg).forEach(b => b.onclick = () => { const l = lineStep(p, DT.line, +b.dataset.lst); if (l !== DT.line) { DT.line = l; updateProp(); keep(`[data-lst="${b.dataset.lst}"]`); } });
  const lnp = $("#lnp", pg); if (lnp) lnp.onclick = () => lineSheet(p);
  $("#psb", pg).onclick = () => openSheet(`<h2 id="sht">Position rank</h2>${c.pos_rank
    ? `<div class="kv"><span>Rank</span><b>${ord(c.pos_rank)} of ${c.pos_n}</b></div><div class="kv"><span>Group</span><b>${esc((GRPN[MU_GROUP(c.pos)] || "position").replace(/^./, x => x.toUpperCase()))}</b></div><div class="kv"><span>Stat</span><b>${esc(NAME[p.market])} per game</b></div><div class="kv"><span>Season</span><b>${esc(c.pos_season || "")}</b></div>`
    : '<div class="empty"><b>Not ranked yet</b></div>'}<div class="acts"><button class="btn pri" id="ok1">Done</button></div>`, s2 => { $("#ok1", s2).onclick = closeSheet; });
  $("#mub", pg).onclick = () => { if (p.opp) openMatchup(p); };
  const pjsc = $("#pjsc", pg); if (pjsc) pjsc.onclick = projScoreSheet;
  $$(".rp", pg).forEach(gp => {
    const k = gp.dataset.rk, lo = +gp.dataset.lo, hi = +gp.dataset.hi, fil = $(".fil", gp), rv = $(".rv", gp);
    dualRange($(".dual2", gp), lo, hi, DT.ranges[k] || [lo, hi], 13, (v, fl, fr) => {
      fil.style.left = `calc(4px + (100% - 26px) * ${fl})`; fil.style.right = `calc(4px + (100% - 26px) * ${fr})`;
      rv.textContent = `${v[0]} – ${v[1]}`; rv.hidden = v[0] === lo && v[1] === hi;
    }, (v, i) => {
      if (v[0] === lo && v[1] === hi) delete DT.ranges[k]; else DT.ranges[k] = v.slice();
      DT.open[k] = true; updateProp(); keep(`.rp[data-rk="${k}"] .th.${i ? "b" : "a"}`);
    });
  });
}
// two thumbs (role=slider) for a dual-range control
const thumbs = (lab, b) => ["a", "b"].map((c, i) => `<span class="th ${c}" role="slider" tabindex="0" aria-label="${lab} ${i ? "maximum" : "minimum"}" aria-valuemin="${b[0]}" aria-valuemax="${b[1]}"></span>`).join("");
// Dual range on pointer events. Two stacked <input type=range> can't be dragged in iOS Safari (it ignores pointer-events on the
// thumb), so the track takes the touch and moves the nearer thumb: a sideways drag or a tap moves it, a vertical swipe still
// scrolls (touch-action: pan-y; the browser then cancels the pointer and the values stay). inset = px from each end to a
// thumb's centre at lo / hi. paint(v, leftFrac, rightFrac) runs on every move; done(v, thumb) once per drag, tap or key press.
function dualRange(el, lo, hi, cur, inset, paint, done) {
  const v = cur.slice(), th = $$(".th", el), span = hi - lo;
  const show = () => { th.forEach((t, i) => { t.style.left = `calc(${inset}px + (100% - ${2 * inset}px) * ${(v[i] - lo) / span})`; t.setAttribute("aria-valuenow", v[i]); });
                       paint(v, (v[0] - lo) / span, (hi - v[1]) / span); };
  const set = (i, x) => { x = Math.max(lo, Math.min(hi, x)); v[i] = i ? Math.max(x, v[0]) : Math.min(x, v[1]); show(); };
  const at = cx => { const r = el.getBoundingClientRect(), f = (cx - r.left - el.clientLeft - inset) / (el.clientWidth - 2 * inset);
                     return lo + Math.round(Math.max(0, Math.min(1, f)) * span); };
  // when the thumbs sit together the drag direction decides which one moves
  const pick = x => x < v[0] ? 0 : x > v[1] ? 1 : v[0] === v[1] ? -1 : x - v[0] <= v[1] - x ? 0 : 1;
  let drag = null, was = null, x0 = 0, moved = false;
  el.onpointerdown = e => { drag = pick(at(e.clientX)); was = v.slice(); x0 = e.clientX; moved = false; };
  el.onpointermove = e => {
    if (drag === null || (!moved && Math.abs(e.clientX - x0) < 4)) return;
    if (!moved) { moved = true; try { el.setPointerCapture(e.pointerId); } catch (_) {} }
    const x = at(e.clientX);
    if (drag < 0) { if (x === v[0]) return; drag = x < v[0] ? 0 : 1; }
    set(drag, x);
  };
  el.onpointerup = e => {
    if (drag === null) return;
    if (!moved && drag >= 0) set(drag, at(e.clientX));             // a tap moves the nearer thumb there
    const i = drag; drag = null;
    if (v.join() !== was.join()) done(v, i);
  };
  el.onpointercancel = () => { if (drag === null) return; drag = null; v[0] = was[0]; v[1] = was[1]; show(); };
  th.forEach((t, i) => t.onkeydown = e => {
    const d = {ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -5, PageUp: 5}[e.key];
    const x = e.key === "Home" ? lo : e.key === "End" ? hi : d ? v[i] + d : null;
    if (x === null) return;
    e.preventDefault(); set(i, x); done(v, i);
  });
  show();
}
let MU_GROUP = pos => ({PG: "G", SG: "G", G: "G", SF: "F", PF: "F", F: "F", C: "C"})[pos] || ({G: "G", F: "F", C: "C"})[(pos || "")[0]];
// one step of the line from v, up (+1) or down (-1): half a point (NFL yards from 20: 5), never under 0.5, on the .5 grid
function lineStep(p, v, dir) {
  const stp = SPORT === "nfl" && /yds/.test(p.market) && (dir > 0 ? v >= 20 : v > 20) ? 5 : .5;
  return Math.max(0.5, Math.round((v + dir * stp) * 2) / 2);
}
function lineSheet(p) {
  const lines = allLines(p);
  const rows = lines.map(l => {
    const f = rungAt(p.books.fd, l), k = rungAt(p.books.dk, l);
    const pr = (r, i) => r && r[i] ? american(r[i]) : "—";
    return `<button class="opt" data-l="${l}"><span>${l}${l === p.main ? ' <span class="tg tn">MAIN</span>' : ""}</span><span class="num" style="color:var(--l2);font-size:14px">FD ${pr(f, 1)}/${pr(f, 2)} · DK ${pr(k, 1)}/${pr(k, 2)}</span></button>`;
  }).join("");
  openSheet(`<h2 id="sht">Line</h2><div class="lc" style="margin-bottom:8px"><div class="big num" id="ls-v">${DT.line}</div><div class="stp"><button id="ls-m" aria-label="Lower the line by half a point">−</button><button id="ls-p" aria-label="Raise the line by half a point">+</button></div></div>
    ${rows}
    <div class="acts"><button class="btn pri" id="ls-ok">Done</button></div>`, s => {
    let v = DT.line;
    const set = x => { v = Math.max(0.5, Math.round(x * 2) / 2); $("#ls-v", s).textContent = v; };
    const done = () => { closeSheet(); if (DT.line !== v) { DT.line = v; updateProp(); } };
    const stp = SPORT === "nfl" && /yds/.test(p.market) && v >= 20 ? 5 : .5;
    $("#ls-m", s).onclick = () => set(v - stp); $("#ls-p", s).onclick = () => set(v + stp);
    $$("[data-l]", s).forEach(b => b.onclick = () => { set(+b.dataset.l); done(); });
    $("#ls-ok", s).onclick = done;
  });
}
// ── the Matchup page (from the matchup scale): the scale and its parts, then "<OPP> Team Defense": the opponent's recent games
// against players of a position (NBA: the five, by starting slot), each with his result, closing line and over price
// (docs/vs/{TEAM}.json, nba_vs); a row opens that game's box score ──
let MUP = null;
let VS_GRP = [["PG", "Point Guards"], ["SG", "Shooting Guards"], ["SF", "Small Forwards"], ["PF", "Power Forwards"], ["C", "Centers"]];
// the list opens on his own position, else the first in his group
// (NBA: his spot tonight; a bench guard or forward who never started: both spots, neither lit on the rail)
const vsOwn = c => VS_GRP.some(g => g[0] === c.group) ? c.group : VS_GRP.some(g => g[0] === c.pos) ? c.pos : c.group === "G" || c.group === "F" ? c.group
  : ((c.group && VS_GRP.find(g => MU_GROUP(g[0]) === c.group)) || VS_GRP[0])[0];
const initialName = n => { const i = String(n || "").indexOf(" "); return i > 0 ? n[0] + ". " + n.slice(i + 1) : n || ""; };
// last season's share of a defense's rank after n games (nba_research.blend_k: BLEND_K 15, none from BLEND_UNTIL 25)
const lastW = n => { const k = 15 * Math.max(0, 1 - n / 25); return k / (k + n); };
// the Matchup card's boxes (the player page's): a label, its value, what the value means; a rank takes the scale's color for the side shown
const muTile = (lab, val, sub, cls) => `<div><i>${lab}</i><b class="num${cls ? " " + cls : ""}">${val || "—"}</b>${sub ? `<small>${sub}</small>` : ""}</div>`;
function muRank(lab, r, n, side, sub) {
  const k = r ? rankCls(r, n, side) : "", w = {good: "Good", mid: "Average", bad: "Tough"}[k];
  return muTile(lab, r ? ord(r) : "", [w, sub].filter(Boolean).join(" · "), {good: "up", mid: "md", bad: "dn"}[k]);
}
// the prop as the position on the rail sees it: that position's DvP rank (NFL: when the stat is ranked for it)
function muAs(p) {
  const c = p.ctx || {}, rk = (D.ranks || {})[gameOf(p.gid).date] || {}, of = t => ((t || {})[MUP.grp] || {})[p.market];
  const t = of(rk.dvp);
  if (MUP.grp === c.group || !t && SPORT !== "nba") return p;
  return Object.assign({}, p, {ctx: Object.assign({}, c, {group: MUP.grp, dvp_rank: t && t[p.opp] || null, allow: (of(rk.val) || {})[p.opp], lg: of(rk.lg)})});
}
// the positions the defense's games are listed for: a rail like the page's others
const muRail = () => `<div class="seg mprl" id="mpr" role="group" aria-label="Position"><span class="pill2"></span>${VS_GRP.map(([k, n]) =>
  `<button data-gr="${k}" aria-label="${esc(n)}" aria-pressed="${k === MUP.grp}">${esc(SPORT === "nba" ? k : n)}</button>`).join("")}</div>`;
function muRailOn(mp) {
  const rail = $("#mpr", mp);
  slide(rail, true);
  $$("[data-gr]", rail).forEach(b => b.onclick = () => {
    if (b.dataset.gr === MUP.grp) return;
    const from = MUP.grp;
    MUP.grp = b.dataset.gr; MUP.more = false;
    if (SPORT !== "nba") {                                     // its stats differ by position: a new page, the pill sliding from the old one
      renderMatchup();
      const rl = $("#mpr", mp);
      press("[data-gr]", x => x.dataset.gr === from, rl); slide(rl, true);
      press("[data-gr]", x => x.dataset.gr === MUP.grp, rl); requestAnimationFrame(() => slide(rl)); swapIn($("#vst"));
      return;
    }
    press("[data-gr]", x => x === b, rail); slide(rail); $("#mpk", mp).innerHTML = muCard(); vsTable(); swapIn($("#vst"));
  });
}
function openMatchup(p, push) {
  if (!p) return;
  MUP = {p: p, grp: vsOwn(p.ctx || {}), mkt: p.market, more: false, rows: null,
         shView: "m", shSeason: null, shMode: "shots", astView: "m", rebView: "m"};
  if (push !== false) history.pushState({p: p.id, mu: 1, d: navDepth() + 1}, "", hashState());
  const mp = $("#mp");
  mp.hidden = false;
  renderMatchup();
  mp.scrollTop = 0;
  // NFL: every game this season with the lines (docs/nflvs, nfl_vs); the payload's last 8 games stand in when it can't load
  (SPORT === "nhl" ? Promise.resolve(null) : getf(`${SPORT === "nfl" ? "nflvs" : "vs"}/${encodeURIComponent(p.opp || "")}.json`).then(r => r.ok ? r.json() : null).catch(() => null))
    .then(j => j || (SPORT === "nba" ? null : {rows: (D.vs || {})[p.opp] || []}))
    .then(j => { if (MUP && MUP.p === p) { MUP.rows = j && j.rows || []; vsTable(); swapIn($("#vst")); } });
  const go = () => {
    if (!MUP || mp.classList.contains("on")) return;
    mp.classList.add("on");
    if (!REDUCED && !document.hidden) glide(mp, "X", "none", 440);
  };
  requestAnimationFrame(() => requestAnimationFrame(go)); setTimeout(go, 150);
}
function closeMatchup(instant) {
  const mp = $("#mp"), done = () => { if (!MUP && !mp.hidden) { mp.hidden = true; idle(() => { if (!MUP && mp.hidden) mp.innerHTML = ""; }); } };
  MUP = null;
  mp.classList.remove("on");
  if (instant || REDUCED) done();
  else { glide(mp, "X", "off", 380).finished.then(done, done); setTimeout(done, 440); }
}
// the card's scale and boxes, for the position on the rail
function muCard() {
  const p = muAs(MUP.p), c = p.ctx || {}, g = gameOf(p.gid), side = ST.side, gr = grade(p, side);
  return `<div class="mpg"><span>${side === "under" ? "Under" : "Over"} <b>${DT.line === null ? "" : DT.line}</b> ${esc(NAME[p.market])}</span>${muScale(gr)}</div>
      <div class="mpx">${muRank(`DvP · ${esc(short(p.market))} to ${GRPN[c.group] || "his position"}`, c.dvp_rank, c.teams, side)}
      ${muRank("Def Rank · points allowed", c.def_rank, c.teams, side)}
      ${muTile("Pace", c.pace_rank ? ord(c.pace_rank) : "", c.pace_rank ? "fastest" : "")}
      ${g.lines ? muTile("Game", g.lines.total ? "Total " + g.lines.total : "", g.lines.spread_home !== undefined ? esc(g.home) + " " + (g.lines.spread_home > 0 ? "+" : "") + g.lines.spread_home : "") : ""}</div>`;
}
function renderMatchup() {
  if (SPORT === "nfl") return nflMatchup();
  if (SPORT === "nhl") return nhlMatchup();
  const p = MUP.p, c = p.ctx || {}, mp = $("#mp");
  const dd = (k, opts, cur) => `<label class="dd"><span>${esc((opts.find(o => o[0] === cur) || opts[0])[1])}</span>${ICON.down}
    <select data-dd="${k}" aria-label="Stat">${opts.map(([v, t]) => `<option value="${v}"${v === cur ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
  mp.innerHTML = `<div class="ph"><button class="cb bk" aria-label="Back">${ICON.back}</button>
      <div class="ph-t"><b${fitw(p.player + " vs " + (p.opp || ""), VW - 220, 14.3, 600)}>${esc(p.player)} vs ${esc(p.opp || "")}</b><span>Matchup</span></div><span class="sp2"></span>
      <button class="cb" id="mps" aria-label="Search">${ICON.search}</button><button class="cb" id="mpm" aria-label="Menu">${ICON.ham}</button></div>
    <div class="mpc">
      <div id="mpk">${muCard()}</div>
      <div class="mpft"><div><span>Regular Season</span><b>${esc(D.season.slice(0, 4))}</b></div>
        <button class="cb" id="mpi" aria-label="How the ranks are built">${ICON.info}</button><button class="cb" id="mpsh" aria-label="Share">${ICON.share}</button></div>
    </div>
    <h2 class="mpt">${esc(p.opp || "")} Team Defense</h2>
    ${muRail()}
    <div class="mpf"><span>Recent Games</span>${dd("mkt", TAB_ORDER.map(m => [m, NAME[m]]), MUP.mkt)}</div>
    <div id="vst"></div>
    <div class="shc wg" id="wgd"></div>
    ${AST_M.has(p.market) ? '<div class="shc wg" id="asc"></div>' : ""}${REB_M.has(p.market) ? '<div class="shc wg" id="rbc"></div>' : ""}
    ${SHOT_M.has(p.market) ? '<div class="shc" id="shc"></div>' : ""}
    <div class="shc wg" id="rfc"></div>`;
  $(".bk", mp).onclick = () => history.back();
  $(".ph", mp).onclick = e => { if (!e.target.closest("button")) mp.scrollTo({top: 0, behavior: REDUCED ? "auto" : "smooth"}); };
  $("#mps", mp).onclick = () => { history.go(-Math.max(1, navDepth())); setTimeout(() => { if (ST.view !== "props") { ST.view = "props"; save(); tabbar(); renderList(); } const q = $("#q"); if (q) q.focus(); }, 480); };
  $("#mpm", mp).onclick = leagueSheet;
  $("#mpsh", mp).onclick = () => { const url = location.href; if (navigator.share) navigator.share({title: `${p.player} vs ${p.opp}`, url: url}).catch(() => {}); else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => toast("Link copied")); };
  $("#mpi", mp).onclick = () => openSheet(`<h2 id="sht">Ranks</h2>
    <div class="kv"><span>Teams ranked</span><b>${c.teams || "—"}</b></div>
    <div class="kv"><span>${esc(p.opp || "")} games this season</span><b>${c.rank_n != null ? c.rank_n : c.opp_games || 0}</b></div>
    <div class="kv"><span>DvP</span><b>what starters at that spot did</b></div>
    <div class="kv"><span>Last season's weight</span><b>${c.rank_n != null ? Math.round(lastW(c.rank_n) * 100) + "%" : "—"}</b></div>
    <div class="kv"><span>1st</span><b>the toughest</b></div>
    <div class="acts"><button class="btn pri" id="mpi-ok">Done</button></div>`, s => { $("#mpi-ok", s).onclick = closeSheet; });
  guardCard();
  if (AST_M.has(p.market)) zoneCard("ast");
  if (REB_M.has(p.market)) zoneCard("reb");
  refCard();
  if (SHOT_M.has(p.market)) shotLoad(D.season).then(j => {   // this season once the opponent has 10 games, else last season
    if (!MUP || MUP.p !== p) return;
    const t = j && j.teams[p.opp];
    MUP.shSeason = t && t.gp >= 10 ? D.season : prevSeason(D.season);
    shotCard();
  });
  $$("[data-dd]", mp).forEach(sel => sel.onchange = () => {
    MUP[sel.dataset.dd] = sel.value; MUP.more = false;
    $("span", sel.parentNode).textContent = sel.options[sel.selectedIndex].text;
    vsTable();
  });
  muRailOn(mp);
  vsTable();
}
function vsTable() {
  if (SPORT === "nfl") return nflVsTable();
  if (SPORT === "nhl") return nhlVsTable();
  const el = $("#vst");
  if (!el || !MUP) return;
  if (!MUP.rows) { el.innerHTML = '<div class="vsk">' + '<div class="sk"></div>'.repeat(5) + "</div>"; return; }
  const all = MUP.rows.filter(r => r[5] === MUP.grp || ({G: ["PG", "SG"], F: ["SF", "PF"]}[MUP.grp] || []).indexOf(r[5]) >= 0), rows = all.slice(0, MUP.more ? 10 : 5), mk = MUP.mkt;
  if (!rows.length) { el.innerHTML = '<div class="empty"><b>No games</b></div>'; return; }
  const tr = r => {
    const v = statValue({pts: r[7], reb: r[8], ast: r[9], fg3m: r[10]}, mk), ln = (r[11] || {})[mk];
    const c = !ln || v === null ? "" : v > ln[0] ? "up" : v < ln[0] ? "dn" : "";
    const d = r[0].slice(5).split("-").map(Number).join("/");
    return `<tr data-g="${esc(r[1])}" data-t="${esc(r[2])}" data-pid="${r[3]}"><td>${esc(initialName(r[4]))}</td><td><span class="rsb ${c}">${c ? `<i class="${c}">${c === "up" ? "▲" : "▼"}</i>` : ""}${v === null ? "–" : v}</span></td>
      <td${ln ? "" : ' class="nil"'}>${ln ? ln[0] : "–"}</td><td${ln ? "" : ' class="nil"'}>${ln ? american(ln[1]) : "–"}</td><td class="cd"><b>${esc(r[2])}</b> ${d}</td></tr>`;
  };
  // the last ten at a glance: their average, and how many beat the line they had
  const xs = all.slice(0, 10).map(r => [statValue({pts: r[7], reb: r[8], ast: r[9], fg3m: r[10]}, mk), (r[11] || {})[mk]]).filter(x => x[0] !== null), wl = xs.filter(x => x[1]);
  const sum = !xs.length || mk === "double_double" ? "" : `<div class="mpx mpsm">${muTile(`Last ${xs.length} average`, r1(xs.reduce((a, x) => a + x[0], 0) / xs.length))}${
    muTile("Went over their line", wl.length ? `${wl.filter(x => x[0] > x[1][0]).length} of ${wl.length}` : "")}</div>`;
  el.innerHTML = `${sum}<table class="vs"><colgroup><col style="width:35.5%"><col style="width:16%"><col style="width:15.5%"><col style="width:16%"><col></colgroup>
    <thead><tr><th>PLAYER</th><th>RESULT</th><th>LINE</th><th>ODDS</th><th>DATE</th></tr></thead><tbody>${rows.map(tr).join("")}</tbody></table>
    ${all.length > 5 ? `<button class="vsm" id="vsm" aria-expanded="${MUP.more}">${MUP.more ? "Less Results" : "More Results"}${ICON.down}</button>` : ""}`;
  const m = $("#vsm", el); if (m) m.onclick = () => { MUP.more = !MUP.more; resize(el, vsTable); };
  $$("tr[data-g]", el).forEach(t => { t.onclick = () => boxSheet(t.dataset.g, t.dataset.t, {market: mk, pid: +t.dataset.pid});
    t.onpointerdown = () => boxGet(t.dataset.g).catch(() => {}); });
}
// ── the shot chart (docs/shots/{season}.json, nba_shots): the six zones on a half court, the player's shooting or
// what the opponent allows, each zone shaded against the league's FG% there (green = better for the shooter); then the
// zones where the opponent gives up the most points a game over the league's average, beside how often he shoots there
const SHOTS = new Map();
function shotLoad(season) {
  if (!SHOTS.has(season)) SHOTS.set(season, getf(`shots/${encodeURIComponent(season)}.json`).then(r => r.ok ? r.json() : null).catch(() => null));
  return SHOTS.get(season);
}
const prevSeason = s => (+s.slice(0, 4) - 1) + "-" + s.slice(2, 4);
const SH_Z = ["Restricted Area", "Paint", "Mid-Range", "Left Corner 3", "Right Corner 3", "Above the Break 3"];
const SH_PTS = [2, 2, 2, 3, 3, 3];
// a half court to scale, basket at the top (court units: 10 a foot, the NBA's shot coordinates)
const SH_R3 = 237.5, SH_CX = 220, SH_CY = Math.sqrt(SH_R3 * SH_R3 - SH_CX * SH_CX), SH_B = -47.5, SH_BOT = 300;
const SH_PATH = [
  "M0,-40A40,40 0 1 1 0,40A40,40 0 1 1 0,-40Z",
  `M-80,${SH_B}H80V142.5H-80Z M0,-40A40,40 0 1 0 0,40A40,40 0 1 0 0,-40Z`,
  `M-${SH_CX},${SH_B}V${SH_CY}A${SH_R3},${SH_R3} 0 0 0 ${SH_CX},${SH_CY}V${SH_B}Z M-80,${SH_B}V142.5H80V${SH_B}Z`,
  `M-250,${SH_B}H-${SH_CX}V${SH_CY}H-250Z`,
  `M${SH_CX},${SH_B}H250V${SH_CY}H${SH_CX}Z`,
  `M-250,${SH_CY}H-${SH_CX}A${SH_R3},${SH_R3} 0 0 0 ${SH_CX},${SH_CY}H250V${SH_BOT}H-250Z`];
const SH_LAB = [[0, 6], [0, 104], [0, 186], [-232, 40], [232, 40], [0, 268]];      // the corners' a little in: "10%" fits
const SH_LINES = '<g class="shl"><path d="M-250,-47.5H250"/><path d="M-80,-47.5V142.5H80V-47.5"/><path d="M-60,142.5A60,60 0 0 0 60,142.5"/>' +
  `<path d="M-${SH_CX},-47.5V${SH_CY}A${SH_R3},${SH_R3} 0 0 0 ${SH_CX},${SH_CY}V-47.5"/><path d="M-30,-7.5H30"/><circle cx="0" cy="0" r="7.5"/>` +
  '<path d="M-40,0A40,40 0 0 0 40,0"/></g>';
// the six zones shaded, the court's lines, each zone's number and the line under it; zs: [{fill, t, sub}] in SH_Z's order.
// The Matchup view adds subCls (the line's colour), hi (his spot: a blue outline over the lines) and star (★ by the number)
const SH_STAR = [[0, -17], [-48, 104], [-48, 186], [-232, 17], [232, 17], [-48, 268]];
const zoneMarks = zs => zs.map((z, k) => `<path d="${SH_PATH[k]}" fill="${z.fill}" fill-rule="evenodd"/>`).join("") + SH_LINES +
  zs.map((z, k) => z.hi ? `<path d="${SH_PATH[k]}" class="shhi" fill-rule="evenodd"/>` : "").join("") +
  zs.map((z, k) => `<text x="${SH_LAB[k][0]}" y="${SH_LAB[k][1]}" class="shv${k === 3 || k === 4 ? " sm" : ""}">${z.t}</text>` +
    (z.sub ? `<text x="${SH_LAB[k][0]}" y="${SH_LAB[k][1] + (k === 3 || k === 4 ? 19 : 23)}" class="shs${z.subCls ? " " + z.subCls : ""}">${esc(z.sub)}</text>` : "") +
    (z.star ? `<text x="${SH_STAR[k][0]}" y="${SH_STAR[k][1]}" class="shst">★</text>` : "")).join("");
// the Matchup view's box over the court: the verdict for the side shown, then where the defense gives up the most (and
// how much of his is there) and where he goes the most (and what the defense gives up there), the NFL field's read
const SH_PLACE = ["the restricted area", "the paint", "mid-range", "the left corner", "the right corner", "above the break"];
function courtBox(R, over, opp, nm, lines, empty) {
  const v = {main: over ? `★ His main spot is soft for ${esc(opp)}` : `★ ${esc(opp)} defends his main spot well`,
    one: over ? `★ One of his spots is soft for ${esc(opp)}` : `★ ${esc(opp)} defends one of his spots well`,
    warn: over ? `⚠ His main spot is one ${esc(opp)} defends well` : `⚠ His main spot is soft for ${esc(opp)}`,
    none: "No clear edge", empty: esc(empty)}[R.verdict];
  const c = R.verdict === "main" || R.verdict === "one" ? "g" : R.verdict === "warn" ? "r" : "n";
  return `<div class="frd v-${c}"><b>${v}</b>${R.softest !== null ? `<p><em>${esc(opp)} gives up the most:</em> ${lines.soft(R.softest)}</p>` : ""}` +
    (R.busiest !== null && R.busiest !== R.softest ? `<p><em>${esc(nm)} ${lines.verb}:</em> ${lines.busy(R.busiest)}</p>` : "") + "</div>";
}
// the key under it: the shading for the side shown, his spot, the star
const courtKey = (over, opp, noun, small) => `<div class="fkey"><span><i class="kg"></i>${esc(opp)} gives up ${over ? "more" : "less"} than avg</span><span><i class="kr"></i>${over ? "less" : "more"}</span>` +
  `<span><i class="kb"></i>his spot (15%+ of his ${noun})</span><span><b class="kst">★</b>he's ${over ? "above" : "below"} avg there too</span></div>` +
  `<div class="fkey s">Big number: his share of ${noun} · small: ${small}</div>`;
// each player's shots, for the dots (docs/shots/p/{pid}.json, nba_shots): {s: {season: [x, y, made, ...]}}
const SHOTP = new Map();
function shotDots(pid) {
  if (!SHOTP.has(pid)) SHOTP.set(pid, getf(`shots/p/${pid}.json`).then(r => r.ok ? r.json() : null).catch(() => null));
  return SHOTP.get(pid);
}
const pctOf = z => z && z[1] ? z[0] / z[1] : null;
function shFill(d) {                                   // d = FG% minus the league's, in points: green above, red below
  if (d === null) return "#191919";
  const a = Math.min(1, Math.abs(d) / 12);
  return d >= 0 ? `rgba(40,218,142,${(.12 + .5 * a).toFixed(3)})` : `rgba(255,69,58,${(.12 + .5 * a).toFixed(3)})`;
}
const SH_MIN = 15, SH_SOFT = 2;                         // the star: his shots in a zone to judge him; FG% points
function shotCard() {
  const el = $("#shc");
  if (!el || !MUP || !MUP.shSeason) return;
  const p = MUP.p, season = MUP.shSeason, view = MUP.shView || "m";
  const dotsOn = view === "player" && MUP.shMode !== "zones";
  Promise.all([shotLoad(season), dotsOn ? shotDots(p.pid) : null]).then(([j, dots]) => {
    if (!MUP || MUP.p !== p || MUP.shSeason !== season) return;
    const t = j && j.teams[p.opp], me = j && j.players[String(p.pid)];
    if (!j || !t) { el.innerHTML = '<div class="shh">SHOT CHART</div><div class="empty"><b>No shot data</b></div>'; return; }
    const lg = j.league.map(pctOf), opp = t.opp, def = view === "def", mu = view === "m", over = ST.side !== "under";
    // ranks among the teams by the FG% they allow in each zone: 1st = the lowest (the toughest), as the other ranks
    const all = Object.values(j.teams), rk = k => 1 + all.filter(x => pctOf(x.opp[k]) < pctOf(opp[k])).length;
    const zs = SH_Z.map((_, k) => {
      const z = def ? opp[k] : me && me[k], f = pctOf(z);
      return {f: f, d: f === null || lg[k] === null ? null : (f - lg[k]) * 100, sub: def ? (opp[k][1] ? ord(rk(k)) : "") : z && z[1] ? `${z[0]}/${z[1]}` : ""};
    });
    // the Matchup view: his share of his shots in each zone over the FG% the defense allows there against the league's,
    // his spots outlined, a star where he also shoots at or over the league there (SH_MIN shots) and the defense allows
    // SH_SOFT points more (the over; less and under for the under), beyond one standard error of its attempts
    const nsh = me ? me.reduce((a, z) => a + z[1], 0) : 0, allowed = k => pctOf(opp[k]);
    const rd = SH_Z.map((_, k) => { const f = allowed(k), l = lg[k], m = me && me[k], mf = pctOf(m), ok = f !== null && l > 0 && l < 1;
      return {sh: nsh ? m[1] / nsh : 0, me: m && m[1] >= SH_MIN && mf !== null && l !== null ? mf - l : null,
        d: ok ? (f - l) * 100 : null, z: ok ? (f - l) / Math.sqrt(l * (1 - l) / opp[k][1]) : null}; });
    const R = courtRead(rd, ST.side, SH_SOFT, 1), last = lastName(p.player), pc = x => Math.round(x * 100) + "%";
    const pt = x => signed(Math.round(x), 0), gap = k => `${pt(rd[k].d)} vs avg`, fgOf = k => me && me[k][1] ? `, ${pc(pctOf(me[k]))} FG` : "";
    const box = mu ? courtBox(R, over, p.opp, last, {verb: "shoots most",
      soft: k => `${SH_PLACE[k]}, ${pc(allowed(k))} allowed (${gap(k)}, ${ord(rk(k))}).${nsh ? ` ${esc(last)}: ${pc(rd[k].sh)} of his shots there${fgOf(k)}.` : ""}`,
      busy: k => `${SH_PLACE[k]}, ${pc(rd[k].sh)} of his shots${fgOf(k)}.${allowed(k) !== null ? ` ${esc(p.opp)} there: ${pc(allowed(k))} allowed (${gap(k)}).` : ""}`},
      `No shots for ${last} in ${season.slice(0, 4)}`) : "";
    // the dots: every shot he took, made (green) over missed (red rings); the zones keep only their faint lines
    const pts = dotsOn && dots && dots.s[season] || [];
    const dotSvg = () => { const miss = [], make = [];
      for (let i = 0; i + 2 < pts.length; i += 3) (pts[i + 2] ? make : miss).push(`<circle cx="${pts[i]}" cy="${pts[i + 1]}" r="4.6"/>`);
      return `<g class="shm">${miss.join("")}</g><g class="shk2">${make.join("")}</g>`; };
    const court = `<svg class="shct" viewBox="-252 -50 504 352" role="img" aria-label="${def ? esc(p.opp) + " defense" : mu ? esc(p.player) + " vs " + esc(p.opp) : esc(p.player)} ${dotsOn ? "shots" : "by zone"}, ${esc(season)}"><defs><clipPath id="shclip"><rect x="-250" y="-47.5" width="500" height="347.5"/></clipPath></defs>` +
      (dotsOn ? `<rect x="-250" y="-47.5" width="500" height="347.5" fill="#131313"/>${SH_PATH.map(d => `<path d="${d}" fill="none" class="shz" fill-rule="evenodd"/>`).join("")}${SH_LINES}<g clip-path="url(#shclip)">${dotSvg()}</g>`
      : mu ? zoneMarks(rd.map((z, k) => ({fill: shFill(z.d === null ? null : over ? z.d : -z.d), t: nsh ? pc(z.sh) : "–", sub: z.d === null ? "" : pt(z.d),
          subCls: z.d === null || Math.abs(z.d) < 1 ? "" : (z.d > 0) === over ? "up" : "dn", hi: R.his[k], star: R.star[k]})))
      : zoneMarks(zs.map(z => ({fill: shFill(z.d), t: z.f === null ? "–" : Math.round(z.f * 100) + "%", sub: z.sub})))) + "</svg>";
    const made = (() => { let m = 0; for (let i = 2; i < pts.length; i += 3) m += pts[i]; return m; })(), att = pts.length / 3;
    // where the opponent gets scored on: points a game it allows in each zone over the league's average for a team
    const games = all.reduce((a, x) => a + x.gp, 0) || 1, mine = me ? me.reduce((a, z) => a + z[1], 0) : 0;
    const rows = SH_Z.map((nm, k) => ({nm: nm, k: k, d: t.gp ? opp[k][0] * SH_PTS[k] / t.gp - j.league[k][0] * SH_PTS[k] / games : null}))
      .filter(r => r.d !== null).sort((a, b) => b.d - a.d);
    el.innerHTML = `<div class="shh"><span class="av">${head(p.pid)}</span><b>SHOT CHART</b>${logo(p.opp, "shl0")}</div>
      <div class="seg" role="group" aria-label="View"><span class="pill2"></span>${[["m", "Matchup"], ["player", last], ["def", p.opp + " D"]].map(([k, l]) => `<button data-shv="${k}" aria-pressed="${view === k}">${esc(l)}</button>`).join("")}</div>
      <div class="shy" role="group" aria-label="Season">${[D.season, prevSeason(D.season)].map(s => `<button class="chip" data-shs="${s}" aria-pressed="${s === season}">${s.slice(0, 4)}</button>`).join("")}
        ${def ? `<span>${t.gp} games</span>` : mu ? `<span>${nsh} shots · ${esc(p.opp)} ${t.gp} games</span>` : `<span class="shmd" role="group" aria-label="Show">${[["shots", "Shots"], ["zones", "Zones"]].map(([k, l]) => `<button class="chip" data-shm="${k}" aria-pressed="${(MUP.shMode || "shots") === k}">${l}</button>`).join("")}</span>`}</div>
      ${box}${court}
      ${mu ? courtKey(over, p.opp, "shots", `${esc(p.opp)}'s FG% allowed vs avg, in points`) : dotsOn ? `<div class="shk"><span><b class="d1"></b>Made ${made}</span><span><b class="d0"></b>Missed ${att - made}</span><span>${att ? Math.round(made / att * 100) + "% of " + att : "No shots"}</span></div>`
        : `<div class="shk"><span>Below league avg</span><i></i><span>Above</span></div>`}
      <h3 class="shw">Where ${esc(p.opp)} gets scored on</h3>
      ${rows.map(r => { const z = me && me[r.k];
        return `<div class="kv shr"><span>${r.nm}<small>${z && z[1] ? Math.round(z[1] / mine * 100) + "% of his shots" : "no shots"}</small></span>
          <b><em class="${r.d > 0 ? "up" : "dn"}">${r.d > 0 ? "+" : ""}${r.d.toFixed(1)} pts/g</em><small>${opp[r.k][1] ? Math.round(pctOf(opp[r.k]) * 100) + "% allowed" : "–"}</small></b></div>`; }).join("")}`;
    const seg = $(".seg", el);
    slide(seg, true);
    $$("[data-shv]", el).forEach(b => b.onclick = () => { if (view !== b.dataset.shv) { MUP.shView = b.dataset.shv; shotCard(); } });
    $$("[data-shs]", el).forEach(b => b.onclick = () => { if (MUP.shSeason !== b.dataset.shs) { MUP.shSeason = b.dataset.shs; shotCard(); } });
    $$("[data-shm]", el).forEach(b => b.onclick = () => { if ((MUP.shMode || "shots") !== b.dataset.shm) { MUP.shMode = b.dataset.shm; shotCard(); } });
  });
}
// ── who guards him (docs/matchups/{pid}.json, nba_defmatch: NBA.com's tracking matchups): the opponent's players now
// (the player index) who have guarded him, most possessions first; possessions, points, FG and 3PT in them; the season
// with the most possessions against them first; a row opens the defender ──
const MATCHC = new Map();
function matchLoad(pid) {
  if (!MATCHC.has(pid)) MATCHC.set(pid, getf(`matchups/${pid}.json`).then(r => r.ok ? r.json() : null).catch(() => null));
  return MATCHC.get(pid);
}
function guardCard() {
  const el = $("#wgd");
  if (!el || !MUP) return;
  const p = MUP.p;
  Promise.all([matchLoad(p.pid), playerIndex()]).then(([m, pl]) => {
    if (!MUP || MUP.p !== p) return;
    const roster = new Set(pl.filter(r => r[2] === p.opp).map(r => r[0])), s = (m && m.s) || {};
    const vs = season => (s[season] || []).filter(r => roster.has(r[0]));
    const poss = season => vs(season).reduce((a, r) => a + r[3], 0);
    if (!MUP.gSeason) MUP.gSeason = poss(D.season) >= poss(prevSeason(D.season)) ? D.season : prevSeason(D.season);
    const rows = vs(MUP.gSeason), pc = (m_, a) => a ? Math.round(m_ / a * 100) + "%" : "–";
    const head_ = `<div class="shh"><span class="av">${head(p.pid)}</span><b>WHO GUARDS HIM</b>${logo(p.opp, "shl0")}</div>
      <div class="shy" role="group" aria-label="Season">${[D.season, prevSeason(D.season)].map(x => `<button class="chip" data-gs="${x}" aria-pressed="${x === MUP.gSeason}">${x.slice(0, 4)}</button>`).join("")}
        <span>${rows.length ? Math.round(poss(MUP.gSeason)) + " possessions" : ""}</span></div>`;
    el.innerHTML = head_ + (rows.length ? `<table class="vs"><colgroup><col style="width:38%"><col style="width:14%"><col style="width:12%"><col style="width:20%"><col></colgroup>
      <thead><tr><th>DEFENDER</th><th>POSS</th><th>PTS</th><th>FG</th><th>3PT</th></tr></thead>
      <tbody>${rows.slice(0, 8).map(r => `<tr data-vp="${r[0]}"><td>${esc(initialName(r[1]))}</td><td>${Math.round(r[3])}</td><td>${Math.round(r[4])}</td>
        <td>${Math.round(r[5])}/${Math.round(r[6])} <small>${pc(r[5], r[6])}</small></td><td>${Math.round(r[7])}/${Math.round(r[8])}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty"><b>No matchups vs ${esc(p.opp || "")} yet</b></div>`);
    $$("[data-gs]", el).forEach(b => b.onclick = () => { if (MUP.gSeason !== b.dataset.gs) { MUP.gSeason = b.dataset.gs; guardCard(); } });
    $$("tr[data-vp]", el).forEach(t => t.onclick = () => openPlayer(+t.dataset.vp));
  });
}
// ── player filters ──
function activeFilters(without) {
  const out = [];
  SEGS.forEach(([k, , opts]) => { if (DT[k] !== null) out.push({key: k, label: opts.find(o => o[0] === DT[k])[1] + (k === "rest" && SPORT !== "nfl" ? " rest" : "")}); });
  allRanges().forEach(([k, , abbr]) => { const r = DT.ranges[k]; if (r) out.push({key: "r:" + k, label: `${abbr} ${r[0]}–${r[1]}`}); });
  without.forEach(w => { if (DT.without[w.key]) out.push({key: "w:" + w.key, label: "Without " + w.name.split(" ").slice(-1)[0]}); });
  return out;
}
function clearFilter(k) {
  if (k.startsWith("r:")) delete DT.ranges[k.slice(2)];
  else if (k.startsWith("w:")) delete DT.without[k.slice(2)];
  else DT[k] = null;
}
function bounds(logs, k) {
  const v = logs.map(l => l[k]).filter(x => x !== null && x !== undefined);
  return v.length ? [Math.floor(Math.min(...v)), Math.ceil(Math.max(...v))] : null;
}
// the With / Without rows: each teammate (out tonight tagged), his games beside and without him, Any / With / W/O
function mateRows(p, logs, without, dr) {
  const rep = ((D.inj_report || {})[gameOf(p.gid).date + "|" + p.team] || {}).players || [], mine = logs.filter(l => l.team === p.team);
  return matesAll(p, without).map(m => {
    const e = rep.find(x => x.pid === +m.key), v = dr.with[m.key] ? "w" : dr.without[m.key] ? "o" : "";
    const nw = mine.filter(l => m.played.indexOf(l.gid) >= 0).length, no = mine.filter(l => l.date >= m.since && m.played.indexOf(l.gid) < 0).length;
    const cnt = (m.mpg != null ? (+m.mpg).toFixed(1) + (SPORT === "nhl" ? " TOI · " : SPORT === "nfl" ? " SNAP% · " : " MPG · ") : "") + `${nw} with · ${no} w/o`;
    return `<div class="mrr"><span class="av mav">${head(+m.key)}</span><div class="mrn"><b${fitw(m.name, VW - 232 - (e && INJ_C[e.status] ? 42 : 0), 15, 600)}>${esc(m.name)}${e && INJ_C[e.status] ? `<span class="tg ${INJ_C[e.status]}">${INJ_S[e.status]}</span>` : ""}</b>
      <small${fitw(cnt, VW - 232, 12, 400, 60)}>${cnt}</small>${VIEWS.some(v => v[0] === "wowy") ? `<button class="lk wyk" data-wy="${m.key}">On/off ›</button>` : ""}</div>
      <div class="seg mseg" role="group" aria-label="${esc(m.name)}">${[["", "Any"], ["w", "With"], ["o", "W/O"]].map(([k, t]) =>
        `<button data-mk2="${m.key}" data-mv="${k}" aria-pressed="${v === k}">${t}</button>`).join("")}</div></div>`;
  }).join("");
}
function bindMates(s, dr, upd) {
  $$("[data-wy]", s).forEach(b => b.onclick = () => toWowy(PX.p, +b.dataset.wy));
  $$("[data-mk2]", s).forEach(b => b.onclick = () => {
    const k = b.dataset.mk2, v = b.dataset.mv;
    delete dr.with[k]; delete dr.without[k];
    if (v === "w") dr.with[k] = true; else if (v === "o") dr.without[k] = true;
    $$(`[data-mk2="${k}"]`, s).forEach(x => x.setAttribute("aria-pressed", x === b)); upd();
  });
}
function mateSheet(p, logs, without) {
  const dr = {with: Object.assign({}, DT.with), without: Object.assign({}, DT.without)};
  const count = () => windowed(filterLogs(logs, chartF(p, gameOf(p.gid), p.ctx || {}, without, dr)), DT.win, D.season, p.opp).length;
  openSheet(`<h2 id="sht">With / Without</h2>${mateRows(p, logs, without, dr)}
    <div class="acts stk"><button class="btn" id="ms-reset">Reset</button><button class="btn pri" id="ms-ok"></button></div>`, s => {
    const upd = () => { const n = count(); $("#ms-ok", s).textContent = `Show ${n} game${n === 1 ? "" : "s"}`; };
    bindMates(s, dr, upd);
    $("#ms-reset", s).onclick = () => { DT.with = {}; DT.without = {}; closeSheet(); updateProp(); };
    $("#ms-ok", s).onclick = () => { DT.with = dr.with; DT.without = dr.without; closeSheet(); updateProp(); };
    upd();
  });
}
function playerFilters(p, logs, without) {
  const dr = {home: DT.home, starter: DT.starter, result: DT.result, rest: DT.rest, cup: DT.cup, ranges: Object.assign({}, DT.ranges),
              without: Object.assign({}, DT.without), with: Object.assign({}, DT.with)};
  const count = () => windowed(filterLogs(logs, chartF(p, gameOf(p.gid), p.ctx || {}, without, dr)), cupWin(DT.cup, dr.cup).win, D.season, p.opp).length;
  const rng = allRanges().filter(([k]) => forMarket(k, p.market)).map(([k, lab]) => {
    const b = rangeEnds(p, logs, k);
    if (!b || b[0] === b[1]) return "";
    const cur = dr.ranges[k] || b;
    return `<div class="rg" data-rk="${k}" data-lo="${b[0]}" data-hi="${b[1]}"><div class="rg-h"><span>${lab}</span><b class="rv">${cur[0]} – ${cur[1]}</b></div>
      <div class="dual2"><div class="fil"></div>${thumbs(lab, b)}</div><div class="rp-b">${endLabs(k, b)}</div></div>`;
  }).join("");
  const segs = SEGS.filter(([k]) => k !== "cup" || hasCup(logs)).map(([k, lab, opts]) => `<div class="sg"><span>${lab}</span><div class="seg" role="group" aria-label="${lab}">${opts.map(([v, t]) =>
    `<button data-sk="${k}" data-sv="${v === null ? "" : v}" aria-pressed="${dr[k] === v}">${t}</button>`).join("")}</div></div>`).join("");
  const mr = mateRows(p, logs, without, dr), wo = mr ? `<div class="sg"><span>With / Without</span></div>${mr}` : "";
  openSheet(`<h2 id="sht">Filter ${esc(p.player.split(" ").slice(-1)[0])}'s games</h2>${rng}${segs}${wo}
    <div class="acts stk"><button class="btn" id="pf-reset">Reset</button><button class="btn pri" id="pf-ok"></button></div>`, s => {
    const upd = () => { const n = count(); $("#pf-ok", s).textContent = `Show ${n} game${n === 1 ? "" : "s"}`; };
    $$(".rg", s).forEach(g => {
      const k = g.dataset.rk, lo = +g.dataset.lo, hi = +g.dataset.hi, fil = $(".fil", g), rv = $(".rv", g);
      dualRange($(".dual2", g), lo, hi, dr.ranges[k] || [lo, hi], 13, (v, fl, fr) => {
        fil.style.left = `calc(4px + (100% - 26px) * ${fl})`; fil.style.right = `calc(4px + (100% - 26px) * ${fr})`;
        rv.textContent = `${v[0]} – ${v[1]}`;
        if (v[0] === lo && v[1] === hi) delete dr.ranges[k]; else dr.ranges[k] = v.slice();
        upd();
      }, () => {});
    });
    $$("[data-sk]", s).forEach(b => b.onclick = () => {
      const k = b.dataset.sk, raw = b.dataset.sv, v = raw === "" ? null : raw === "true" ? true : raw === "false" ? false : raw;
      dr[k] = v; $$(`[data-sk="${k}"]`, s).forEach(x => x.setAttribute("aria-pressed", x === b)); upd();
    });
    bindMates(s, dr, upd);
    $("#pf-reset", s).onclick = () => { const was = DT.cup; Object.assign(DT, {home: null, starter: null, blow: null, fav: null, wind: null, result: null, rest: null, cup: null, ranges: {}, without: {}, with: {}, def: false, open: {}, ovs: []}); cupWindow(was); closeSheet(); updateProp(); };
    $("#pf-ok", s).onclick = () => { const was = DT.cup; Object.assign(DT, {home: dr.home, starter: dr.starter, result: dr.result, rest: dr.rest, cup: dr.cup, ranges: dr.ranges, without: dr.without, with: dr.with}); cupWindow(was); closeSheet(); updateProp(); };
    upd();
  });
}
// ── three sports, one page: the league button steps through the NBA (nba_props.json, nba_research), the NFL
// (nfl_props.json, nfl_research) and the NHL (nhl_props.json, nhl_research). Each sport's tables (markets, filters,
// teams, faces) are bound by useSport; each keeps where you were in it, and its data stays in memory, so a switch back
// is instant ──
let SPORT = "nba", SWITCHING = false, HASH_USED = false;
const SPORTS = ["nba", "nfl", "nhl"], nextSport = sp => SPORTS[(SPORTS.indexOf(sp) + 1) % SPORTS.length];
const DATA = {nba: null, nfl: null, nhl: null}, LASTMOD = {}, SPORT_ST = {}, KEPT = {};   // KEPT: a sport's [data, rows, rates] while away
const dataUrl = sp => (sp || SPORT) + "_props.json";
const LS = k => SPORT === "nba" ? k : k + "_" + SPORT;      // favorites, recents and combos are kept per sport
const NBA_CFG = {ORDER, NAME, RANGES, OVL, RANGE_FOR, SEGS, logo, heroSrc, head, MKT_TABS, VIEWS, TEAMS, POSN, TAB_ORDER, TAB,
                 GRPN, MU_GROUP, VS_GRP, ROLE_ST, ROLE_TH, MARKET_PARTS};
// code: [name, color, ESPN's code]
const NFL_TEAMS = {ARI: ["Arizona Cardinals", "#97233F", "ari"], ATL: ["Atlanta Falcons", "#A71930", "atl"], BAL: ["Baltimore Ravens", "#241773", "bal"],
  BUF: ["Buffalo Bills", "#00338D", "buf"], CAR: ["Carolina Panthers", "#0085CA", "car"], CHI: ["Chicago Bears", "#0B162A", "chi"],
  CIN: ["Cincinnati Bengals", "#FB4F14", "cin"], CLE: ["Cleveland Browns", "#311D00", "cle"], DAL: ["Dallas Cowboys", "#003594", "dal"],
  DEN: ["Denver Broncos", "#FB4F14", "den"], DET: ["Detroit Lions", "#0076B6", "det"], GB: ["Green Bay Packers", "#203731", "gb"],
  HOU: ["Houston Texans", "#03202F", "hou"], IND: ["Indianapolis Colts", "#002C5F", "ind"], JAX: ["Jacksonville Jaguars", "#006778", "jax"],
  KC: ["Kansas City Chiefs", "#E31837", "kc"], LV: ["Las Vegas Raiders", "#000000", "lv"], LAC: ["Los Angeles Chargers", "#0080C6", "lac"],
  LAR: ["Los Angeles Rams", "#003594", "lar"], MIA: ["Miami Dolphins", "#008E97", "mia"], MIN: ["Minnesota Vikings", "#4F2683", "min"],
  NE: ["New England Patriots", "#002244", "ne"], NO: ["New Orleans Saints", "#9F8958", "no"], NYG: ["New York Giants", "#0B2265", "nyg"],
  NYJ: ["New York Jets", "#125740", "nyj"], PHI: ["Philadelphia Eagles", "#004C54", "phi"], PIT: ["Pittsburgh Steelers", "#101820", "pit"],
  SF: ["San Francisco 49ers", "#AA0000", "sf"], SEA: ["Seattle Seahawks", "#002244", "sea"], TB: ["Tampa Bay Buccaneers", "#D50A0A", "tb"],
  TEN: ["Tennessee Titans", "#4B92DB", "ten"], WAS: ["Washington Commanders", "#5A1414", "wsh"]};
const NFL_ORDER = ["pass_yds", "rush_yds", "rec_yds", "rec", "anytime_td", "pass_tds", "rush_rec_yds", "pass_att", "pass_comp", "pass_int",
                   "rush_att", "long_rec", "long_rush", "long_comp", "pass_rush_yds", "kick_pts", "fg_made", "sacks"];
const REC_M = ["rec", "rec_yds", "long_rec", "rush_rec_yds", "anytime_td"], RUSH_M = ["rush_yds", "rush_att", "long_rush", "rush_rec_yds", "anytime_td", "pass_rush_yds"],
      PASS_M = ["pass_yds", "pass_tds", "pass_att", "pass_comp", "pass_int", "long_comp", "pass_rush_yds"];
const espnHead = (id, big) => id ? (big ? `https://a.espncdn.com/i/headshots/nfl/players/full/${id}.png`
  : `https://a.espncdn.com/combiner/i?img=/i/headshots/nfl/players/full/${id}.png&w=130&h=95`) : "";
function nflHead(pid, big) {                                  // ESPN's photo by his ESPN id, else nflverse's
  const pl = D && D.players[String(pid)], id = (pl && pl.espn) || (D && D.heads && D.heads[String(pid)]);
  return id ? espnHead(id, big) : (pl && pl.headshot) || "";
}
const NFL_CFG = {
  ORDER: NFL_ORDER, TAB_ORDER: NFL_ORDER, MKT_TABS: ["live"].concat(NFL_ORDER, "stale"),
  NAME: {pass_yds: "Passing Yards", pass_tds: "Passing TDs", pass_att: "Pass Attempts", pass_comp: "Completions", pass_int: "Interceptions",
         long_comp: "Longest Completion", rush_yds: "Rushing Yards", rush_att: "Rush Attempts", long_rush: "Longest Rush", rec: "Receptions",
         rec_yds: "Receiving Yards", long_rec: "Longest Reception", rush_rec_yds: "Rush + Rec Yards", pass_rush_yds: "Pass + Rush Yards",
         anytime_td: "Anytime TD", kick_pts: "Kicking Points", fg_made: "Field Goals Made", sacks: "Sacks"},
  TAB: {live: "Live", stale: "Stale", pass_yds: "Pass Yds", pass_tds: "Pass TD", pass_att: "Pass Att", pass_comp: "Comp",
        pass_int: "INT", long_comp: "Long Comp", rush_yds: "Rush Yds", rush_att: "Carries", long_rush: "Long Rush", rec: "Rec", rec_yds: "Rec Yds",
        long_rec: "Long Rec", rush_rec_yds: "Rush+Rec", pass_rush_yds: "Pass+Rush", anytime_td: "TD", kick_pts: "Kick Pts", fg_made: "FG", sacks: "Sacks"},
  MARKET_PARTS: {pass_yds: ["pass_yds"], pass_tds: ["pass_tds"], pass_att: ["pass_att"], pass_comp: ["pass_comp"], pass_int: ["pass_int"],
                 long_comp: ["long_comp"], rush_yds: ["rush_yds"], rush_att: ["rush_att"], long_rush: ["long_rush"], rec: ["rec"], rec_yds: ["rec_yds"],
                 long_rec: ["long_rec"], rush_rec_yds: ["rush_yds", "rec_yds"], pass_rush_yds: ["pass_yds", "rush_yds"], anytime_td: ["td"],
                 kick_pts: ["kick_pts"], fg_made: ["fg_made"], sacks: ["sacks"]},
  RANGES: [["snap_pct", "Snap %", "Snap%"], ["targets", "Targets", "Targets"], ["rush_att", "Carries", "Carries"], ["pass_att", "Pass attempts", "Pass Att"],
           ["tgt_share", "Target share %", "Tgt%"], ["air_yds", "Air yards", "Air Yds"], ["rz_tgt", "Red-zone targets", "RZ Tgt"],
           ["rz_rush", "Red-zone carries", "RZ Car"], ["spr", "Team spread", "Spread"], ["tot", "Game total", "Total"], ["margin", "Team margin", "Margin"]],
  // overlays on the chart: the volume behind the stat (snap % and target share run to 100, so they only filter)
  OVL: {snap_pct: "snap %", targets: "targets", rush_att: "carries", pass_att: "pass attempts", tgt_share: "target share %", air_yds: "air yards",
        rz_tgt: "red-zone targets", rz_rush: "red-zone carries", spr: "spread", tot: "total", margin: "margin"},
  RANGE_FOR: {targets: REC_M, tgt_share: REC_M, air_yds: REC_M, rz_tgt: REC_M, rush_att: RUSH_M, rz_rush: RUSH_M, pass_att: PASS_M},
  SEGS: [["home", "Location", [[null, "Any"], [true, "Home"], [false, "Away"]]], ["result", "Result", [[null, "Any"], ["W", "Win"], ["L", "Loss"]]],
         ["rest", "Rest", [[null, "Any"], ["short", "Short week"], ["bye", "Off bye"]]]],
  VIEWS: [["props", "Props"], ["injuries", "Injuries"]],
  TEAMS: NFL_TEAMS,
  POSN: {QB: "Quarterback", RB: "Running Back", FB: "Fullback", WR: "Wide Receiver", TE: "Tight End", K: "Kicker", P: "Punter",
         DE: "Defensive End", DT: "Defensive Tackle", NT: "Nose Tackle", LB: "Linebacker", OLB: "Outside Linebacker", ILB: "Inside Linebacker",
         MLB: "Middle Linebacker", CB: "Cornerback", S: "Safety", SS: "Safety", FS: "Safety", DB: "Defensive Back", DL: "Defensive Line"},
  GRPN: {QB: "quarterbacks", RB: "running backs", WR: "wide receivers", TE: "tight ends", K: "kickers"},
  MU_GROUP: pos => ({QB: "QB", RB: "RB", FB: "RB", WR: "WR", TE: "TE", K: "K"})[pos],
  VS_GRP: [["QB", "QBs"], ["RB", "RBs"], ["WR", "WRs"], ["TE", "TEs"]],
  ROLE_ST: [["snap_pct", "Snaps", "% snaps", "SNAP%"], ["targets", "Targets", "tgt", "TGT"], ["rush_att", "Carries", "car", "CAR"],
            ["tgt_share", "Target Share", "% tgt", "TGT%"], ["rz", "Red Zone", "rz looks", "RZ"]],
  ROLE_TH: {snap_pct: 12, targets: 2.5, rush_att: 4, tgt_share: 7, rz: 1.5},
  logo: (t, c) => NFL_TEAMS[t] ? `<img class="${c || "lg"}" alt="" decoding="async" src="https://a.espncdn.com/combiner/i?img=/i/teamlogos/nfl/500${/^(LAR|NYJ|NYG)$/.test(t) ? "-dark" : ""}/${NFL_TEAMS[t][2]}.png&w=80&h=80">` : "",
  heroSrc: pid => nflHead(pid, true),
  head: pid => { const s = nflHead(pid); return `<img class="hs" alt="" loading="lazy" decoding="async" src="${esc(s)}" onerror="this.style.visibility='hidden'"${s ? "" : ' style="visibility:hidden"'}>`; },
};
const NFL_RCHIPS = ["snap_pct", "targets", "rush_att", "pass_att", "tgt_share", "air_yds", "rz_tgt", "rz_rush"];
// ── the NHL (nhl_props.json, nhl_research): hockey's tables. Its players and pages come from the payload, as the NFL's;
// its minutes are time on ice, so the NBA's minute-based pieces (live pace, rest, roles, rotation) read it as they are ──
// code: [name, color]
const NHL_TEAMS = {ANA: ["Anaheim Ducks", "#F47A38"], BOS: ["Boston Bruins", "#FFB81C"], BUF: ["Buffalo Sabres", "#003087"],
  CAR: ["Carolina Hurricanes", "#CE1126"], CBJ: ["Columbus Blue Jackets", "#002654"], CGY: ["Calgary Flames", "#D2001C"],
  CHI: ["Chicago Blackhawks", "#CF0A2C"], COL: ["Colorado Avalanche", "#6F263D"], DAL: ["Dallas Stars", "#006847"],
  DET: ["Detroit Red Wings", "#CE1126"], EDM: ["Edmonton Oilers", "#FF4C00"], FLA: ["Florida Panthers", "#C8102E"],
  LAK: ["Los Angeles Kings", "#111111"], MIN: ["Minnesota Wild", "#154734"], MTL: ["Montreal Canadiens", "#AF1E2D"],
  NJD: ["New Jersey Devils", "#CE1126"], NSH: ["Nashville Predators", "#FFB81C"], NYI: ["New York Islanders", "#00539B"],
  NYR: ["New York Rangers", "#0038A8"], OTT: ["Ottawa Senators", "#C52032"], PHI: ["Philadelphia Flyers", "#F74902"],
  PIT: ["Pittsburgh Penguins", "#FCB514"], SEA: ["Seattle Kraken", "#355464"], SJS: ["San Jose Sharks", "#006D75"],
  STL: ["St. Louis Blues", "#002F87"], TBL: ["Tampa Bay Lightning", "#002868"], TOR: ["Toronto Maple Leafs", "#00205B"],
  UTA: ["Utah Mammoth", "#6CACE4"], VAN: ["Vancouver Canucks", "#00205B"], VGK: ["Vegas Golden Knights", "#B4975A"],
  WPG: ["Winnipeg Jets", "#041E42"], WSH: ["Washington Capitals", "#C8102E"]};
const NHL_ORDER = ["points", "shots", "goals", "assists", "saves", "blocks", "ppp"];
const NHL_SK = ["points", "shots", "goals", "assists", "blocks", "ppp"];
const nhlHead = pid => { const pl = D && D.players[String(pid)]; return (pl && pl.headshot) || (D && D.heads && D.heads[String(pid)]) || ""; };
const NHL_CFG = {
  ORDER: NHL_ORDER, TAB_ORDER: NHL_ORDER, MKT_TABS: ["live"].concat(NHL_ORDER),
  NAME: {points: "Points", shots: "Shots on Goal", goals: "Goals", assists: "Assists", saves: "Saves", blocks: "Blocked Shots", ppp: "Power Play Points"},
  TAB: {live: "Live", points: "Points", shots: "SOG", goals: "Goals", assists: "Assists", saves: "Saves",
        blocks: "Blocks", ppp: "PPP"},
  MARKET_PARTS: {points: ["points"], shots: ["shots"], goals: ["goals"], assists: ["assists"], saves: ["saves"], blocks: ["blocks"], ppp: ["ppp"]},
  RANGES: [["min", "Time on ice", "TOI"], ["pp_min", "Power-play time on ice", "PP TOI"], ["shots", "Shots on goal", "SOG"],
           ["attempts", "Shot attempts", "Attempts"], ["shifts", "Shifts", "Shifts"], ["shot_share", "Team shot share %", "SOG%"],
           ["pp_share", "Team power-play time %", "PP%"], ["sa", "Shots against", "SA"], ["margin", "Team margin", "Margin"]],
  OVL: {min: "TOI", pp_min: "PP TOI", shots: "SOG", attempts: "shot attempts", shifts: "shifts", shot_share: "shot share %", pp_share: "PP time %",
        sa: "shots against"},
  RANGE_FOR: {pp_min: NHL_SK, shots: NHL_SK, attempts: NHL_SK, shifts: NHL_SK, shot_share: NHL_SK, pp_share: NHL_SK, sa: ["saves"]},
  SEGS: [["home", "Location", [[null, "Any"], [true, "Home"], [false, "Away"]]], ["result", "Result", [[null, "Any"], ["W", "Win"], ["L", "Loss"]]],
         ["rest", "Rest", [[null, "Any"], ["b2b", "B2B"], ["1", "1 day"], ["2+", "2+ days"]]]],
  VIEWS: [["props", "Props"], ["wowy", "WOWY"], ["injuries", "Injuries"]],
  TEAMS: NHL_TEAMS,
  POSN: {C: "Center", L: "Left Wing", R: "Right Wing", D: "Defenseman", G: "Goalie"},
  GRPN: {C: "centers", W: "wingers", D: "defensemen", G: "goalies"},
  MU_GROUP: pos => ({C: "C", L: "W", R: "W", D: "D", G: "G"})[pos],
  VS_GRP: [["C", "Centers"], ["W", "Wingers"], ["D", "Defensemen"], ["G", "Goalies"]],
  ROLE_ST: [["min", "TOI", "min", "TOI"], ["pp_min", "PP TOI", "pp min", "PP TOI"], ["shots", "Shots", "sog", "SOG"], ["attempts", "Attempts", "att", "ATT"],
            ["pp_share", "PP Share", "% of PP", "PP%"]],
  ROLE_TH: {min: 2.5, pp_min: 1, shots: 1, attempts: 1.5, pp_share: 20},
  logo: (t, c) => NHL_TEAMS[t] ? `<img class="${c || "lg"}" alt="" decoding="async" src="https://assets.nhle.com/logos/nhl/svg/${t}_dark.svg">` : "",
  heroSrc: pid => nhlHead(pid),
  head: pid => { const s = nhlHead(pid); return `<img class="hs" alt="" loading="lazy" decoding="async" src="${esc(s)}" onerror="this.style.visibility='hidden'"${s ? "" : ' style="visibility:hidden"'}>`; },
};
const NHL_RCHIPS = ["min", "pp_min", "shots", "attempts", "shifts", "shot_share", "pp_share", "sa"];
// overlays always on their own scale (percentages, betting lines, the margin), and the signed ones (labelled +/-)
const OWN_OV = new Set(["snap_pct", "tgt_share", "spr", "tot", "margin", "shot_share", "pp_share"]), SIGNED_OV = new Set(["spr", "margin"]);
function useSport(sp) {
  const c = sp === "nfl" ? NFL_CFG : sp === "nhl" ? NHL_CFG : NBA_CFG;
  ({ORDER, NAME, RANGES, OVL, RANGE_FOR, SEGS, logo, heroSrc, head, MKT_TABS, VIEWS, TEAMS, POSN, TAB_ORDER, TAB, GRPN, MU_GROUP, VS_GRP, ROLE_ST, ROLE_TH} = c);
  MARKET_PARTS = c.MARKET_PARTS;
  SPORT = sp;
  document.documentElement.dataset.sp = sp;
  document.title = `__APPNAME__ · ${sp.toUpperCase()} Props`;
}
const DVP_GRPS = () => SPORT === "nfl" ? [["QB", "QB"], ["RB", "RB"], ["WR", "WR"], ["TE", "TE"], ["K", "K"]]
  : SPORT === "nhl" ? [["C", "Centers"], ["W", "Wingers"], ["D", "Defense"], ["G", "Goalies"]] : [["PG", "PG"], ["SG", "SG"], ["SF", "SF"], ["PF", "PF"], ["C", "C"]];
// the game log's two columns before the stat: minutes and shots (NBA); snaps and the volume behind the stat (NFL)
function logCols(p) {
  if (SPORT === "nhl") return [["TOI", l => l.min === null || l.min === undefined ? null : (+l.min).toFixed(1)], p.market === "saves" ? ["SA", l => l.sa] : ["SOG", l => l.shots]];
  if (SPORT !== "nfl") return [["Min", l => l.min], ["FGA", l => l.fga]];
  const m = p.market, vol = m === "anytime_td" || m === "rush_rec_yds" ? ["Tch", l => (l.targets || 0) + (l.rush_att || 0)]
    : REC_M.indexOf(m) >= 0 ? ["Tgt", l => l.targets] : RUSH_M.indexOf(m) >= 0 ? ["Car", l => l.rush_att] : PASS_M.indexOf(m) >= 0 ? ["Att", l => l.pass_att]
    : m === "sacks" ? ["Tkl", l => l.tackles] : ["FGA", l => l.fg_att];
  return [["Snap%", l => l.snap_pct], vol];
}
function defaultMarket(pid) {                                 // a player page with no market asked for: his position's
  const pos = ((D.players[String(pid)] || {}).pos) || "";
  if (SPORT === "nhl") return pos === "G" ? "saves" : "points";
  if (SPORT !== "nfl") return "points";
  return {QB: "pass_yds", RB: "rush_yds", FB: "rush_yds", WR: "rec_yds", TE: "rec_yds", K: "kick_pts"}[pos] || "rec_yds";
}
// ── the switch: the label rolls over in place, the slate slides out one way and the other sport's slides in ──
const sportBtn = () => `<button class="cb tx spb" id="lgb" aria-label="${SPORT.toUpperCase()}. Tap to switch to the ${nextSport(SPORT).toUpperCase()}, hold for data">` +
  '<span class="spw" aria-hidden="true"><b>NBA</b><b>NFL</b><b>NHL</b></span></button>';
function bindSport(b) {
  let t = null, held = false;
  b.onpointerdown = () => { held = false; clearTimeout(t); t = setTimeout(() => { held = true; if (navigator.vibrate) navigator.vibrate(8); leagueSheet(); }, 480); };
  ["pointerup", "pointercancel", "pointerleave"].forEach(k => b.addEventListener(k, () => clearTimeout(t)));
  b.oncontextmenu = e => e.preventDefault();
  b.onclick = e => { e.preventDefault(); if (held) { held = false; return; } switchSport(); };
}
function switchSport() {
  if (SWITCHING || (!D && !ERR)) return;
  const to = nextSport(SPORT), dir = to === "nba" ? -1 : 1, btn = $("#lgb");
  SWITCHING = true;
  if (!$("#sheet").hidden) closeSheet();
  document.documentElement.dataset.sp = to;                    // the label rolls (CSS) while the slate leaves
  if (btn) { btn.setAttribute("aria-label", `${to.toUpperCase()}. Tap to switch to the ${nextSport(to).toUpperCase()}, hold for data`);
    if (!REDUCED) btn.animate([{transform: "scale(1)"}, {transform: "scale(.88)"}, {transform: "scale(1)"}], {duration: 360, easing: EASE}); }
  const parts = () => ["#mtl", "#gcs", "#ban", "#lst", "#tb"].map(s => $(s)).filter(Boolean);
  const outs = REDUCED || document.hidden ? [] : parts().map(el => el.animate([{opacity: 1, transform: "none"},
    {opacity: 0, transform: `translateX(${-28 * dir}px)`}], {duration: 170, easing: "cubic-bezier(.4,0,1,1)", fill: "forwards"}));
  const swap = () => {
    SPORT_ST[SPORT] = {market: ST.market, date: ST.date, gid: ST.gid, team: ST.team, sort: ST.sort, dir: ST.dir, view: ST.view, iv: ST.iv, rs: ST.rs, auto: AUTO_DAY};
    LASTMOD[SPORT] = LAST_MOD; KEPT[SPORT] = [D, ROWS, RATES];
    useSport(to);
    const back = SPORT_ST[to];
    Object.assign(ST, {sp: to === "nba" ? "" : to, gid: "all", team: "all", q: "", iv: "", rs: "", market: ORDER[0], date: null}, back || {});
    delete ST.auto;
    if (!VIEWS.some(v => v[0] === ST.view)) ST.view = "props";
    if (MKT_TABS.indexOf(ST.market) < 0) ST.market = ORDER[0];
    AUTO_DAY = back ? back.auto : true;
    LAST_MOD = LASTMOD[to] || null; FRESH = !!DATA[to]; VP = new Map(); VPL.clear(); FLAGS_D = null;
    const kept = KEPT[to] && KEPT[to][0] === DATA[to] ? KEPT[to] : null;   // its rows, built for the data still in hand
    ROWS = kept ? kept[1] : new Map(); RATES = kept ? kept[2] : new Map();
    const q = $("#q"); if (q) { q.value = ""; q.closest(".sx").classList.remove("has"); $("#qx").hidden = true; }
    const tb = $("#tb"); tb.innerHTML = ""; delete tb.dataset.on;
    save();
    D = DATA[to];
    if (D) render();
    else {                                                      // first time here: the slate's skeleton until it lands
      $("#mtl").innerHTML = ""; $("#gcs").innerHTML = ""; $("#ban").innerHTML = "";
      $("#lst").innerHTML = '<div aria-busy="true">' + '<div class="sk"></div>'.repeat(7) + "</div>";
      tabbar();
    }
    outs.forEach(a => a.cancel());
    window.scrollTo(0, 0);
    if (!REDUCED && !document.hidden) parts().forEach((el, i) => el.animate([{opacity: 0, transform: `translateX(${32 * dir}px)`}, {opacity: 1, transform: "none"}],
      {duration: 340, delay: i * 18, easing: EASE, fill: "backwards"}));
    SWITCHING = false;
    if (D && LAST_MOD) { CHECK_AT = 0; freshen(); } else load();   // in hand: a HEAD for it, the download only when newer
    prefetchOther();                                            // and the one after it, so the next tap is instant too
  };
  if (outs.length) Promise.all(outs.map(a => a.finished)).then(swap, swap); else swap();
}
// the next sport's file, fetched once the page is idle, so the first switch is instant too (not on Low Data Mode)
let OTHER_T = 0;
const idle = f => window.requestIdleCallback ? requestIdleCallback(f, {timeout: 2000}) : setTimeout(f, 50);
function prefetchOther() {
  clearTimeout(OTHER_T);
  const other = nextSport(SPORT);
  if (DATA[other] || (navigator.connection && navigator.connection.saveData)) return;
  OTHER_T = setTimeout(() => getf(dataUrl(other) + "?t=" + Date.now(), {cache: "no-store"})
    .then(r => { if (!r.ok) return null; const m = r.headers.get("Last-Modified"); return r.text().then(t => [t, m]); })
    .then(x => calm(600000, 2500).then(() => x))
    .then(x => x && idle(() => { if (DATA[other] || other === SPORT) return; DATA[other] = JSON.parse(x[0]); LASTMOD[other] = x[1] || LASTMOD[other]; }))
    .catch(() => {}), 4000);
}
// ── NFL: players and pages from the payload (every slate player's logs are in it) ──
function nflIndex() {
  return Object.keys(D.players).map(k => { const pl = D.players[k], lg = pl.logs[pl.logs.length - 1];
    return [+k, pl.name, lg ? lg[D.log_cols.indexOf("team")] : "", pl.pos]; });
}
function nflPlayerLoad(pid) {
  const pl = D.players[String(pid)];
  if (!pl) return Promise.reject(new Error("not on this slate"));
  const lg = pl.logs[pl.logs.length - 1];
  const v = {name: pl.name, pos: pl.pos, logs: pl.logs, team: lg ? lg[D.log_cols.indexOf("team")] : ""};
  VPL.set(pid, v);
  return Promise.resolve(v);
}
function nflLeagueSheet() {
  const b = D.sources.books, bk = k => b[k] ? (b[k].stale ? `${Math.round(b[k].age_min)} min old` : "live") : "—";
  openSheet(`<h2 id="sht">Pickz</h2><div class="kv"><span>League</span><b>NFL ✓ · Week ${esc(D.week)}</b></div>
    <div class="kv"><span>Props updated</span><b id="upd">${ago(D.generated_at)}</b></div>
    <div class="kv"><span>FanDuel prices</span><b>${bk("fd")}</b></div><div class="kv"><span>DraftKings prices</span><b>${bk("dk")}</b></div>
    <div class="kv"><span>Box scores through</span><b>${esc((D.sources.logs || {}).through || "—")}</b></div>
    <div class="kv"><span>Seasons</span><b>${esc(((D.sources.logs || {}).seasons || []).map(x => x.slice(0, 4)).join(" · "))}</b></div>
    <div class="kv"><span>Projection model</span><b>None for the NFL</b></div>
    <div class="kv"><span>Picks or bets</span><b><span class="tg tf" style="margin:0">NONE · RESEARCH ONLY</span></b></div>
    <button class="opt" id="lg-sc">Scorecard<span class="ck">›</span></button>
    <div class="acts"><a class="btn" href="index.html" style="display:flex;align-items:center;justify-content:center;text-decoration:none">Back to Pickz</a><button class="btn pri" id="lg-ok">Done</button></div>`, s => { $("#lg-ok", s).onclick = closeSheet; $("#lg-sc", s).onclick = scoreSheet; });
}
// his spot on ESPN's depth chart (WR2, RB1)
function nflDepthRow(p) {
  const dc = (D.depth || {})[p.team] || {};
  for (const k of ["QB", "RB", "WR", "TE", "K"]) {
    const i = (dc[k] || []).findIndex(x => x[0] === p.pid);
    if (i >= 0) return `<div class="kv"><span>Depth chart <small>ESPN</small></span><b>${k}${i + 1}${i === 0 ? " · starter" : ""}</b></div>`;
  }
  return "";
}
const avgOf = (xs, f) => { const v = xs.map(f).filter(x => x !== null && x !== undefined); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
const fx = (v, d) => v === null || v === undefined ? "–" : (Math.round(v * Math.pow(10, d || 0)) / Math.pow(10, d || 0)).toFixed(d || 0);
// ── usage: the volume behind the stat in this window against the season, his team's shares, and for a back where his
// carries go, for a receiver where his targets go ──
// the football cards are built from one piece, the hit-rate box's: a dark tile, a small label, one bold number (green
// or red only when it favours or hurts the side shown), a grey line under it
const t3 = (lab, val, cls, sub, hi) => `<div class="t3${hi ? " hi" : ""}"><i>${lab}</i><b class="${cls || ""}">${val}</b>${sub ? `<small>${sub}</small>` : ""}</div>`;
const t3s = (tiles, n) => `<div class="t3s${n ? " c" + n : ""}">${tiles.join("")}</div>`;
function nflUsageCard(p, win) {
  const logs = logsOf(p), cur = logs.filter(l => seasonOf(l.date) === D.season), grpR = REC_M.indexOf(p.market) >= 0 && p.market !== "anytime_td",
        grpU = RUSH_M.indexOf(p.market) >= 0 && p.market !== "anytime_td" && p.market !== "pass_rush_yds", grpP = PASS_M.indexOf(p.market) >= 0;
  // the window's average, the move from his season (▲ / ▼, green / red) and the season's below
  const tile = (lab, f, d, unit) => { const a = avgOf(win, f), b = avgOf(cur, f), u = unit || "";
    const mv = a !== null && b !== null && Math.abs(a - b) >= (d ? .05 : .5) ? (a > b ? "up" : "dn") : "";
    return t3(lab, fx(a, d) + u, mv, `${mv ? (mv === "up" ? "▲" : "▼") + fx(Math.abs(a - b), d) + " · " : ""}szn ${fx(b, d)}${u}`); };
  const ts = [tile("Snaps", l => l.snap_pct, 0, "%")];
  if (grpP) ts.push(tile("Att", l => l.pass_att, 1), tile("Comp", l => l.pass_comp, 1), tile("Sacked", l => l.sacked, 1), tile("Long", l => l.long_comp, 0), tile("Carries", l => l.rush_att, 1));
  else if (p.market === "kick_pts" || p.market === "fg_made") ts.push(tile("FGA", l => l.fg_att, 1), tile("XP", l => l.pat_made, 1));
  else if (p.market === "sacks") ts.push(tile("Tackles", l => l.tackles, 1));
  else {
    if (!grpU || p.market === "rush_rec_yds") ts.push(tile("Targets", l => l.targets, 1), tile("Tgt share", l => l.tgt_share, 0, "%"), tile("Air yds", l => l.air_yds, 0));
    if (grpU || p.market === "anytime_td" || p.market === "rush_rec_yds") ts.push(tile("Carries", l => l.rush_att, 1), tile("Rush share", l => l.rush_share, 0, "%"));
    ts.push(tile("RZ looks", l => (l.rz_tgt || 0) + (l.rz_rush || 0), 1));
    if (grpR) ts.push(tile("Deep tgt", l => l.deep_tgt, 1));
  }
  let html = `<h3>Usage <small class="hs2">${win.length} games in view · against his season</small></h3>${t3s(ts)}`;
  // the team's shares: targets and carries this season, him in blue
  const U = ((D.usage || {})[p.team] || []).filter(e => e.now), key = grpU ? "car" : "tgt", lab = grpU ? "carries" : "targets";
  if (U.length) {
    const top = U.slice().sort((a, b) => b.share[key] - a.share[key]).slice(0, 6), mx = Math.max(...top.map(e => e.share[key]), 1);
    html += `<h3 style="margin-top:18px">${esc(p.team)} ${lab} share <small class="hs2">this season</small></h3><div class="box0 usd">${top.map(e =>
      `<button class="usr${e.pid === p.pid ? " me" : ""}" data-vp="${e.pid}"><span>${esc(lastName(e.name))} <i>${esc(e.pos || "")}</i></span><span class="usb"><i style="width:${(e.share[key] / mx * 100).toFixed(1)}%"></i></span><b>${e.share[key]}%</b></button>`).join("")}</div>`;
  }
  return html;
}
// the game's weather (nfl_weather: the forecast before kickoff, Open-Meteo at the stadium): wind first, the filters' line
function wxRow(g) {
  const x = (D.wx || {})[g.gid];
  if (!x) return "";
  const t = x[3] ? "Indoors" : `Wind ${Math.round(x[0])} mph${x[1] >= 20 ? " · gusts " + Math.round(x[1]) : ""}${x[2] !== null ? " · " + x[2] + "°F" : ""}${x[0] >= WINDY ? ' <span class="tg tf">WINDY</span>' : ""}`;
  return `<div class="kv"><span>${x[4] ? "Forecast" : "Weather"}</span><b>${t}</b></div>`;
}
// ── game script: the spread and total, and his stat as a favorite against as an underdog, in close games and blowouts ──
function nflGameScript(p, g, logs, line, side) {
  const L = g.lines || {}, sh = L.spread_home;
  if (!p.team) return "";
  const st = l => statValue(l, p.market), avg = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? r1(v.reduce((a, b) => a + b, 0) / v.length) : "–"; };
  const rate = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? Math.round(v.filter(x => side === "under" ? x < line : x > line).length / v.length * 100) + "%" : "–"; };
  const mine = sh === undefined || sh === null ? null : p.home ? sh : -sh;
  const cols = [["Favored", l => l.spr !== null && l.spr < 0, mine !== null && mine < 0], ["Underdog", l => l.spr !== null && l.spr > 0, mine !== null && mine > 0],
                ["Close ≤8", l => l.margin !== null && Math.abs(l.margin) <= 8, false], ["Blowout 17+", l => l.margin !== null && Math.abs(l.margin) >= 17, false]];
  const grp = cols.map(c => logs.filter(c[1]));
  const row = (lab, f) => `<tr><td>${lab}</td>${grp.map((xs, i) => `<td${cols[i][2] ? ' class="on"' : ""}>${f(xs)}</td>`).join("")}</tr>`;
  const W = g.weather, venue = [g.stadium, g.roof === "dome" || g.roof === "closed" || g.indoor ? "Indoors" : g.roof ? "Outdoors" : "", g.surface ? g.surface.replace("grass", "Grass").replace(/turf|fieldturf|matrixturf|sportturf|a_turf|astroturf/i, "Turf") : "",
                 W && W.temp != null && !(g.roof === "dome" || g.indoor) ? `${W.temp}° ${W.text || ""}` : ""].filter(Boolean).join(" · ");
  const big = mine !== null && Math.abs(mine) >= 7;
  return `<h3>Game Script${big ? ` <span class="tg tf">${mine < 0 ? "BIG FAVORITE" : "BIG UNDERDOG"}</span>` : ""}</h3><div class="box0">
    ${mine !== null ? `<div class="kv"><span>Spread</span><b>${esc(p.team)} ${mine > 0 ? "+" : mine < 0 ? "−" : ""}${mine === 0 ? "PK" : Math.abs(mine)}${L.total ? " · Total " + L.total : ""}</b></div>` : ""}
    ${L.total && mine !== null ? `<div class="kv"><span>Implied points</span><b>${esc(p.team)} ${r1(L.total / 2 - mine / 2)} · ${esc(p.opp)} ${r1(L.total / 2 + mine / 2)}</b></div>` : ""}
    ${venue ? `<div class="kv"><span>Venue</span><b>${esc(venue)}</b></div>` : ""}
    ${wxRow(g)}
    <table class="gst"><thead><tr><th></th>${cols.map(c => `<th${c[2] ? ' class="on"' : ""}>${c[0]}</th>`).join("")}</tr></thead><tbody>
    ${row("Games", xs => xs.length)}${row("Snap %", xs => { const v = avgOf(xs, l => l.snap_pct); return v === null ? "–" : Math.round(v); })}${row(esc(NAME[p.market]), avg)}
    ${row(`${side === "under" ? "Under" : "Over"} ${line}`, rate)}</tbody></table></div>`;
}
const nflSpot = s => !s || s.rest === null ? "—" : s.short ? `Short week · ${s.rest} days` : s.bye ? `Off a bye · ${s.rest} days` : `${s.rest} days rest`;
function nflSchedCard(p, g, logs, line, side) {
  const S = g.spots || {}, me = S[p.team], op = S[p.opp];
  if (!me) return "";
  const st = l => statValue(l, p.market), avg = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? r1(v.reduce((a, b) => a + b, 0) / v.length) : "–"; };
  const rate = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? Math.round(v.filter(x => side === "under" ? x < line : x > line).length / v.length * 100) + "%" : "–"; };
  const cols = [["s", "Short week", l => l.rest !== null && l.rest <= 4], ["n", "Normal", l => l.rest > 4 && l.rest < 10], ["b", "Off bye", l => l.rest >= 10]];
  const cur = me.short ? "s" : me.bye ? "b" : "n", grp = cols.map(c => logs.filter(c[2]));
  const row = (lab, f) => `<tr><td>${lab}</td>${grp.map((xs, i) => `<td${cols[i][0] === cur ? ' class="on"' : ""}>${f(xs)}</td>`).join("")}</tr>`;
  return `<h3>Schedule${me.short ? ' <span class="tg tf">SHORT WEEK</span>' : me.bye ? ' <span class="tg tn">OFF A BYE</span>' : ""}</h3><div class="box0">
    <div class="kv"><span>${esc(p.team)}</span><b>${nflSpot(me)}</b></div>${op ? `<div class="kv"><span>${esc(p.opp)}</span><b>${nflSpot(op)}</b></div>` : ""}
    <table class="gst"><thead><tr><th></th>${cols.map(c => `<th${c[0] === cur ? ' class="on"' : ""}>${c[1]}</th>`).join("")}</tr></thead><tbody>
    ${row("Games", xs => xs.length)}${row(esc(NAME[p.market]), avg)}${row(`${side === "under" ? "Under" : "Over"} ${line}`, rate)}</tbody></table></div>`;
}
// ── the box score: passing, rushing, receiving and kicking columns (docs/nflbox/{gid}.json, nfl_research.box_files) ──
const NBX = [["SNAP%", r => r.snap_pct], ["C/ATT", r => r.pass_att ? r.pass_comp + "/" + r.pass_att : ""], ["PYD", r => r.pass_att ? r.pass_yds : ""],
             ["PTD", r => r.pass_att ? r.pass_tds : ""], ["INT", r => r.pass_att ? r.pass_int : ""], ["CAR", r => r.rush_att || ""], ["RYD", r => r.rush_att ? r.rush_yds : ""],
             ["RTD", r => r.rush_tds || ""], ["TGT", r => r.targets || ""], ["REC", r => r.targets ? r.rec : ""], ["YDS", r => r.targets ? r.rec_yds : ""],
             ["RCTD", r => r.rec_tds || ""], ["FG", r => r.fg_att ? r.fg_made + "/" + r.fg_att : ""]];
const NBX_HI = {pass_yds: ["PYD"], pass_tds: ["PTD"], pass_att: ["C/ATT"], pass_comp: ["C/ATT"], pass_int: ["INT"], long_comp: ["PYD"], rush_yds: ["RYD"],
                rush_att: ["CAR"], long_rush: ["RYD"], rec: ["REC"], rec_yds: ["YDS"], long_rec: ["YDS"], rush_rec_yds: ["RYD", "YDS"], pass_rush_yds: ["PYD", "RYD"],
                anytime_td: ["RTD", "RCTD"], kick_pts: ["FG"], fg_made: ["FG"], sacks: []};
function nflBxTable(t, p) {
  const B = BOX_COLS_OF(t), hi = NBX_HI[p.market] || [];
  const rows = t.players.map(x => { const r = {}; B.forEach((c, i) => r[c] = x[3 + i]); return [x, r]; })
    .filter(([, r]) => r.pass_att || r.rush_att || r.targets || r.fg_att);
  const td = (lab, v) => `<td${hi.indexOf(lab) >= 0 ? ' class="hi"' : ""}>${v === null || v === undefined ? "" : v}</td>`;
  return `<div class="bxw"><table class="bx"><thead><tr><th>PLAYER</th>${NBX.map(([c]) => `<th${hi.indexOf(c) >= 0 ? ' class="hi"' : ""}>${c}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([x, r]) => `<tr data-vp="${x[0]}"${x[0] === p.pid ? ' class="me"' : ""}><td>${esc(nameOf(x[1]))} <small style="color:var(--l3)">${esc(x[2])}</small></td>${NBX.map(([c, f]) => td(c, f(r))).join("")}</tr>`).join("")}</tbody></table></div>`;
}
let BOX_COLS_OF = () => ["snap_pct", "pass_comp", "pass_att", "pass_yds", "pass_tds", "pass_int", "rush_att", "rush_yds", "rush_tds", "long_rush", "targets", "rec",
                         "rec_yds", "rec_tds", "long_rec", "fg_made", "fg_att", "pat_made", "sacks", "tackles"];
// ── the Matchup page, football's: the grade and its parts, the game around it, the defense's last games against his
// group (D.vs), and for a back where the defense gives up yards ──
function nflMatchup() {
  const p = MUP.p, pa = muAs(p), c = pa.ctx || {}, g = gameOf(p.gid), side = ST.side, gr = grade(pa, side), mp = $("#mp"), rkT = (D.ranks || {})[g.date] || {};
  const dd = (k, opts, cur) => `<label class="dd"><span>${esc((opts.find(o => o[0] === cur) || opts[0])[1])}</span>${ICON.down}
    <select data-dd="${k}" aria-label="Stat">${opts.map(([v, t]) => `<option value="${v}"${v === cur ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
  const L = g.lines || {}, mine = L.spread_home === undefined || L.spread_home === null ? null : p.home ? L.spread_home : -L.spread_home;
  const T = (D.teams || {})[p.opp] || {}, Tm = (D.teams || {})[p.team] || {};
  const mks = (MUP.grp && rkT.dvp && rkT.dvp[MUP.grp] ? Object.keys(rkT.dvp[MUP.grp]) : []).filter(m => NAME[m]);
  if (mks.indexOf(MUP.mkt) < 0) MUP.mkt = mks[0] || p.market;
  mp.innerHTML = `<div class="ph"><button class="cb bk" aria-label="Back">${ICON.back}</button>
      <div class="ph-t"><b${fitw(p.player + " vs " + (p.opp || ""), VW - 220, 14.3, 600)}>${esc(p.player)} vs ${esc(p.opp || "")}</b><span>Matchup</span></div><span class="sp2"></span>
      <button class="cb" id="mpm" aria-label="Menu">${ICON.ham}</button></div>
    <div class="mpc">
      <div class="mpg"><span>${side === "under" ? "Under" : "Over"} <b>${DT.line === null ? "" : DT.line}</b> ${esc(NAME[p.market])}</span>${muScale(gr)}</div>
      <div class="mpx w1">${muRank(`DvP · ${esc(short(p.market))} to ${GRPN[c.group] || "his position"}`, c.dvp_rank, c.teams, side, c.allow !== undefined ? `${r1(c.allow)} a game, league ${r1(c.lg)}` : "")}
      ${muRank("Points allowed", c.def_rank, c.teams, side, T.pa ? r1(T.pa) + " a game" : "")}
      ${muTile(esc(p.opp) + " pace", c.pace_rank ? ord(c.pace_rank) : "", (c.pace_rank ? "most plays" : "") + (T.plays ? `${c.pace_rank ? " · " : ""}${r1(T.plays)} a game` : ""))}
      ${muTile(esc(p.team) + " offense", Tm.pts ? r1(Tm.pts) + " pts" : "", [Tm.neutral_pass ? Math.round(Tm.neutral_pass * 100) + "% pass" : "", Tm.sec_play ? Math.round(Tm.sec_play) + "s/play" : ""].filter(Boolean).join(" · "))}
      ${mine !== null ? muTile("Game", `${esc(p.team)} ${mine > 0 ? "+" : mine < 0 ? "−" : ""}${mine === 0 ? "PK" : Math.abs(mine)}`, L.total ? "Total " + L.total : "") : ""}</div>
      <div class="mpft"><div><span>Regular Season</span><b>${esc(D.season.slice(0, 4))}</b></div>
        <button class="cb" id="mpi" aria-label="How the ranks are built">${ICON.info}</button><button class="cb" id="mpsh" aria-label="Share">${ICON.share}</button></div>
    </div>
    <h2 class="mpt">${esc(p.opp || "")} Team Defense</h2>
    ${muRail()}
    <div class="mpf"><span>All Games</span>${dd("mkt", mks.map(m => [m, TAB[m] || NAME[m]]), MUP.mkt)}</div>
    <div id="vst"></div>
    <div class="shc" id="nfc"></div><div class="shc wg" id="nbg"></div><div class="shc wg" id="npr"></div>
    <div class="shc wg" id="ncv"></div><div class="shc wg" id="nmz"></div><div class="shc wg" id="nrd"></div><div class="shc wg" id="ncl"></div>`;
  $(".bk", mp).onclick = () => history.back();
  $(".ph", mp).onclick = e => { if (!e.target.closest("button")) mp.scrollTo({top: 0, behavior: REDUCED ? "auto" : "smooth"}); };
  $("#mpm", mp).onclick = leagueSheet;
  $("#mpsh", mp).onclick = () => { const url = location.href; if (navigator.share) navigator.share({title: `${p.player} vs ${p.opp}`, url: url}).catch(() => {}); else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => toast("Link copied")); };
  $("#mpi", mp).onclick = () => openSheet(`<h2 id="sht">Ranks</h2>
    <div class="kv"><span>Teams ranked</span><b>${c.teams || "—"}</b></div>
    <div class="kv"><span>${esc(p.opp || "")} games this season</span><b>${c.rank_n != null ? c.rank_n : c.opp_games || 0}</b></div>
    <div class="kv"><span>DvP</span><b>total allowed to the position, a game</b></div>
    <div class="kv"><span>Before 3 games</span><b>last season's rank</b></div>
    <div class="kv"><span>1st</span><b>the toughest</b></div>
    <div class="acts"><button class="btn pri" id="mpi-ok">Done</button></div>`, s => { $("#mpi-ok", s).onclick = closeSheet; });
  $$("[data-dd]", mp).forEach(sel => sel.onchange = () => {
    MUP[sel.dataset.dd] = sel.value; MUP.more = false;
    $("span", sel.parentNode).textContent = sel.options[sel.selectedIndex].text;
    vsTable();
  });
  muRailOn(mp);
  nflAdvCards(p, mp);
  vsTable();
}
// where the defense gives up yards on the ground: yards a carry by gap against the league's
// ── the field chart (D.field, nfl_research.field_payload): the NBA shot chart's football twin, on the Matchup page.
// Passing and receiving: the field past the line of scrimmage in twelve zones (behind the line, 0-9, 10-19, 20+ yards
// downfield; left, middle, right as the quarterback looks). Rushing: the line with its five linemen and seven gaps.
// Three views: Matchup (the default: where he gets the ball, on top of where the defense gives up yards, the spots
// where both are true starred, and a sentence that says which), the player alone, the defense alone; this season or last ──
const ZN = {dp: "deep", in: "intermediate", sh: "short", bl: "behind the line"}, SN = {l: "left", m: "middle", r: "right"};
const GN = {le: "left end", lt: "left tackle", lg: "left guard", m: "middle", rg: "right guard", rt: "right tackle", re: "right end"};
const zoneName = z => z.slice(0, 2) === "bl" ? `behind the line on the ${SN[z[2]]}` : `the ${ZN[z.slice(0, 2)]} ${SN[z[2]]}`;
// the pass field: a gutter for the row names, rows deep to behind the line, the line of scrimmage at y 264
const FX0 = 52, FW = 102, FROWS = [["dp", 24, 120, "DEEP", "20+ yds"], ["in", 120, 192, "10–19", "yds"], ["sh", 192, 264, "0–9", "yds"], ["bl", 264, 304, "BEHIND", "LOS"]],
      FCOLS = [["l", FX0, "LEFT"], ["m", FX0 + FW, "MIDDLE"], ["r", FX0 + 2 * FW, "RIGHT"]];
const fBlue = a => `rgba(56,189,248,${(.06 + .62 * Math.min(1, a)).toFixed(3)})`;
function fGreenRed(d, side, soft) {                    // d: how far over the league (-1 to 1), coloured for the side
  if (d === null) return "#191919";
  const good = (d >= 0) === (side !== "under"), a = Math.min(1, Math.abs(d)) * (soft ? .7 : 1);
  return good ? `rgba(40,218,142,${(.08 + .5 * a).toFixed(3)})` : `rgba(255,69,58,${(.08 + .5 * a).toFixed(3)})`;
}
// one zone: its fill, the big number (t), the line under it (sub, coloured by subCls), his zone (hi: blue outline), a star
const zoneMark = (z, x, y, w, h, small, narrow) => {
  const cx = x + w / 2, cy = y + h / 2;
  return `<rect x="${x + 1}" y="${y + 1}" width="${w - 2}" height="${h - 2}" rx="6" fill="${z.fill}"${z.hi ? ' class="fhi"' : ""}/>` +
    (z.star ? `<text x="${x + w - 8}" y="${y + 17}" class="fst">★</text>` : "") +
    `<text x="${cx}" y="${cy + (small ? 1 : z.sub ? -1 : 7)}" class="fv${small ? " sm" : narrow ? " rs" : ""}">${z.t}</text>` +
    (z.sub ? `<text x="${cx}" y="${cy + (small ? 14 : 18)}" class="fs${small ? " sm" : narrow ? " rs" : ""}${z.subCls ? " " + z.subCls : ""}">${esc(z.sub)}</text>` : "");
};
function passFieldSvg(zs, label) {
  const W = FX0 + 3 * FW + 4;
  const rows = FROWS.map(([r, y0, y1, a, b]) => `<text x="${FX0 - 6}" y="${(y0 + y1) / 2 - 2}" class="frl">${a}</text><text x="${FX0 - 6}" y="${(y0 + y1) / 2 + 10}" class="frl s">${b}</text>` +
    FCOLS.map(([c, x0]) => zoneMark(zs[r + c] || {fill: "#191919", t: "–"}, x0, y0, FW, y1 - y0, r === "bl")).join("")).join("");
  return `<svg class="fld" viewBox="0 0 ${W} 330" role="img" aria-label="${esc(label)}"><rect x="${FX0 - 2}" y="18" width="${3 * FW + 4}" height="292" rx="10" fill="#101010"/>
    ${FCOLS.map(([, x0, lab]) => `<text x="${x0 + FW / 2}" y="12" class="fcl">${lab}</text>`).join("")}
    ${[228, 192, 156, 120, 84, 48].map(y => `<path d="M${FX0},${y}H${FX0 + 3 * FW}" class="fyl"/>`).join("")}${rows}
    <path d="M${FX0 + FW},20V306M${FX0 + 2 * FW},20V306" class="fhash"/><path d="M${FX0 - 2},264H${FX0 + 3 * FW + 2}" class="flos"/>
    <circle cx="${FX0 + 1.5 * FW}" cy="320" r="8" class="fqb"/><text x="${FX0 + 1.5 * FW}" y="323.5" class="fot">QB</text></svg>`;
}
// the rush field: the seven gaps between and outside the linemen (LT, LG, C, RG, RT), the line of scrimmage at y 236
const RGAPS = ["le", "lt", "lg", "m", "rg", "rt", "re"], RLAB = ["L END", "L TKL", "L GRD", "MID", "R GRD", "R TKL", "R END"];
function rushFieldSvg(zs, label) {
  const w = 360 / 7;
  const cols = RGAPS.map((k, i) => `<text x="${i * w + w / 2}" y="12" class="fcl s">${RLAB[i]}</text>` + zoneMark(zs[k] || {fill: "#191919", t: "–"}, i * w, 20, w, 214, false, true)).join("");
  const ol = [[1, "LT"], [2, "LG"], [3.5, "C"], [5, "RG"], [6, "RT"]].map(([b, t]) =>
    `<rect x="${b * w - 13}" y="227" width="26" height="18" rx="5" class="fol"/><text x="${b * w}" y="240" class="fot">${t}</text>`).join("");
  return `<svg class="fld" viewBox="0 0 360 276" role="img" aria-label="${esc(label)}"><rect x="0" y="18" width="360" height="236" rx="10" fill="#101010"/>
    ${[70, 114, 158, 202].map(y => `<path d="M0,${y}H360" class="fyl"/>`).join("")}${cols}<path d="M0,236H360" class="flos"/>${ol}
    <circle cx="180" cy="263" r="9" class="fqb"/><text x="180" y="266.5" class="fot">RB</text></svg>`;
}
function fieldKinds(p) {                                // which fields bear on the market
  const m = p.market, pos = (p.ctx || {}).pos || "", rb = pos === "RB" || pos === "FB";
  if (PASS_M.indexOf(m) >= 0) return m === "pass_rush_yds" ? ["pass", "rush"] : ["pass"];
  if (m === "rush_rec_yds" || (m === "anytime_td" && rb)) return ["rush", "recv"];
  if (m === "anytime_td" && pos === "QB") return ["pass", "rush"];
  if (RUSH_M.indexOf(m) >= 0 && m !== "anytime_td") return ["rush"];
  return ["recv"];
}
const HOT_SHARE = .15, HOT_GAP_SHARE = .18, HOT_D = .2;           // "his" zone; how far over the league is "soft"
function fieldCard(p) {
  const F = D.field || {}, kinds = fieldKinds(p), side = ST.side, over = side !== "under";
  if (!F.seasons) return "";
  MUP.fk = kinds.indexOf(MUP.fk) >= 0 ? MUP.fk : kinds[0];
  MUP.fv = MUP.fv || "m";
  MUP.fs = MUP.fs || F.seasons.find(s => ((F[s] || {}).p || {})[String(p.pid)]) || F.seasons[0];
  const k = MUP.fk, v = MUP.fv, S = F[MUP.fs] || {}, me = (S.p || {})[String(p.pid)] || {}, od = (S.def || {})[p.opp] || {};
  const grp0 = (p.ctx || {}).group, grp = k === "pass" ? "all" : v === "d" && MUP.fg ? MUP.fg : (["WR", "TE", "RB"].indexOf(grp0) >= 0 ? grp0 : "all");
  const nm = lastName(p.player), opp = p.opp, g = me.g || 0, seasonLab = MUP.fs.slice(0, 4), noun = k === "pass" ? "throws" : k === "rush" ? "carries" : "targets";
  // per zone: his share of his throws / targets / carries; the defense's number, the league's, and how far apart (d)
  let keys, share, dv = {}, rank = {}, val = {}, lgv = {}, n = 0, unit, tree = {};
  if (k === "rush") {
    const mine = me.rush || {}, lg = (S.lg || {}).rush || {}, R = od.rush || {};
    keys = RGAPS; n = keys.reduce((a, x) => a + ((mine[x] || [0])[0] || 0), 0);
    share = x => n ? ((mine[x] || [0])[0] || 0) / n : 0;
    keys.forEach(x => { const c = R[x], y = c && c[0] >= FIELD_MIN ? c[1] / c[0] : null, l = lg[x] && lg[x][0] ? lg[x][1] / lg[x][0] : null;
      val[x] = y; lgv[x] = l; dv[x] = y === null || l === null ? null : (y - l) / 1.5; rank[x] = (((S.rank || {}).rush || {})[x] || {})[opp]; });
    unit = "yds a carry";
  } else {
    tree = (k === "pass" ? me.pass : me.recv) || {};
    const pg = (od.pass || {})[grp] || {}, lg = (((S.lg || {}).pass || {})[grp]) || {};
    keys = FROWS.flatMap(([r]) => FCOLS.map(([c]) => r + c)); n = Object.values(tree).reduce((a, c) => a + c[0], 0);
    share = z => n ? ((tree[z] || [0])[0] || 0) / n : 0;
    keys.forEach(z => { const y = (pg[z] || [0, 0, 0, 0])[2], l = (lg[z] || [0, 0, 0, 0])[2];
      val[z] = od.pass ? y : null; lgv[z] = l; dv[z] = !od.pass || (!l && !y) ? null : (y - l) / Math.max(l, 4); rank[z] = ((((S.rank || {}).pass || {})[grp] || {})[z] || {})[opp]; });
    unit = "yds a game";
  }
  const his = x => share(x) >= (k === "rush" ? HOT_GAP_SHARE : HOT_SHARE);
  // the read, both halves of the matchup in two lines: where the defense gives up the most (and how much he goes
  // there), and where he goes the most (and what the defense gives up there); above them a verdict for the side shown
  const fit = x => dv[x] === null ? null : (over ? dv[x] : -dv[x]);
  const verb = {pass: "throws", recv: "gets the ball", rush: "runs"}[k];
  const softest = keys.filter(x => dv[x] !== null && val[x] !== null).sort((a, b) => dv[b] - dv[a])[0];
  const busiest = n ? keys.slice().sort((a, b) => share(b) - share(a))[0] : null;
  const stars = new Set(keys.filter(x => his(x) && fit(x) !== null && fit(x) >= HOT_D));
  const place = x => k === "rush" ? `the ${GN[x]}` : zoneName(x);
  const amt = x => `${fx(val[x], 1)} ${unit}${k !== "rush" && grp !== "all" ? ` to ${GRPN[grp] || grp}` : ""}`;
  const diff = x => { const d = val[x] - lgv[x]; return `${d >= 0 ? "+" : "−"}${fx(Math.abs(d), 1)} vs avg`; };
  const pct_ = x => Math.round(share(x) * 100) + "%";
  let verdict = {c: "n", t: "No clear edge"};
  if (!n) verdict = {c: "n", t: `No ${noun} for ${esc(nm)} in ${seasonLab}`};
  else if (busiest && fit(busiest) !== null && fit(busiest) >= HOT_D) verdict = {c: "g", t: `★ He ${verb} where ${esc(opp)} ${over ? "gives up yards" : "shuts it down"}`};
  else if (stars.size) verdict = {c: "g", t: `★ One of his spots is ${over ? "soft" : "tough"} for ${esc(opp)}`};
  else if (busiest && fit(busiest) !== null && fit(busiest) <= -HOT_D) verdict = {c: "r", t: `⚠ His main spot is one ${esc(opp)} ${over ? "defends well" : "gives up yards in"}`};
  const reads = [`<div class="frd v-${verdict.c}"><b>${verdict.t}</b>` +
    (softest ? `<p><em>${esc(opp)} gives up the most:</em> ${place(softest)}, ${amt(softest)} (${diff(softest)}${rank[softest] ? `, ${ord(rank[softest])}` : ""}).${n ? ` ${esc(nm)}: ${pct_(softest)} of his ${noun} there.` : ""}</p>` : "") +
    (busiest && share(busiest) ? `<p><em>${esc(nm)} ${verb} most:</em> ${place(busiest)}, ${pct_(busiest)} of his ${noun}.${val[busiest] !== null ? ` ${esc(opp)} there: ${amt(busiest)} (${diff(busiest)}).` : ""}</p>` : "") + "</div>"];
  // the zones, for the view
  const zs = {}, mx = Math.max(...keys.map(share), .01);
  keys.forEach(x => {
    const sh = share(x), dTxt = val[x] === null ? "" : diff(x).replace(" vs avg", ""), dCls = dv[x] === null || Math.abs(dv[x]) < .1 ? "" : (dv[x] >= 0) === over ? "up" : "dn";
    if (v === "m") zs[x] = {fill: fGreenRed(dv[x], side, true), t: n ? Math.round(sh * 100) + "%" : "–", sub: dTxt, subCls: dCls, hi: his(x), star: stars.has(x)};
    else if (v === "p") {
      if (k === "rush") { const c = (me.rush || {})[x] || [0, 0, 0]; zs[x] = {fill: c[0] ? fBlue(sh / mx) : "#191919", t: c[0] ? Math.round(sh * 100) + "%" : "–", sub: c[0] ? fx(c[1] / c[0], 1) + " ypc" : ""}; }
      else { const c = tree[x]; zs[x] = !c || !c[0] ? {fill: "#191919", t: "–"} : {fill: fBlue(sh / mx), t: g ? fx(c[2] / g, 1) : c[2], sub: `${c[1]}/${c[0]} · ${Math.round(sh * 100)}%`}; }
    } else zs[x] = {fill: fGreenRed(dv[x], side), t: val[x] === null ? "–" : fx(val[x], 1), sub: rank[x] ? ord(rank[x]) : "", hi: his(x)};
  });
  const lab = {m: `${nm} vs ${opp}`, p: nm, d: `${opp} D`}[v];
  const svg = k === "rush" ? rushFieldSvg(zs, `${lab}, carries by gap, ${seasonLab}`) : passFieldSvg(zs, `${lab}, by zone, ${seasonLab}`);
  const key = v === "m" ? `<div class="fkey"><span><i class="kg"></i>${esc(opp)} gives up more than avg</span><span><i class="kr"></i>less</span><span><i class="kb"></i>his spot (${k === "rush" ? "18" : "15"}%+ of his ${noun})</span><span>★ both</span></div>
      <div class="fkey s">Big number: his share of ${noun} · small: ${esc(opp)}'s ${unit} vs the average defense${k !== "rush" && grp !== "all" ? `, to ${GRPN[grp] || grp}` : ""}</div>`
    : v === "p" ? `<div class="fkey s">${n} ${noun}${g ? ` in ${g} games` : ""} · ${k === "rush" ? "share of his carries, yards a carry" : `yards a game, ${k === "pass" ? "completions/attempts" : "catches/targets"}, share`}</div>`
    : `<div class="fkey"><span><i class="kg"></i>more than avg</span><span><i class="kr"></i>less</span><span><i class="kb"></i>his spot</span></div><div class="fkey s">${unit} allowed${k !== "rush" && grp !== "all" ? ` to ${GRPN[grp] || grp}` : ""} · rank: 1st = allows the fewest</div>`;
  const kindLab = {pass: "Passing", recv: "Receiving", rush: "Rushing"};
  const grps = v === "d" && k === "recv" ? [["all", "All"], ["WR", "WR"], ["TE", "TE"], ["RB", "RB"]] : [];
  return `<div class="shh"><span class="av">${head(p.pid)}</span><b>FIELD CHART</b>${logo(opp, "shl0")}</div>
    <div class="seg" role="group" aria-label="View"><span class="pill2"></span>${[["m", "Matchup"], ["p", nm], ["d", opp + " D"]].map(([x, l]) => `<button data-fv="${x}" aria-pressed="${v === x}">${esc(l)}</button>`).join("")}</div>
    <div class="shy" role="group" aria-label="Season">${F.seasons.map(s => `<button class="chip" data-fs="${s}" aria-pressed="${s === MUP.fs}">${s.slice(0, 4)}</button>`).join("")}
      ${kinds.length > 1 ? `<span class="fkk">${kinds.map(x => `<button class="chip" data-fk="${x}" aria-pressed="${x === k}">${kindLab[x]}</button>`).join("")}</span>` : `<span>${kindLab[k]}${od.g ? ` · ${esc(opp)} ${od.g} games` : ""}</span>`}</div>
    ${grps.length ? `<div class="shy fgp">${grps.map(([x, l]) => `<button class="chip" data-fg="${x}" aria-pressed="${x === grp}">${l}</button>`).join("")}</div>` : ""}
    ${v === "m" ? reads.join("") : ""}${svg}${key}`;
}
const FIELD_MIN = 5;
function bindField(p, mp) {
  const el = $("#nfc", mp);
  if (!el) return;
  el.innerHTML = fieldCard(p);
  const seg = $(".seg", el); if (seg) slide(seg, true);
  const re = () => { bindField(p, mp); };
  $$("[data-fv]", el).forEach(b => b.onclick = () => { if (MUP.fv !== b.dataset.fv) { MUP.fv = b.dataset.fv; re(); } });
  $$("[data-fs]", el).forEach(b => b.onclick = () => { if (MUP.fs !== b.dataset.fs) { MUP.fs = b.dataset.fs; re(); } });
  $$("[data-fk]", el).forEach(b => b.onclick = () => { if (MUP.fk !== b.dataset.fk) { MUP.fk = b.dataset.fk; re(); } });
  $$("[data-fg]", el).forEach(b => b.onclick = () => { if (MUP.fg !== b.dataset.fg) { MUP.fg = b.dataset.fg; re(); } });
}
// ── the Matchup page's football (D.adv, nfl_research.adv_payload; nfl_stats.advanced), in the same tiles: where the
// defense gives up yards through the air, big plays, pressure and the blitz, who covers, the run defense, play calling.
// A number is green when it favours the side shown (Over / Under), red when it hurts it; ranks: 1st = the toughest ──
const advT = t => ((D.adv || {}).teams || {})[t], advP = pid => ((D.adv || {}).players || {})[String(pid)];
const advN = () => (D.adv || {}).n || 32, advLg = (side, k) => (((D.adv || {}).lg || {})[side] || {})[k];
const rcls = (r, side) => { const c = r ? rankCls(r, advN(), side) : "mid"; return c === "good" ? "up" : c === "bad" ? "dn" : ""; };
const per = (v, d) => v === null || v === undefined ? "–" : fx(v, d === undefined ? 1 : d);
const card = (title, sub, body) => `<h3 class="wgh">${title}${sub ? ` <small class="hs2">${sub}</small>` : ""}</h3>${body}`;
const sznOf = o => o.season === D.season ? "this season" : "last season";
// 3 · big plays: 20+ yard catches and 10+ yard runs a game, allowed by the defense, made by his offense and by him
function bigCard(p, side) {
  const o = advT(p.opp), m = advT(p.team), a = advP(p.pid) || {}, g = a.g || 0, nm = esc(lastName(p.player)), k = fieldKinds(p);
  if (!o) return "";
  const air = k.indexOf("recv") >= 0 || k.indexOf("pass") >= 0, ground = k.indexOf("rush") >= 0, tiles = [];
  if (air) {
    tiles.push(t3("20+ catches allowed", per(o.def.big_pass_pg, 2), rcls(o.ranks.def.big_pass_pg, side), `${ord(o.ranks.def.big_pass_pg)} · a game`),
               t3("Longest catch allowed", o.def.long_pass, "", "this season"));
    tiles.push(a.pos === "QB" || !g ? t3(`${esc(p.team)} 20+ catches`, m ? per(m.off.big_pass_pg, 2) : "–", "", "a game") : t3(`${nm} 20+ catches`, per((a.rec20 || 0) / g, 2), "", `${a.rec20 || 0} in ${g} games`));
  }
  if (ground) {
    tiles.push(t3("10+ runs allowed", per(o.def.big_run_pg, 2), rcls(o.ranks.def.big_run_pg, side), `${ord(o.ranks.def.big_run_pg)} · a game`),
               t3("Longest run allowed", o.def.long_run, "", "this season"));
    tiles.push(a.pos === "QB" || !g ? t3(`${esc(p.team)} 10+ runs`, m ? per(m.off.big_run_pg, 2) : "–", "", "a game") : t3(`${nm} 10+ runs`, per((a.rush10 || 0) / g, 2), "", `${a.rush20 || 0} went 20+`));
  }
  return card("Big plays", `${sznOf(o)} · 1st = allows the fewest`, t3s(tiles));
}
// 4 · pressure and the blitz: the defense's rates, his line's, his quarterback's, and the quarterback blitzed and not
// (the one the defense leans to outlined in blue)
function pressureCard(p, side) {
  const o = advT(p.opp), m = advT(p.team);
  if (!o) return "";
  const qbId = (advP(p.pid) || {}).pos === "QB" ? p.pid : ((((D.depth || {})[p.team] || {}).QB || [])[0] || [])[0], q = advP(qbId) || {};
  const qn = (((D.depth || {})[p.team] || {}).QB || [[0, ""]]).find(x => x[0] === qbId), name = esc(qn ? lastName(qn[1]) : "QB");
  const tiles = [t3("Pressure rate", per(o.def.press_pct) + "%", rcls(o.ranks.def.press_pct, side), `${ord(o.ranks.def.press_pct)} · avg ${per(advLg("def", "press_pct"))}%`),
                 t3("Sack rate", per(o.def.sack_pct) + "%", rcls(o.ranks.def.sack_pct, side), ord(o.ranks.def.sack_pct)),
                 t3("Blitz rate", per(o.def.blitz_pct) + "%", "", `${ord(o.ranks.def.blitz_pct)} · avg ${per(advLg("def", "blitz_pct"))}%`)];
  const rcvr = (advP(p.pid) || {}).pos !== "QB" && PASS_M.indexOf(p.market) < 0;
  if (q.db && !rcvr) tiles.push(t3(`${name} pressured`, per(q.press_pct) + "%", "", m ? `line ${ord(m.ranks.off.press_pct)}` : ""),
                       t3("Bad throws", per(q.bad_pct) + "%", "", "of attempts"), t3("Time to throw", q.ttt ? per(q.ttt, 2) + "s" : "–", "", q.aggr ? `${per(q.aggr)}% tight` : ""));
  const rb = (advP(p.pid) || {}).rblitz;
  if (rb && (advP(p.pid) || {}).pos !== "QB") {                  // a receiver: his share of the targets, blitzed or not
    const heavy = o.def.blitz_pct !== null && o.def.blitz_pct > (advLg("def", "blitz_pct") || 0), nm = esc(lastName(p.player));
    const t = (lab, c, tm, on) => t3(lab, tm ? Math.round(100 * c[0] / tm) + "%" : "–", "", `of tgts · ${c[0] ? per(c[2] / c[0]) : "–"} yds/tgt`, on);
    tiles.push(t(`${nm} blitzed`, rb.b, rb.tb, heavy), t(`${nm} not`, rb.n, rb.tn, !heavy),
               t3("Catch rate", rb.b[0] ? Math.round(100 * rb.b[1] / rb.b[0]) + "%" : "–", "", `not ${rb.n[0] ? Math.round(100 * rb.n[1] / rb.n[0]) + "%" : "–"}`));
  }
  const vb = q.vs_blitz;
  if (vb && vb.b[0] + vb.n[0] >= 30 && !(rb && (advP(p.pid) || {}).pos !== "QB")) {
    const heavy = o.def.blitz_pct !== null && o.def.blitz_pct > (advLg("def", "blitz_pct") || 0);
    const t = (lab, s, on) => t3(lab, s[1] ? per(s[3] / s[1]) : "–", "", `YPA · ${s[1] ? Math.round(s[2] / s[1] * 100) : "–"}% · ${s[4]}-${s[5]}`, on);
    tiles.push(t(`${name} blitzed`, vb.b, heavy), t(`${name} not`, vb.n, !heavy),
               t3("Sacked", `${per(vb.b[0] ? vb.b[6] / vb.b[0] * 100 : null)}%`, "", `not ${per(vb.n[0] ? vb.n[6] / vb.n[0] * 100 : null)}%`));
  }
  return card("Pressure", `${sznOf(o)} · ${esc(p.opp)} rush, ${esc(p.team)} passer`, t3s(tiles));
}
// 5 · who covers: the defense's most targeted defenders (PFR coverage), their passer rating allowed colored for the side
function coverCard(p, side) {
  const rows = (((D.adv || {}).cover || {})[p.opp] || []).slice(0, 8);
  if (!rows.length) return "";
  const st = s => s ? `<span class="tg ${INJ_C[s] || "tn"}">${INJ_S[s] || esc(s)}</span>` : "";
  const rc = r => r === null ? "" : r >= 105 ? (side !== "under" ? "up" : "dn") : r <= 80 ? (side !== "under" ? "dn" : "up") : "";
  return card(`Who covers · ${esc(p.opp)}`, "this season · targeted as the defender",
    `<table class="vs cov"><colgroup><col style="width:46%"><col><col><col></colgroup><thead><tr><th>DEFENDER</th><th>TGT</th><th>YDS/T</th><th>RTG</th></tr></thead><tbody>${rows.map(r =>
    `<tr${r[11] === "Out" || r[11] === "Doubtful" ? ' class="out"' : ""}><td>${esc(initialName(r[1]))} <small>${esc(r[2] || "")}</small>${st(r[11])}</td><td>${r[3]}</td><td>${r[3] ? per(r[5] / r[3]) : "–"}</td><td><b class="${rc(r[8])}">${r[8] === null ? "–" : Math.round(r[8])}</b></td></tr>`).join("")}</tbody></table>`);
}
// 5b · man vs zone (nflverse's coverage calls, out after a season: last season's until then): his yards and targets a
// route against each, how often he runs a route, and how much man the defense plays. The coverage the defense leans
// to is outlined in blue; his number there is green when it is his better one (for an over; red for an under)
function manZoneCard(p, side) {
  const a = advP(p.pid) || {}, v = a.vcov, M = (D.adv || {}).man || {}, om = (M.teams || {})[p.opp];
  if (!v || v.man[0] + v.zone[0] < 60) return "";
  const nm = esc(lastName(p.player)), yprr = c => c[0] ? c[3] / c[0] : null, tprr = c => c[0] ? c[1] / c[0] : null;
  const ym = yprr(v.man), yz = yprr(v.zone), lean = om === undefined || M.lg === undefined ? null : om > M.lg ? "man" : "zone";
  const better = ym === null || yz === null ? null : ym > yz ? "man" : "zone";
  const tone = k => lean === k && better ? ((better === k) === (side !== "under") ? "up" : "dn") : "";
  const t = (k, lab) => { const c = v[k]; return t3(`${nm} vs ${lab}`, per(yprr(c), 2), tone(k), `yds/rt · ${per(tprr(c), 2)} tgt/rt`, lean === k); };
  const tiles = [t("man", "man"), t("zone", "zone"), t3("Route rate", v.rt[1] ? Math.round(100 * v.rt[0] / v.rt[1]) + "%" : "–", "", "of dropbacks")];
  if (om !== undefined) tiles.push(t3(`${esc(p.opp)} man`, per(om) + "%", "", `avg ${per(M.lg)}%`, lean === "man"), t3(`${esc(p.opp)} zone`, per(100 - om) + "%", "", `avg ${per(100 - M.lg)}%`, lean === "zone"),
    t3("TDs", `${v.man[4]} · ${v.zone[4]}`, "", "vs man · zone"));
  const ss = (a.vcov_season || "").slice(0, 4), ms = (M.season || "").slice(0, 4);
  return card("Man vs zone", `${ss} · ${v.man[0] + v.zone[0]} routes${ms && ms !== ss ? ` · ${esc(p.opp)} ${ms}` : ""} · out after each season`, t3s(tiles));
}
// 6 · the run defense (by gap: the field chart): stacked boxes, contact; his own contact
function runCard(p, side) {
  const o = advT(p.opp), a = advP(p.pid) || {}, nm = esc(lastName(p.player));
  if (!o) return "";
  const tiles = [t3("8+ in the box", per(o.def.box8_pct) + "%", rcls(o.ranks.def.box8_pct, side), `${ord(o.ranks.def.box8_pct)} · avg ${per(advLg("def", "box8_pct"))}%`),
                 t3("Before contact", per(o.def.ybc, 2), rcls(o.ranks.def.ybc, side), `${ord(o.ranks.def.ybc)} · avg ${per(advLg("def", "ybc"), 2)}`),
                 t3("10+ runs allowed", per(o.def.big_run_pg, 2), rcls(o.ranks.def.big_run_pg, side), ord(o.ranks.def.big_run_pg))];
  if (a.ybc !== undefined) tiles.push(t3(`${nm} before`, per(a.ybc, 2), "", "contact"), t3(`${nm} after`, per(a.yac_r, 2), "", `${a.brk_r || 0} broken`));
  if (a.ryoe !== undefined && a.ryoe !== null) tiles.push(t3("Over expected", (a.ryoe > 0 ? "+" : "") + per(a.ryoe, 2), "", `${per(a.box8)}% vs 8+ box`));
  return card(`${esc(p.opp)} run defense`, `${sznOf(o)} · 1st = the toughest`, t3s(tiles));
}
// 7 · play calling: both teams' pass rate over expected (nflverse's xpass), neutral pass rate, plays and pace
function callCard(p) {
  const A = advT(p.team), B = advT(p.opp), Ta = (D.teams || {})[p.team] || {}, Tb = (D.teams || {})[p.opp] || {};
  if (!A || !B) return "";
  const sg = v => v === null || v === undefined ? "–" : (v > 0 ? "+" : "") + per(v) + "%";
  const row = (lab, a, b) => `<tr><td>${lab}</td><td>${a}</td><td>${b}</td></tr>`;
  return card("Play calling", "this season", `<table class="gst"><thead><tr><th></th><th>${esc(p.team)}</th><th>${esc(p.opp)}</th></tr></thead><tbody>
    ${row("Pass over expected", sg(A.off.proe), sg(B.off.proe))}
    ${row("Neutral pass rate", Ta.neutral_pass ? Math.round(Ta.neutral_pass * 100) + "%" : "–", Tb.neutral_pass ? Math.round(Tb.neutral_pass * 100) + "%" : "–")}
    ${row("Plays a game", per(Ta.plays), per(Tb.plays))}
    ${row("Seconds a play", per(Ta.sec_play), per(Tb.sec_play))}</tbody></table>`);
}
// the cards each market shows: only the ones that bear on it (a rushing prop: no coverage, a catch prop: no run defense)
function advCardsFor(p) {
  const m = p.market, pos = (p.ctx || {}).pos || "", rb = pos === "RB" || pos === "FB";
  if (m === "kick_pts" || m === "fg_made" || m === "sacks") return [];
  if (["rec", "rec_yds", "long_rec"].indexOf(m) >= 0) return ["field", "big", "pressure", "cover", "manzone"].concat(m === "long_rec" ? [] : ["call"]);
  if (["rush_yds", "rush_att", "long_rush"].indexOf(m) >= 0) return ["field", "big", "run"].concat(m === "long_rush" ? [] : ["call"]);
  if (m === "rush_rec_yds") return ["field", "big", "run", "manzone", "call"];
  if (m === "pass_rush_yds") return ["field", "big", "pressure", "call"];
  if (PASS_M.indexOf(m) >= 0) return ["field", "big", "pressure", "cover"].concat(m === "long_comp" ? [] : ["call"]);
  if (m === "anytime_td") return pos === "QB" ? ["field"] : rb ? ["field", "big", "run"] : ["field", "big", "cover", "manzone"];
  return ["field"];
}
function nflAdvCards(p, mp) {
  const side = ST.side, cards = advCardsFor(p), on = k => cards.indexOf(k) >= 0;
  const put = (id, html) => { const el = $("#" + id, mp); if (el) el.innerHTML = html || ""; };
  if (on("field")) bindField(p, mp);
  if (on("big")) put("nbg", bigCard(p, side));
  if (on("pressure")) put("npr", pressureCard(p, side));
  if (on("cover")) put("ncv", coverCard(p, side));
  if (on("manzone")) put("nmz", manZoneCard(p, side));
  if (on("run")) put("nrd", runCard(p, side));
  if (on("call")) put("ncl", callCard(p));
}
function nflVsTable() {
  const el = $("#vst");
  if (!el || !MUP) return;
  if (!MUP.rows) { el.innerHTML = '<div class="vsk">' + '<div class="sk"></div>'.repeat(8) + "</div>"; return; }
  const mk = MUP.mkt, all = MUP.rows.filter(r => r[5] === MUP.grp && r[6][mk] !== null && r[6][mk] !== undefined);
  const rows = MUP.more ? all : all.slice(0, 8);
  if (!rows.length) { el.innerHTML = '<div class="empty"><b>No games</b></div>'; return; }
  const lgv = (((D.ranks || {})[gameOf(MUP.p.gid).date] || {}).lg || {})[MUP.grp] || {};
  el.innerHTML = `<table class="vs"><colgroup><col style="width:35.5%"><col style="width:18.5%"><col style="width:15.5%"><col style="width:12%"><col></colgroup>
    <thead><tr><th>PLAYER</th><th>${esc((TAB[mk] || mk).toUpperCase())}</th><th>LINE</th><th>WEEK</th><th>DATE</th></tr></thead><tbody>${lgv[mk] !== undefined ? `<tr class="lga"><td>League avg</td><td>${r1(lgv[mk])}</td><td></td><td></td><td class="cd">a game</td></tr>` : ""}${rows.map(r => {
      const d = r[0].slice(5).split("-").map(Number).join("/"), wk = r[1].split("_")[1], v = r[6][mk], ln = (r[7] || {})[mk];
      const c = ln === undefined ? "" : v > ln ? "up" : v < ln ? "dn" : "";
      return `<tr data-g="${esc(r[1])}" data-t="${esc(r[2])}" data-pid="${r[3]}"><td>${esc(initialName(r[4]))}</td><td><span class="rsb ${c}">${c ? `<i class="${c}">${c === "up" ? "▲" : "▼"}</i>` : ""}${v}</span></td><td${ln === undefined ? ' class="nil"' : ""}>${ln === undefined ? "–" : ln}</td><td>${+wk}</td><td class="cd"><b>${esc(r[2])}</b> ${d}</td></tr>`; }).join("")}</tbody></table>

    ${all.length > 8 ? `<button class="vsm" id="vsm" aria-expanded="${MUP.more}">${MUP.more ? "Less Results" : "More Results"}${ICON.down}</button>` : ""}`;
  const m = $("#vsm", el); if (m) m.onclick = () => { MUP.more = !MUP.more; resize(el, vsTable); };
  $$("tr[data-g]", el).forEach(t => { t.onclick = () => boxSheet(t.dataset.g, t.dataset.t, {market: mk, pid: +t.dataset.pid});
    t.onpointerdown = () => boxGet(t.dataset.g).catch(() => {}); });
}
// ── depth charts (ESPN, via nfl_research.depth_charts): each slate team's QB, RBs, WRs, TE and K, the starters first,
// a listed player tagged with his status; a tap opens the player ──
function depthView() {
  const gs = D.games.filter(g => g.date === ST.date && (ST.gid === "all" || g.gid === ST.gid)), DC = D.depth || {};
  if (!gs.length) return '<div class="empty"><b>No games</b></div>';
  const stat = (t, pid) => { const e = (((D.inj_report || {})[ST.date + "|" + t] || {}).players || []).find(x => x.pid === pid); return e ? e.status : null; };
  const team = t => { const d = DC[t] || {};
    const row = (k, n) => (d[k] || []).slice(0, n).map(([pid, name], i) => { const st = stat(t, pid);
      return `<button class="lus${i === 0 ? "" : " bk2"}" data-vp="${pid}"><span class="av">${head(pid)}</span><b${fitw(lastName(name), 58 + (VW - 402) / 5, 12, 600)}>${esc(lastName(name))}</b><i>${k}${i + 1}${st ? ` · <em class="lq">${INJ_S[st] || esc(st)}</em>` : ""}</i></button>`; }).join("");
    return `<div class="lut"><div class="luth">${logo(t, "")}<b>${esc(t)}</b><span class="tg tn">ESPN</span></div><div class="lur dcr">${row("QB", 2)}${row("RB", 3)}${row("WR", 5)}${row("TE", 2)}${row("K", 1)}</div></div>`; };
  return gs.map(g => `<div class="lug"><div class="lugh"><span>${esc(g.away)} @ ${esc(g.home)}</span><span>${when(g)}</span></div>${[g.away, g.home].map(team).join("")}</div>`).join("");
}
// ── the NHL's pieces: the league sheet, his line, usage, game script, box score, the Matchup page, the lines ──
function nhlLeagueSheet() {
  const b = D.sources.books, bk = k => b[k] ? (b[k].stale ? `${Math.round(b[k].age_min)} min old` : "live") : "—";
  openSheet(`<h2 id="sht">Pickz</h2><div class="kv"><span>League</span><b>NHL ✓</b></div>
    <div class="kv"><span>Props updated</span><b id="upd">${ago(D.generated_at)}</b></div>
    <div class="kv"><span>FanDuel prices</span><b>${bk("fd")}</b></div><div class="kv"><span>DraftKings prices</span><b>${bk("dk")}</b></div>
    <div class="kv"><span>Box scores through</span><b>${esc((D.sources.logs || {}).through || "—")}</b></div>
    <div class="kv"><span>Seasons</span><b>${esc(((D.sources.logs || {}).seasons || []).map(x => x.slice(0, 4)).join(" · "))}</b></div>
    <div class="kv"><span>Injuries</span><b>ESPN</b></div>
    <div class="kv"><span>Projection model</span><b>None for the NHL</b></div>
    <div class="kv"><span>Picks or bets</span><b><span class="tg tf" style="margin:0">NONE · RESEARCH ONLY</span></b></div>
    <div class="acts"><a class="btn" href="index.html" style="display:flex;align-items:center;justify-content:center;text-decoration:none">Back to Pickz</a><button class="btn pri" id="lg-ok">Done</button></div>`, s => { $("#lg-ok", s).onclick = closeSheet; });
}
// his place in his team's last game (nhl_onoff: the forward lines and defense pairs at five on five, the power-play
// units); a goalie: tonight's expected starter (ESPN)
function nhlSpot(t, pid) {
  const d = (D.depth || {})[t] || {}, a = [];
  (d.F || []).forEach((u, i) => { if (u.some(x => x[0] === pid)) a.push("L" + (i + 1)); });
  (d.D || []).forEach((u, i) => { if (u.some(x => x[0] === pid)) a.push("D" + (i + 1)); });
  ["PP1", "PP2"].forEach(k => { if ((d[k] || []).some(x => x[0] === pid)) a.push(k); });
  return a;
}
function nhlDepthRow(p) {
  if ((p.ctx || {}).pos === "G" || p.market === "saves") {
    const gl = ((gameOf(p.gid) || {}).goalies || {})[p.team];
    if (!gl) return "";
    return `<div class="kv"><span>Starting goalie <small>ESPN</small></span><b>${gl.pid === p.pid ? `Starting · ${esc(gl.status)}` : `${esc(nameOf(gl.name))} · ${esc(gl.status)}`}</b></div>`;
  }
  const a = nhlSpot(p.team, p.pid), d = (D.depth || {})[p.team];
  if (!d) return "";
  return `<div class="kv"><span>Last game's lines</span><b>${a.length ? a.join(" · ") : "Not on a line"}</b></div>`;
}
// ── usage: his ice time and shots in this window against his season, his team's power-play time or shots ──
function nhlUsageCard(p, win) {
  const logs = logsOf(p), cur = logs.filter(l => seasonOf(l.date) === D.season), gk = (p.ctx || {}).pos === "G" || p.market === "saves";
  const tile = (lab, f, d, unit) => { const a = avgOf(win, f), b = avgOf(cur, f), u = unit || "";
    const mv = a !== null && b !== null && Math.abs(a - b) >= (d ? .1 : .5) ? (a > b ? "up" : "dn") : "";
    return t3(lab, fx(a, d) + u, mv, `${mv ? (mv === "up" ? "▲" : "▼") + fx(Math.abs(a - b), d) + " · " : ""}szn ${fx(b, d)}${u}`); };
  const ts = gk ? [tile("TOI", l => l.min, 1), tile("Shots vs", l => l.sa, 1), tile("Saves", l => l.saves, 1), tile("Goals vs", l => l.ga, 1),
                   t3("Starts", `${win.filter(l => l.starter === 1).length}/${win.length}`, "", "in view")]
    : [tile("TOI", l => l.min, 1), tile("Even", l => l.ev_min, 1), tile("PP TOI", l => l.pp_min, 1), tile("SH TOI", l => l.sh_min, 1),
       tile("Shifts", l => l.shifts, 1), tile("SOG", l => l.shots, 1), tile("Attempts", l => l.attempts, 1), tile("SOG share", l => l.shot_share, 0, "%"),
       tile("PP share", l => l.pp_share, 0, "%")];
  const spot = gk ? [] : nhlSpot(p.team, p.pid);
  let html = `<h3>Usage <small class="hs2">${win.length} games in view · against his season${spot.length ? " · " + spot.join(" · ") : ""}</small></h3>${t3s(ts)}`;
  const U = ((D.usage || {})[p.team] || []).filter(e => e.now), key = p.market === "shots" || p.market === "blocks" ? "sog" : "pp", lab = key === "sog" ? "shots" : "power-play time";
  if (U.length && !gk) {
    const top = U.slice().sort((a, b) => b.share[key] - a.share[key]).slice(0, 6), mx = Math.max(...top.map(e => e.share[key]), 1);
    html += `<h3 style="margin-top:18px">${esc(p.team)} ${lab} share <small class="hs2">this season</small></h3><div class="box0 usd">${top.map(e =>
      `<button class="usr${e.pid === p.pid ? " me" : ""}" data-vp="${e.pid}"><span>${esc(lastName(e.name))} <i>${esc(e.pos || "")}</i></span><span class="usb"><i style="width:${(e.share[key] / mx * 100).toFixed(1)}%"></i></span><b>${e.share[key]}%</b></button>`).join("")}</div>`;
  }
  return html;
}
// ── game script: tonight's moneyline and total (FanDuel), and his stat in wins and losses, one-goal games and 3+ ──
function nhlGameScript(p, g, logs, line, side) {
  const L = g.lines || {}, ml = L.ml;
  if (!p.team) return "";
  const st = l => statValue(l, p.market), avg = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? r1(v.reduce((a, b) => a + b, 0) / v.length) : "–"; };
  const rate = xs => { const v = xs.map(st).filter(x => x !== null); return v.length ? Math.round(v.filter(x => side === "under" ? x < line : x > line).length / v.length * 100) + "%" : "–"; };
  const win = ml ? (p.home ? ml.home : ml.away) : null, odds = ml ? (p.home ? ml.home_odds : ml.away_odds) : null;
  const cols = [["Won", l => l.margin !== null && l.margin > 0], ["Lost", l => l.margin !== null && l.margin < 0],
                ["1-goal", l => l.margin !== null && Math.abs(l.margin) === 1], ["3+ goals", l => l.margin !== null && Math.abs(l.margin) >= 3]];
  const grp = cols.map(c => logs.filter(c[1]));
  const row = (lab, f) => `<tr><td>${lab}</td>${grp.map(xs => `<td>${f(xs)}</td>`).join("")}</tr>`;
  const tag = win !== null && win >= .65 ? '<span class="tg tf">BIG FAVORITE</span>' : win !== null && win <= .35 ? '<span class="tg tf">BIG UNDERDOG</span>' : "";
  return `<h3>Game Script${tag ? " " + tag : ""}</h3><div class="box0">
    ${win !== null ? `<div class="kv"><span>Moneyline</span><b>${esc(p.team)} ${Math.round(win * 100)}% to win${odds ? ` <small class="mut">${american(odds)}</small>` : ""}${L.total ? " · Total " + L.total : ""}</b></div>`
      : L.total ? `<div class="kv"><span>Total</span><b>${L.total}</b></div>` : ""}
    <table class="gst"><thead><tr><th></th>${cols.map(c => `<th>${c[0]}</th>`).join("")}</tr></thead><tbody>
    ${row("Games", xs => xs.length)}${row("TOI", xs => { const v = avgOf(xs, l => l.min); return v === null ? "–" : r1(v); })}${row(esc(NAME[p.market]), avg)}
    ${row(`${side === "under" ? "Under" : "Over"} ${line}`, rate)}</tbody></table></div>`;
}
// ── the box score (docs/nhlbox/{gid}.json, nhl_research.box_files): skaters, then goalies ──
const NHL_BX = ["min", "goals", "assists", "points", "shots", "hits", "blocks", "ppp", "pm", "pim", "pp_min", "saves", "sa"];
const NHL_BXS = [["TOI", r => r.min === null || r.min === undefined ? "" : (+r.min).toFixed(1)], ["G", r => r.goals], ["A", r => r.assists], ["PTS", r => r.points],
                 ["SOG", r => r.shots], ["HIT", r => r.hits], ["BLK", r => r.blocks], ["PPP", r => r.ppp], ["+/-", r => r.pm === null || r.pm === undefined ? "" : (r.pm > 0 ? "+" : "") + r.pm]];
const NHL_BXG = [["TOI", r => r.min === null || r.min === undefined ? "" : (+r.min).toFixed(1)], ["SV", r => r.saves], ["SA", r => r.sa],
                 ["SV%", r => r.sa ? (r.saves / r.sa).toFixed(3).replace(/^0/, "") : ""]];
const NHL_BX_HI = {points: ["PTS"], goals: ["G"], assists: ["A"], shots: ["SOG"], blocks: ["BLK"], ppp: ["PPP"], saves: ["SV"]};
function nhlBxTable(t, p) {
  const hi = NHL_BX_HI[p.market] || [], rows = t.players.map(x => { const r = {}; NHL_BX.forEach((c, i) => r[c] = x[3 + i]); return [x, r]; });
  const td = (lab, v) => `<td${hi.indexOf(lab) >= 0 ? ' class="hi"' : ""}>${v === null || v === undefined ? "" : v}</td>`;
  const tbl = (head, cols, rs) => rs.length ? `<table class="bx"><thead><tr><th>${head}</th>${cols.map(([c]) => `<th${hi.indexOf(c) >= 0 ? ' class="hi"' : ""}>${c}</th>`).join("")}</tr></thead>
    <tbody>${rs.map(([x, r]) => `<tr data-vp="${x[0]}"${x[0] === p.pid ? ' class="me"' : ""}><td>${esc(nameOf(x[1]))} <small style="color:var(--l3)">${esc(x[2])}</small></td>${cols.map(([c, f]) => td(c, f(r))).join("")}</tr>`).join("")}</tbody></table>` : "";
  return `<div class="bxw">${tbl("SKATERS", NHL_BXS, rows.filter(([x]) => x[2] !== "G"))}${tbl("GOALIES", NHL_BXG, rows.filter(([x]) => x[2] === "G"))}</div>`;
}
// ── the Matchup page, hockey's: the grade and its parts, the game around it, the defense's last games against his
// group (D.vs) ──
function nhlMatchup() {
  const p = MUP.p, c = p.ctx || {}, g = gameOf(p.gid), side = ST.side, gr = grade(p, side), mp = $("#mp"), rkT = (D.ranks || {})[g.date] || {};
  const dd = (k, opts, cur) => `<label class="dd"><span>${esc((opts.find(o => o[0] === cur) || opts[0])[1])}</span>${ICON.down}
    <select data-dd="${k}" aria-label="Stat">${opts.map(([v, t]) => `<option value="${v}"${v === cur ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
  const L = g.lines || {}, ml = L.ml, win = ml ? (p.home ? ml.home : ml.away) : null;
  const T = (D.teams || {})[p.opp] || {}, Tm = (D.teams || {})[p.team] || {}, gl = (g.goalies || {})[p.opp];
  const mks = (MUP.grp && rkT.dvp && rkT.dvp[MUP.grp] ? Object.keys(rkT.dvp[MUP.grp]) : []).filter(m => NAME[m]);
  if (mks.indexOf(MUP.mkt) < 0) MUP.mkt = mks[0] || p.market;
  mp.innerHTML = `<div class="ph"><button class="cb bk" aria-label="Back">${ICON.back}</button>
      <div class="ph-t"><b${fitw(p.player + " vs " + (p.opp || ""), VW - 220, 14.3, 600)}>${esc(p.player)} vs ${esc(p.opp || "")}</b><span>Matchup</span></div><span class="sp2"></span>
      <button class="cb" id="mpm" aria-label="Menu">${ICON.ham}</button></div>
    <div class="mpc">
      <div class="mpg"><span>${side === "under" ? "Under" : "Over"} <b>${DT.line === null ? "" : DT.line}</b> ${esc(NAME[p.market])}</span>${muScale(gr)}</div>
      <div class="mpx w1">${muRank(`DvP · ${esc(short(p.market))} to ${GRPN[c.group] || "his position"}`, c.dvp_rank, c.teams, side, c.allow !== undefined ? `${r1(c.allow)} a game, league ${r1(c.lg)}` : "")}
      ${muRank("Goals allowed", c.def_rank, c.teams, side, T.ga !== undefined ? r1(T.ga) + " a game" : "")}
      ${muRank("Shots allowed", T.sa_rank, c.teams, side, T.sa !== undefined ? r1(T.sa) + " a game" : "")}
      ${muTile(esc(p.opp) + " pace", c.pace_rank ? ord(c.pace_rank) : "", (c.pace_rank ? "most shots" : "") + (T.pace ? `${c.pace_rank ? " · " : ""}${r1(T.pace)} both teams` : ""))}
      ${muTile("Special teams", `${esc(p.team)} PP ${Tm.pp !== null && Tm.pp !== undefined ? Tm.pp + "%" : "–"}`, `${esc(p.opp)} PK ${T.pk !== null && T.pk !== undefined ? T.pk + "%" : "–"}`)}
      ${gl ? muTile(esc(p.opp) + " goalie", esc(nameOf(gl.name)), esc(gl.status)) : ""}
      ${win !== null || L.total ? muTile("Game", win !== null ? `${esc(p.team)} ${Math.round(win * 100)}% to win` : "Total " + L.total, win !== null && L.total ? "Total " + L.total : "") : ""}</div>
      <div class="mpft"><div><span>Regular Season</span><b>${esc(D.season.slice(0, 4))}</b></div>
        <button class="cb" id="mpi" aria-label="How the ranks are built">${ICON.info}</button><button class="cb" id="mpsh" aria-label="Share">${ICON.share}</button></div>
    </div>
    <h2 class="mpt">${esc(p.opp || "")} Team Defense</h2>
    ${muRail()}
    <div class="mpf"><span>Recent Games</span>${dd("mkt", mks.map(m => [m, TAB[m] || NAME[m]]), MUP.mkt)}</div>
    <div id="vst"></div>`;
  $(".bk", mp).onclick = () => history.back();
  $(".ph", mp).onclick = e => { if (!e.target.closest("button")) mp.scrollTo({top: 0, behavior: REDUCED ? "auto" : "smooth"}); };
  $("#mpm", mp).onclick = leagueSheet;
  $("#mpsh", mp).onclick = () => { const url = location.href; if (navigator.share) navigator.share({title: `${p.player} vs ${p.opp}`, url: url}).catch(() => {}); else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => toast("Link copied")); };
  $("#mpi", mp).onclick = () => openSheet(`<h2 id="sht">Ranks</h2>
    <div class="kv"><span>Teams ranked</span><b>${c.teams || "—"}</b></div>
    <div class="kv"><span>${esc(p.opp || "")} games this season</span><b>${c.rank_n != null ? c.rank_n : c.opp_games || 0}</b></div>
    <div class="kv"><span>DvP</span><b>total allowed to the position, a game</b></div>
    <div class="kv"><span>Before 5 games</span><b>last season's rank</b></div>
    <div class="kv"><span>1st</span><b>the toughest</b></div>
    <div class="acts"><button class="btn pri" id="mpi-ok">Done</button></div>`, s => { $("#mpi-ok", s).onclick = closeSheet; });
  $$("[data-dd]", mp).forEach(sel => sel.onchange = () => {
    MUP[sel.dataset.dd] = sel.value; MUP.more = false;
    $("span", sel.parentNode).textContent = sel.options[sel.selectedIndex].text;
    vsTable();
  });
  muRailOn(mp);
  vsTable();
}
function nhlVsTable() {
  const el = $("#vst");
  if (!el || !MUP) return;
  const rows0 = MUP.rows || [], mk = MUP.mkt, all = rows0.filter(r => r[5] === MUP.grp && r[6][mk] !== null && r[6][mk] !== undefined);
  const rows = all.slice(0, MUP.more ? 30 : 10);
  if (!rows.length) { el.innerHTML = '<div class="empty"><b>No games</b></div>'; return; }
  const lgv = (((D.ranks || {})[gameOf(MUP.p.gid).date] || {}).lg || {})[MUP.grp] || {};
  el.innerHTML = `<table class="vs"><colgroup><col style="width:44%"><col style="width:18%"><col style="width:16%"><col></colgroup>
    <thead><tr><th>PLAYER</th><th>${esc((TAB[mk] || mk).toUpperCase())}</th><th>TOI</th><th>DATE</th></tr></thead><tbody>${lgv[mk] !== undefined ? `<tr class="lga"><td>League avg</td><td>${r1(lgv[mk])}</td><td></td><td class="cd">a game</td></tr>` : ""}${rows.map(r => {
      const d = r[0].slice(5).split("-").map(Number).join("/");
      return `<tr data-g="${esc(r[1])}" data-t="${esc(r[2])}" data-pid="${r[3]}"><td>${esc(initialName(r[4]))}</td><td><span class="rsb">${r[6][mk]}</span></td><td>${r[6].min === null || r[6].min === undefined ? "–" : (+r[6].min).toFixed(1)}</td><td class="cd"><b>${esc(r[2])}</b> ${d}</td></tr>`; }).join("")}</tbody></table>
    ${all.length > 10 ? `<button class="vsm" id="vsm" aria-expanded="${MUP.more}">${MUP.more ? "Less Results" : "More Results"}${ICON.down}</button>` : ""}`;
  const m = $("#vsm", el); if (m) m.onclick = () => { MUP.more = !MUP.more; resize(el, vsTable); };
  $$("tr[data-g]", el).forEach(t => { t.onclick = () => boxSheet(t.dataset.g, t.dataset.t, {market: mk, pid: +t.dataset.pid});
    t.onpointerdown = () => boxGet(t.dataset.g).catch(() => {}); });
}
// ── the lines (nhl_research.depth, from nhl_onoff): each slate team's forward lines, defense pairs and power-play units in
// its last game, each with his ice time that game; tonight's expected goalie (ESPN); a listed player tagged; a tap opens him ──
function nhlLinesView() {
  const gs = D.games.filter(g => g.date === ST.date && (ST.gid === "all" || g.gid === ST.gid)), DC = D.depth || {};
  if (!gs.length) return '<div class="empty"><b>No games</b></div>';
  const stat = (t, pid) => { const e = (((D.inj_report || {})[ST.date + "|" + t] || {}).players || []).find(x => x.pid === pid); return e ? e.status : null; };
  const team = (t, g) => { const d = DC[t], gl = (g.goalies || {})[t];
    if (!d) return `<div class="lut"><div class="luth">${logo(t, "")}<b>${esc(t)}</b><span class="tg tn">NO GAME YET</span></div></div>`;
    const toi = d.toi || {}, tile = (pid, name, lab) => { const st = stat(t, pid), m = toi[String(pid)];
      return `<button class="lus" data-vp="${pid}"><span class="av">${head(pid)}</span><b${fitw(lastName(name), 58 + (VW - 402) / 5, 12, 600)}>${esc(lastName(name))}</b><i>${lab}${m !== undefined ? " · " + (+m).toFixed(1) : ""}${st ? ` · <em class="lq">${INJ_S[st] || esc(st)}</em>` : ""}</i></button>`; };
    const units = (k, lab, cls, pre) => (d[k] || []).length ? `<div class="nhs">${lab}</div><div class="lur ${cls}">${d[k].map((u, i) => u.map(([pid, name]) => tile(pid, name, pre + (i + 1))).join("")).join("")}</div>` : "";
    const pp = k => (d[k] || []).length ? `<div class="nhs">${k}</div><div class="lur">${d[k].map(([pid, name]) => tile(pid, name, k)).join("")}</div>` : "";
    const dd = d.date ? (+d.date.slice(5, 7)) + "/" + (+d.date.slice(8)) : "";
    return `<div class="lut"><div class="luth">${logo(t, "")}<b>${esc(t)}</b><span class="tg tn">LAST GAME${dd ? " " + dd : ""}</span>${gl ? `<em>G ${esc(lastName(gl.name))} · ${esc(gl.status)}</em>` : ""}</div>
      ${units("F", "FORWARDS · EVEN STRENGTH", "nh3", "L")}${units("D", "DEFENSE", "nh2", "D")}${pp("PP1")}${pp("PP2")}</div>`; };
  return gs.map(g => `<div class="lug"><div class="lugh"><span>${esc(g.away)} @ ${esc(g.home)}</span><span>${when(g)}</span></div>${[g.away, g.home].map(t => team(t, g)).join("")}</div>`).join("");
}
// ── data ──
// what a row, a prop's rates and an open page are built from: on a refresh, props whose signature did not move keep
// their built rows and rates (no headshot re-decoded, no rate recomputed), and an open page re-renders only if its own did
const sigOf = p => { const g = gameOf(p.gid) || {};
  return JSON.stringify(p) + "|" + g.state + "|" + (((D.injuries[g.date + "|" + p.pid] || {}).official || {}).status || "") + "|" + ((D.players[String(p.pid)] || {}).logs || []).length; };
const pageSig = id => { const p = propFor(id); if (!p) return ""; const g = gameOf(p.gid) || {};
  const around = JSON.stringify([D.injuries[g.date + "|" + p.pid] || null, (D.inj_report || {})[g.date + "|" + p.team] || null, D.absences[g.date + "|" + p.team] || null]);
  return p.v ? "v" + around : sigOf(p) + JSON.stringify(g) + around + JSON.stringify([D.related[p.id] || null, D.sources.books]); };
let LOADED_AT = 0, PDOWN = false, REDRAW = false, FRESH = false, SAVED_AT = 0, HIDDEN_AT = 0;
// the slate is chosen for the user (slateDay) at a launch and on a return after 30+ minutes away, until they pick a day
let AUTO_DAY = true;
// the last data this phone loaded (Cache Storage), drawn at once on a launch while the fresh copy downloads
const CACHE = "pickz-data", BUILD = "__BUILD__";   // BUILD: this code's version (build_id), the worker's too
function cacheRead() {
  try { return caches.open(CACHE).then(c => c.match(dataUrl())).then(r => r ? r.json() : null).catch(() => null); }
  catch (e) { return Promise.resolve(null); }
}
function cacheWrite(text) {
  if (Date.now() - SAVED_AT < 600000) return;               // at most every 10 minutes: it is 4-5 MB
  SAVED_AT = Date.now();
  const u = dataUrl();
  try { caches.open(CACHE).then(c => c.put(u, new Response(text, {headers: {"Content-Type": "application/json"}}))).catch(() => {}); } catch (e) {}
}
// once the fresh data is in: what the other views read, so they open without a wait
function prefetch() { if (SPORT === "nba") { refsLoad(); rolesLoad(); playerIndex(); } prefetchOther(); }
function redrawPage() {
  if (PDOWN) { REDRAW = true; return; }                  // mid-drag or mid-tap: after the finger lifts
  REDRAW = false;
  if (!CUR) return;
  const pg = $("#pg"), py = pg.scrollTop, logOpen = !!$("#plog details[open]");
  const cx = $("#chw"), sx = cx ? cx.scrollLeft : 0;
  renderProp(); pg.scrollTop = py; afterWrites(() => { const c2 = $("#chw"); if (c2 && cx === c2) c2.scrollLeft = sx; });
  const d = $("#plog details"); if (d && logOpen) d.open = true;
}
document.addEventListener("pointerdown", () => { PDOWN = true; }, true);
["pointerup", "pointercancel"].forEach(t => document.addEventListener(t, () => { PDOWN = false; if (REDRAW) setTimeout(redrawPage, 0); }, true));
function load() {
  if (!D) { LOADING = true; render(); }
  const boot = !FRESH;
  if (boot) { busy(true); cacheRead().then(j => { if (j && !D && !FRESH) apply(j); }); }
  const sp = SPORT;
  return getf(dataUrl() + "?t=" + Date.now(), {cache: "no-store"}).then(r => { if (!r.ok) throw new Error("HTTP " + r.status);
      if (sp === SPORT) LAST_MOD = r.headers.get("Last-Modified") || LAST_MOD; return r.text(); })
    .then(text => D ? calm(4000).then(() => text) : text)            // a refresh lands between movements, never in one
    .then(text => {
      const j = JSON.parse(text);
      if (sp !== SPORT) { DATA[sp] = j; return true; }              // switched sports while it downloaded: keep it for later
      DATA[sp] = j;
      if (D && FRESH && !AUTO_DAY && j.generated_at === D.generated_at) { LOADED_AT = Date.now(); return true; }   // nothing new: no redraw
      FRESH = true; apply(j); cacheWrite(text); AUTO_DAY = false;
      if (boot) { busy(false); setTimeout(prefetch, 1500); }
      return true;
    })
    .catch(e => { if (boot) busy(false); LOADING = false; ERR = e.message || String(e); if (!D) render(); else { const u = $("#upd"); if (u) u.textContent = "Refresh failed"; } return false; });
}
// fresh data on every tap (the user: "every time you click a button ... refresh in the background"): a HEAD for the
// file's Last-Modified, no body, at most every 8 s; only when the server has written a new one (every ~2 minutes),
// the download, in the background, the screen redrawn in place as on any refresh. Also every 30 s while open
let LAST_MOD = null, CHECK_AT = 0, CHECKING = false;
function freshen() {
  if (!D || !FRESH || CHECKING || document.hidden || Date.now() - CHECK_AT < 8000) return;
  CHECKING = true; CHECK_AT = Date.now();
  const sp = SPORT;
  fetch(dataUrl() + "?t=" + Date.now(), {method: "HEAD", cache: "no-store"})
    .then(r => { const m = r.ok ? r.headers.get("Last-Modified") : null; return sp === SPORT && m && m !== LAST_MOD ? load() : null; })
    .catch(() => null).then(() => { CHECKING = false; if (sp !== SPORT) { CHECK_AT = 0; freshen(); } });   // the league tapped mid-check: the new one's
}
// a payload onto the page (the cached copy at a launch, then each fresh one)
function apply(j) {
  if ((j.sport || "nba") !== SPORT) { DATA[j.sport || "nba"] = j; return; }   // the other sport's (a switch mid-download)
  const first = !D, was = D ? new Map(D.props.map(p => [p.id, sigOf(p)])) : null, pg0 = CUR && D ? pageSig(CUR) : null;
  D = j; DATA[SPORT] = j; ERR = null; LOADING = false; LOADED_AT = Date.now(); VP = new Map(); REFS = null; ROLES = null;
  if (was) {
    const now = new Map(D.props.map(p => [p.id, p])), memo = new Map();
    const same = k => { const id = k.split("|").slice(0, 3).join("|");
      if (!memo.has(id)) { const p = now.get(id); memo.set(id, !!p && was.get(id) === sigOf(p)); } return memo.get(id); };
    ROWS = new Map([...ROWS].filter(([k]) => same(k))); RATES = new Map([...RATES].filter(([k]) => same(k)));
  } else { RATES = new Map(); ROWS = new Map(); }
  const y = window.scrollY;
  render(); if (!first) window.scrollTo(0, y);
  warmRates();
  if (CUR && pageSig(CUR) !== pg0) redrawPage();
  $("#live").textContent = "Props updated";
  if (first && HASH_P && !HASH_USED) { HASH_USED = true; history.replaceState(null, "", hashState()); openProp(HASH_P); }
}
// a thin bar across the top while something a tap asked for is loading
let BUSY = 0, OPEN_N = 0;
function busy(on) {
  let el = $("#bsy");
  if (!el) { el = document.createElement("div"); el.id = "bsy"; el.className = "bsy"; el.setAttribute("aria-hidden", "true"); document.body.appendChild(el); }
  BUSY = Math.max(0, BUSY + (on ? 1 : -1)); el.classList.toggle("on", BUSY > 0);
}
// a small note at the bottom for what a tap did (screen readers hear it too)
let TOAST_T = null;
function toast(t) {
  let el = $("#tst");
  if (!el) { el = document.createElement("div"); el.id = "tst"; el.className = "tst"; el.setAttribute("aria-hidden", "true"); document.body.appendChild(el); }
  el.textContent = t; el.classList.add("on"); $("#live").textContent = t;
  clearTimeout(TOAST_T); TOAST_T = setTimeout(() => el.classList.remove("on"), 1700);
}
const HASH_P = readHash();
history.scrollRestoration = "manual";     // Back must not make Safari re-scroll the list
{ const m = location.search.match(/[?&]st=(\d+)/); if (m) document.documentElement.style.setProperty("--st", m[1] + "px"); }
// Safari's edge swipe already animates the page away: after one, close without a second slide
document.addEventListener("touchstart", e => { if (e.touches[0].clientX < 24 || e.touches[0].clientX > innerWidth - 24) EDGE_T = e.timeStamp; }, {passive: true});
window.addEventListener("popstate", e => {
  const h = new URLSearchParams(location.hash.slice(1)), p = h.get("p"), swiped = e.timeStamp - EDGE_T < 1500;
  if (!$("#sheet").hidden) closeSheet();
  if (MUP && !h.get("mu")) closeMatchup(swiped);
  if (p && p !== CUR) openProp(p, false); else if (!p && CUR) closeProp(swiped);
  if (h.get("mu") && !MUP && CUR) openMatchup(propFor(CUR), false);
});
document.addEventListener("keydown", e => { if (e.key === "Escape") { if (!$("#sheet").hidden) closeSheet(); else if (MUP || CUR) history.back(); } });
document.addEventListener("DOMContentLoaded", () => {
  $("#scrim").onclick = closeSheet;
  sheetDrag();
  $("#app").addEventListener("click", e => {
    const t = e.target.closest(".ijt[data-ix]");
    if (t) { injToggle(t); return; }
    const b = e.target.closest(".pr[data-id],.ijb[data-id]");
    if (b) { openProp(b.dataset.id); return; }
    const v = e.target.closest("[data-vp]"); if (v) openPlayer(+v.dataset.vp);
  });
  $("#sheet").addEventListener("click", e => { const v = e.target.closest(".bx tr[data-vp]"); if (v && +v.dataset.vp !== (PX && PX.p.pid)) openPlayer(+v.dataset.vp); });
  // the big headshot starts loading and decoding the moment a finger lands on a row, so it is ready when the page slides in
  const warm = new Set();
  $("#app").addEventListener("pointerdown", e => {
    const w = e.target.closest("[data-wt]"); if (w) wowyLoad(w.dataset.wt);          // WOWY's team rail: its file too
    const b = e.target.closest(".pr[data-id],.ijb[data-id],[data-vp]"), pid = b && (b.dataset.vp || b.dataset.id.split("|")[1]);
    if (!pid || warm.has(pid)) return;
    warm.add(pid); const im = new Image(); im.src = heroSrc(pid); if (im.decode) im.decode().catch(() => {});
  }, {passive: true});
  load();
  document.addEventListener("click", freshen, true);
  setInterval(freshen, 30000);
  setInterval(() => { if (!D) return; const u = $("#upd"), l = $("#lupd"); if (u) u.textContent = ago(D.generated_at); if (l) l.textContent = ago(D.generated_at); }, 30000);
  // a turned phone (or a resized window) re-measures every sliding pill, which sit where the buttons were laid out
  let RZ = null;
  window.addEventListener("resize", () => { clearTimeout(RZ); RZ = setTimeout(() => $$(".pill2").forEach(x => slide(x.parentElement, true)), 120); });
  // the phone's copy of the page (pickz-sw.js): a launch opens at once, with no wait on the tunnel. A new version,
  // once its worker has taken over, loads the next time the page goes to the background (never under a finger)
  let SW_NEW = false;
  if ("serviceWorker" in navigator && window.isSecureContext) {
    const had = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.register("__SWFILE__", {scope: "./__PAGEFILE__"}).catch(() => {});
    navigator.serviceWorker.addEventListener("controllerchange", () => { if (had) SW_NEW = true; });
  }
  // back from another app: the 2-minute timer was asleep, so catch up at once
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && SW_NEW) { location.reload(); return; }
    if (document.hidden) { HIDDEN_AT = Date.now(); return; }
    if (navigator.serviceWorker) navigator.serviceWorker.getRegistration("./__PAGEFILE__").then(r => r && r.update()).catch(() => {});
    if (HIDDEN_AT && Date.now() - HIDDEN_AT > 1800000) AUTO_DAY = true;          // away a while: the slate may have moved on
    if (D) { CHECK_AT = 0; freshen(); }
  });
});
})();
"""

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="__APPNAME__">
<meta name="theme-color" content="#0f0f0f">
<title>__APPNAME__ · NBA Props</title>
<link rel="icon" href="icon-64.png?v=2">
<link rel="apple-touch-icon" href="icon-180.png?v=2">
<style>__CSS__</style>
</head>
<body>
<div id="app"></div>
<nav id="tb" class="tb" aria-label="Views"></nav>
<div class="shade" aria-hidden="true"></div>
<div id="pg" class="pg" role="dialog" aria-modal="true" aria-label="Prop details" hidden></div>
<div id="mp" class="pg" role="dialog" aria-modal="true" aria-label="Matchup" hidden></div>
<div id="scrim" class="scrim" hidden></div>
<div id="sheet" class="sheet" role="dialog" aria-modal="true" aria-labelledby="sht" tabindex="-1" hidden></div>
<div id="live" class="sr" role="status" aria-live="polite"></div>
__BADGE__<script>__CORE__</script>
<script>__APP__</script>
</body>
</html>
"""


# the page's service worker (docs/pickz-sw.js, written beside it by nba_research): the page opens from the phone's copy
SW = r"""// Pickz's service worker: the page opens from the phone's copy at once, with no wait on the tunnel. Each code version
// (BUILD) is its own worker: a new one caches its page as it installs, takes over, and the open page reloads to it the
// next time it goes to the background. Nothing else is touched: the data files, the pictures and the other pages go
// to the network as before (the page keeps its own copy of the data). To turn it off, delete pickz-sw.js: a 404 on
// the browser's update check unregisters it.
const BUILD = "__BUILD__", SHELL = "__SHELL__" + BUILD, PAGE = new URL("__PAGEFILE__", self.registration.scope).href;
self.addEventListener("install", e => e.waitUntil(
  fetch(PAGE, {cache: "no-store"}).then(r => {
    if (!r.ok) throw new Error("page " + r.status);
    return r.clone().text().then(t => {
      if (t.indexOf('BUILD = "' + BUILD + '"') < 0) throw new Error("the page isn't this version yet");   // retried later
      return caches.open(SHELL).then(c => c.put(PAGE, r));
    });
  }).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys()
  .then(ks => Promise.all(ks.filter(k => k.startsWith("__SHELL__") && k !== SHELL).map(k => caches.delete(k))))
  .then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.mode !== "navigate" || new URL(r.url).pathname !== new URL(PAGE).pathname) return;   // the network, untouched
  e.respondWith(caches.open(SHELL).then(c => c.match(PAGE)).then(hit => hit || fetch(r)).catch(() => fetch(r)));
});
"""


# Pickz Beta (pickz_beta.py): the same page under its own name, beside the live one in docs/, reading the same data
# files. Its own worker, scope and cache, so the phone keeps the two apart; a BETA tag so it's never mistaken for live.
LIVE = {"page": "nba_props.html", "sw": "pickz-sw.js", "shell": "pickz-shell-", "name": "Pickz", "badge": "", "phtag": ""}
BETA = {"page": "pickz-beta.html", "sw": "pickz-beta-sw.js", "shell": "pickz-beta-shell-", "name": "Pickz Beta",
        "badge": "", "phtag": ' <i class="betatag">BETA</i>'}
BETA_CSS = (".betatag{display:inline-block;margin-left:5px;padding:0 5px;border-radius:6px;background:#ff9f0a;color:#000;"
            "font-style:normal;font-weight:800;font-size:9px;line-height:14px;letter-spacing:.4px;vertical-align:1px}")


def _flavor(beta):
    return BETA if beta else LIVE


def build_id(beta=False):
    """The page's version: a hash of its code, shared by the page and its worker (a new one replaces the phone's copy)."""
    import hashlib
    parts = [PAGE, CSS, JS_CORE, JS_APP, SW, json.dumps(TEAM_ID)] + ([json.dumps(BETA), BETA_CSS] if beta else [])
    return hashlib.sha1("\0".join(parts).encode()).hexdigest()[:12]


def page(beta=False):
    f = _flavor(beta)
    app = (JS_APP.replace("__TEAM_ID__", json.dumps(TEAM_ID)).replace("__BUILD__", build_id(beta))
           .replace("__SWFILE__", f["sw"]).replace("__PAGEFILE__", f["page"])
           .replace("__PHTAG__", f["phtag"]).replace("__APPNAME__", f["name"]))
    return (PAGE.replace("__APPNAME__", f["name"]).replace("__BADGE__", f["badge"])
            .replace("__CSS__", CSS + (BETA_CSS if beta else "")).replace("__CORE__", JS_CORE).replace("__APP__", app))


def sw(beta=False):
    f = _flavor(beta)
    return SW.replace("__BUILD__", build_id(beta)).replace("__SHELL__", f["shell"]).replace("__PAGEFILE__", f["page"])
