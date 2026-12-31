// The whole web page: no internet needed, so everything is in here and in font.h.
#pragma once
const char PAGE[] PROGMEM = R"PAGE(<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EMC Scale Tape Calibrator</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23b4d3ea'/%3E%3Ccircle cx='16' cy='16' r='8' fill='%23ffa67e'/%3E%3C/svg%3E">
<link rel="preload" href="/font.woff2" as="font" type="font/woff2" crossorigin>
<style>
@font-face{font-family:Hanken;src:url(/font.woff2) format("woff2");font-weight:300 600;font-display:swap}
:root{
  --out:cubic-bezier(.22,1,.36,1);
  --peach:#ffb18c; --peach-hover:#ffc3a5; --on-peach:#43200f; --stop:#b93a2a; --stop-hover:#a22f21;
  color-scheme:light;
  --ink:#1b2a45; --soft:#43516d; --line:#1b2a4524; --edge:#5d7296a6;
  --glass:linear-gradient(150deg,#ffffffb8,#f4f1fc7a 55%,#ffffff94); --rim:#ffffffc7; --shine:#fff;
  --fill:#ffffff6b; --fill-hover:#ffffffb3; --shade:#3d5c8c4d; --mark:#cf4f25; --bad:#a3271a; --good:#1f7a55;
  --far:#c6d6ec; --mid:#a8c5e1; --near:#8bb0d2;
}
[data-theme=dark]{
  color-scheme:dark;
  --ink:#f3f0fb; --soft:#c0c8e0; --line:#e6e4ff26; --edge:#a5b1d699;
  --glass:linear-gradient(150deg,#3f507f8c,#242f5280 55%,#33416c8c); --rim:#dfe4ff38; --shine:#ffffff4d;
  --fill:#ffffff14; --fill-hover:#ffffff29; --shade:#060a1a80; --mark:#ffb18c; --bad:#ffb0a3; --good:#8fdcb6;
  --far:#46557f; --mid:#303d64; --near:#1f294a;
}
*{box-sizing:border-box;margin:0}
[hidden]{display:none!important}
body{color:var(--ink);background:#bcd6ea;font:400 15px/1.45 Hanken,system-ui,sans-serif;min-height:100vh;overflow-x:hidden}
[data-theme=dark] body{background:#1f294a}
h1,h2{font-weight:500;font-size:18px;line-height:24px}
button,input{font:inherit;color:inherit}
button{cursor:pointer;border:0;background:none;touch-action:manipulation}
:focus-visible{outline:2px solid var(--ink);outline-offset:3px}
.num{font-feature-settings:"tnum"}
.soft{color:var(--soft)}

/* the sky: switching to dark makes the sun set */
.sky,.sky *{position:fixed;inset:0;pointer-events:none}
.sky{z-index:-1;overflow:hidden}
.day{background:linear-gradient(180deg,#a9cde8 0,#c5dbef 26%,#ebe7f8 52%,#ffe3d6 70%,#ffc9ab 86%)}
.night{background:linear-gradient(180deg,#16203f 0,#27325c 34%,#55517f 60%,#a4708a 78%,#f0a184 92%);opacity:0;transition:opacity .9s var(--out)}
[data-theme=dark] .night{opacity:1}
.sky .sun{inset:auto;left:67%;top:31vh;width:min(38vh,340px);aspect-ratio:1;border-radius:50%;
  background:linear-gradient(180deg,#fff0e4 0,#ffc6a3 45%,#ff9c74 100%);transition:transform 1.1s var(--out)}
[data-theme=dark] .sky .sun{transform:translateY(43vh)}
.sky svg{inset:auto 0 0;width:100%;height:34vh}
.sky path{transition:fill .9s var(--out)}
@keyframes rise{from{transform:translateY(12vh)}}
[data-theme=light] .sun{animation:rise 1.1s var(--out)}

.glass{background:var(--glass);border:1px solid var(--rim);
  -webkit-backdrop-filter:blur(20px) saturate(1.5);backdrop-filter:blur(20px) saturate(1.5);
  box-shadow:inset 0 1px 0 var(--shine),0 24px 48px -24px var(--shade)}

/* top */
.brand{display:flex;align-items:center;gap:12px}
header{max-width:1200px;margin:auto;padding:24px 32px 0;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:16px}
.end{display:flex;justify-content:flex-end;align-items:center;gap:20px}
.link.on::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px;background:var(--good)}
.link.off{color:var(--bad);font-weight:500}
.tabs{position:relative;display:grid;grid-template-columns:112px 112px}
.tabs button{height:40px;color:var(--soft);font-size:16px;transition:color .16s}
.tabs .chosen{color:var(--ink);font-weight:500}
.tabs::after{content:"";position:absolute;left:44px;bottom:0;width:24px;height:3px;border-radius:2px;background:var(--mark);
  transition:transform .28s var(--out)}
.tabs.second::after{transform:translateX(112px)}

.theme{width:64px;height:36px;border-radius:18px;padding:4px;overflow:hidden;transition:background-color .16s}
.theme svg{display:block;width:54px;height:26px;overflow:visible}
.theme .knob{transition:transform .5s var(--out)}
.theme .orb{fill:var(--peach)} .theme .bite{transition:transform .5s var(--out)}
[data-theme=dark] .theme .knob{transform:translateX(28px)}
[data-theme=light] .theme .bite{transform:translate(12px,-12px)}

/* the scale */
main{padding-bottom:64px}
@keyframes enter{from{opacity:0;transform:translateY(12px)}}
.page>*{animation:enter .5s var(--out) backwards}
.page>:nth-child(2){animation-delay:.05s} .page>:nth-child(3){animation-delay:.1s}
.readout{text-align:center;padding:24px 16px 20px}
.big{font-weight:300;font-size:clamp(56px,10.5vw,128px);line-height:1;letter-spacing:-.035em;white-space:nowrap}
.big small{position:absolute;font-size:.22em;line-height:1;font-weight:400;letter-spacing:0;margin:2.95em 0 0 .5em}
.state{display:flex;justify-content:center;flex-wrap:wrap;gap:0 20px;margin-top:12px;font-size:17px;line-height:24px}
.state b{font-weight:500}
.swap{animation:swap .22s var(--out)}
@keyframes swap{from{opacity:0;transform:translateY(4px)}}
.readout>.btn{margin-top:16px}
.hint{width:min(520px,100%);margin:16px auto 0;padding:12px 20px;border-radius:14px;text-align:left}
.hint code{font:inherit;font-weight:500}
.seeing{width:min(1136px,100% - 32px);margin:24px auto 16px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:center}
.seeing .big{font-size:clamp(56px,7.4vw,96px)}
.cam{padding:8px;border-radius:20px;animation:enter .4s var(--out)}
.view{position:relative;border-radius:12px;overflow:hidden;background:#16203f}
.view video{display:block;width:100%;aspect-ratio:4/3;max-height:52vh;object-fit:contain}
.view::before,.view::after{content:"";position:absolute;z-index:1;background:#ff7a45;box-shadow:0 0 0 1px #fff9}
.view::before{left:50%;top:0;bottom:0;width:2px;margin-left:-1px} .view::after{top:50%;left:0;right:0;height:2px;margin-top:-1px}
figcaption{display:flex;gap:8px;margin-top:8px}
select{flex:1;min-width:0;height:40px;padding:0 12px;border:0;border-radius:12px;font:inherit;color:var(--ink);background:var(--fill);box-shadow:inset 0 0 0 1px var(--line)}
option{color:#1b2a45;background:#fff}
.rule{position:relative;height:192px;display:grid;place-items:center}
.band{position:absolute;left:0;right:0;border-width:1px 0;top:48px;height:96px}
.band canvas{display:block;width:100%;height:100%;
  -webkit-mask:linear-gradient(90deg,#0000,#000 14%,#000 86%,#0000);mask:linear-gradient(90deg,#0000,#000 14%,#000 86%,#0000)}
.lens{position:relative;width:192px;height:192px;border-radius:50%;
  box-shadow:inset 0 2px 1px var(--shine),inset 0 -16px 32px -16px var(--shade),0 24px 40px -16px var(--shade)}
.lens canvas{position:absolute;inset:0;width:100%;height:100%;
  -webkit-mask:linear-gradient(90deg,#0000 4%,#000 26%,#000 74%,#0000 96%);mask:linear-gradient(90deg,#0000 4%,#000 26%,#000 74%,#0000 96%)}
.lens svg{position:absolute;inset:-1px;width:192px;height:192px;transform:rotate(-90deg);fill:none;stroke-width:4;stroke-linecap:round}
.lens circle{stroke:var(--mark);stroke-dasharray:1;stroke-dashoffset:1;transition:stroke-dashoffset .25s linear,opacity .2s}

/* controls */
.drive{width:min(640px,100% - 32px);margin:24px auto 0;padding:8px;border-radius:20px;display:grid;grid-template-columns:48px 1fr auto auto;gap:8px}
.drive input{height:48px;min-width:0;padding:0 12px;background:none;border:0;outline-offset:-2px;border-radius:12px;font-size:22px}
.drive input::placeholder{font-size:16px;color:var(--soft);opacity:1}
.btn{height:40px;padding:0 16px;border-radius:12px;font-weight:500;background:var(--fill);box-shadow:inset 0 0 0 1px var(--line);
  transition:background-color .16s,transform .16s var(--out),opacity .16s}
.drive .btn{height:48px;font-size:17px;padding:0 24px}
.drive #sign{padding:0;font-size:24px}
.btn.main{background:var(--peach);color:var(--on-peach);box-shadow:inset 0 1px 0 #ffffff80}
.btn.stop{background:var(--stop);color:#fff;box-shadow:inset 0 1px 0 #ffffff40}
.btn:active{transform:scale(.97);transition-duration:.06s}
.btn:disabled{opacity:.5;cursor:default;transform:none}
.after{display:grid;place-items:center;min-height:72px;padding:0 16px;text-align:center}
.after>*{grid-area:1/1;transition:opacity .2s var(--out),transform .2s var(--out),visibility .2s}
.choices{display:flex;gap:8px}
.after .gone{opacity:0;visibility:hidden;transform:translateY(-6px);transition-duration:.1s}

/* the record sheet */
.sheet{width:min(1136px,100% - 32px);margin:0 auto;border-radius:24px;display:grid;grid-template-columns:5fr 6fr}
.sheet>*{padding:28px 32px 32px;min-width:0}
.sheet>*+*{border-left:1px solid var(--line)}
.head{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:16px}
.entry{display:grid;grid-template-columns:40px 1fr 1fr 64px;gap:4px 12px;align-items:center}
.entry label,.entry>span{font-size:14px;color:var(--soft)}
.slot{display:flex;border-radius:10px;background:var(--fill);box-shadow:inset 0 0 0 1px var(--edge);transition:background-color .16s}
.slot:focus-within{box-shadow:inset 0 0 0 2px var(--ink)}
.slot input{width:100%;min-width:0;height:40px;padding:0 12px;border:0;background:none;outline:0}
.slot button{padding:0 12px;font-weight:500;border-radius:10px;outline-offset:-3px;color:var(--soft);transition:color .16s}
.entry .btn{padding:0}
table,tbody{display:block}
table{margin-top:12px}
tr{display:grid;grid-template-columns:40px 1fr 1fr 64px;gap:12px;border-top:1px solid var(--line)}
td{padding:0 0 0 12px;line-height:40px;overflow:hidden;text-overflow:ellipsis}
td:first-child{padding:0;color:var(--soft)}
.new td{animation:swap .28s var(--out)}
.empty{margin-top:20px;max-width:40ch;color:var(--soft)}
.lines{display:grid;grid-template-columns:1fr 1fr;gap:0 32px}
.field{display:grid;grid-template-columns:auto 1fr;align-items:center;column-gap:16px;border-bottom:1px solid var(--edge);transition:border-color .16s}
.field label{color:var(--soft);white-space:nowrap}
.box{display:flex;min-width:0}
.box input{width:100%;min-width:0;height:44px;border:0;background:none;outline:0;text-align:right}
.box button{padding-left:12px;font-weight:500;color:var(--soft);transition:color .16s}
.field:focus-within{border-color:var(--ink);box-shadow:0 1px 0 var(--ink)}
.field em{grid-column:1/-1;font-style:normal;color:var(--bad)}
.field.wrong{border-color:var(--bad);box-shadow:0 1px 0 var(--bad)}
.field.wrong em{padding-bottom:8px;animation:swap .2s var(--out)}
.auto input{color:var(--soft)}
.row{display:flex;flex-wrap:wrap;gap:8px;margin-top:24px}

/* network */
#network{padding-top:64px}
.way+.way{margin-top:32px}
.way strong{display:block;font-weight:300;font-size:32px;line-height:40px;letter-spacing:-.01em;overflow-wrap:anywhere}
.seg{position:relative;display:grid;grid-template-columns:1fr 1fr;margin:24px 0 8px;padding:4px;border-radius:14px;background:var(--line)}
.seg::before{content:"";position:absolute;inset:4px 50% 4px 4px;border-radius:10px;background:var(--fill-hover);
  box-shadow:0 1px 3px var(--shade);transition:transform .28s var(--out)}
.seg.second::before{transform:translateX(100%)}
.seg label{position:relative;padding:8px;text-align:center;color:var(--soft);cursor:pointer;border-radius:10px;transition:color .16s}
.seg .chosen{color:var(--ink);font-weight:500}
.seg input{position:absolute;opacity:0;inset:0}
.seg label:has(:focus-visible){outline:2px solid var(--ink)}

.toast{position:fixed;left:50%;bottom:32px;z-index:9;width:max-content;max-width:min(92vw,520px);padding:12px 20px;border-radius:14px;
  background:#1b2a45;color:#f7f5fd;box-shadow:0 16px 40px -8px #0b142b80;
  opacity:0;visibility:hidden;transform:translate(-50%,8px);transition:opacity .16s,transform .16s var(--out),visibility .16s}
.toast.show{opacity:1;visibility:visible;transform:translate(-50%,0);transition-duration:.28s}

@media(hover:hover){
  .btn:not(:disabled):hover,.theme:hover{background:var(--fill-hover)}
  .btn.main:not(:disabled):hover{background:var(--peach-hover)}
  .btn.stop:not(:disabled):hover{background:var(--stop-hover)}
  .tabs button:hover,.slot button:hover,.box button:hover,.seg label:hover{color:var(--ink)}
  .slot:hover{background:var(--fill-hover)} .field:hover{border-color:var(--ink)}
}
@media(max-width:900px){
  .seeing{grid-template-columns:1fr;gap:0} .sheet{grid-template-columns:1fr} .sheet>*+*{border-left:0;border-top:1px solid var(--line)}
}
@media(max-width:640px){
  header{grid-template-columns:1fr auto;padding:16px 20px 0}
  .brand{font-size:15px;line-height:19px;gap:8px} .brand img{width:auto;height:32px} .link{white-space:nowrap} .tabs{grid-row:2;grid-column:1/-1;justify-self:center}
  .end{gap:12px} main{padding-bottom:120px}
  .readout{padding-top:16px} .state{flex-direction:column;align-items:center}
  .sky .sun{left:56%;top:22vh;width:52vw}
  .drive{grid-template-columns:48px 1fr auto;margin-top:16px}
  .drive .stop{position:fixed;left:16px;right:16px;bottom:16px;z-index:5;height:60px;font-size:19px;box-shadow:inset 0 1px 0 #ffffff40,0 12px 32px -4px #0b142b80}
  .sheet>*{padding:24px 20px} .lines{grid-template-columns:1fr}
  #network{padding-top:32px} .toast{bottom:92px}
}
/* a parent with its own glass keeps a fixed button inside it, so none on phones */
@media(max-width:640px){.drive.glass{-webkit-backdrop-filter:none;backdrop-filter:none} .page>.drive{animation:none}}
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){.glass{background:#eef0fa} [data-theme=dark] .glass{background:#303c63}}
@media(prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.01ms!important;animation-delay:0s!important;transition-duration:.01ms!important}
}
</style>
</head>
<body>
<div class="sky" aria-hidden="true">
  <div class="day"></div><div class="night"></div><div class="sun"></div>
  <svg viewBox="0 0 1440 300" preserveAspectRatio="none">
    <path fill="var(--far)" d="M0 120C140 70 250 60 380 96S620 170 780 120 1040 40 1200 78s180 60 240 44V300H0Z"/>
    <path fill="var(--mid)" d="M0 190C160 210 260 130 430 142s250 86 420 70 260-92 390-76 160 40 200 34V300H0Z"/>
    <path fill="var(--near)" d="M0 236C200 200 330 262 540 246s330-60 520-34 280 44 380 18V300H0Z"/>
  </svg>
</div>
<header>
  <h1 class="brand"><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAOYAAACJCAMAAAAPFrQGAAAAwFBMVEX9/v5mmMpcmdJslrn////R5/aVttKHqcfa8/6sxda31urF2+x2o8etyuOmvM/O1diQprWttrhpjbLj6u2cwdZ6obvFy8yFm63///////////+kra9dkrtljsOHlZ2YuuH///////////+XwuhboNZejcO94PNcjbpdm+Fxip2YsLthneN6q+O5wL+/0tmBncTb4d8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAa3aoYAAAAQHRSTlP+////Av////////////////////////9myof//////zpXuf//////////////////AAAAAAAAAAAAAAAAAAAAaNwLGgAADChJREFUeNrlXeli2zYSJoUAIACSoijJ8iHHTXO12ba77/90OwOAJHiKt1h7fuSwY4Uf5z4w8D7V6Mvz05P3r6Wnp+cvdUxe5e+P/2KEDtbHTpjP3ruh51aYj967osdmmL9774x+b4D5m/cO6bcqzEfvXdJjGeY7RZnj9N6vxLpya2B675gKmKNsbEDpDxlFJ8ZYiOQbCsk55By+yISQktJgE/bWG6WYAY0YD0Oi6Xq97gxE4pMqnZNfv+J/6L3V0xsqslQJRlLi14gQX3NRREBSykggMZYkyeXz5ySJxf54N7H1hkR4gQIm+qnFhSzc7RByyFmkBTRoENEApJvuhYgPSGJP7xH3ef2ZCRhDBFbi4JkzoWi/Rz+q/YM4vBwO++NxZXZ6/TQzUOJMEGNG2towIYfz5kgfDi8vwNXjitrpfeqReYHByfiXgwxZNEH8jvs9CPHDSgL8BDBvgzSMtCi/AcifhMkZnhDZ+vcqdumT9+XWszBOSM5D+JXMgzH7+D2YpcWZ+sV7vsFJThxJRWHlcz8VFYvb32evUzUVI5lCWtMayiUeaC+WVdSnLpiUkQylNUA8Wix2A+E9PBwXg9lOkpNCYDXQhZVof3iJ1cqhQyDD1IJEM7vzCZeLh+GgpolYM0yiWis1yv8gUHJm6+QadEnh7USJpofL9d4wsvS4FsrQiesIWzXgpiL5HC//PwaMmBg9R7l6crxPPh/2C/8fMQkzA6stLLtDWnzcHy4vi0YNChxJjhJw8vsk/8eH5JKoxeSIcgPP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" width="67" height="40" alt="">EMC Scale Tape Calibrator</h1>
  <nav class="tabs" id="tabs"><button class="chosen" data-page="calibrate" aria-current="page">Calibrate</button><button data-page="network">Network</button></nav>
  <div class="end"><span class="link" id="link" role="status">Connecting</span>
  <button class="theme glass" id="theme" role="switch" aria-label="Dark mode">
    <svg viewBox="0 0 54 26" aria-hidden="true"><mask id="moon" maskUnits="userSpaceOnUse" x="0" y="0" width="26" height="26"><circle cx="13" cy="13" r="10" fill="#fff"/><circle class="bite" cx="18" cy="9" r="8" fill="#000"/></mask>
    <g class="knob"><circle class="orb" cx="13" cy="13" r="10" mask="url(#moon)"/></g></svg>
  </button></div>
</header>

<main>
<div class="page" id="calibrate">
  <div class="top" id="top">
    <figure class="cam glass" id="cam" hidden>
      <div class="view"><video id="video" autoplay playsinline muted></video></div>
      <figcaption><select id="cameras" aria-label="Camera"></select><button class="btn" id="hide">Hide</button></figcaption>
    </figure>
    <section class="readout" aria-label="Position">
      <div class="big num"><span id="position">0.0000</span><small>mm</small></div>
      <div class="state num" role="status"><b id="state">Ready</b><span class="soft" id="target">No target yet</span></div>
      <button class="btn" id="see">Show camera</button>
      <p class="hint glass" id="hint" role="status" hidden></p>
    </section>
  </div>
  <div class="rule">
    <div class="band glass"><canvas id="band" aria-hidden="true"></canvas></div>
    <div class="lens glass" id="bar" role="progressbar" aria-label="Move" aria-valuemin="0" aria-valuemax="100"><canvas id="lens" aria-hidden="true"></canvas>
      <svg viewBox="0 0 192 192" aria-hidden="true"><circle cx="96" cy="96" r="93" pathLength="1"/></svg></div>
  </div>
  <div>
    <form class="drive glass" id="drive">
      <button class="btn" type="button" id="sign" aria-label="Direction: forward">+</button>
      <input id="mm" class="num" inputmode="decimal" autocomplete="off" aria-label="Distance to move, in mm" placeholder="Distance in mm">
      <button class="btn main" id="move">Move</button>
      <button class="btn stop" type="button" id="stop">Stop</button>
    </form>
    <div class="after">
      <span class="num" id="note">Each move starts from where the scale is now</span>
      <div class="choices gone" id="choices"><button class="btn main" id="resume">Resume</button><button class="btn" id="again">Start again</button></div>
    </div>
    <div class="sheet glass">
      <section>
        <div class="head"><h2>Readings</h2><span class="soft num" id="count"></span></div>
        <form class="entry" id="add">
          <span></span><label for="std">Std, mm</label><label for="duc">DUC, mm</label><span></span>
          <span class="num" id="number">1</span>
          <div class="slot"><input id="std" class="num" inputmode="decimal" autocomplete="off"><button type="button" id="use" aria-label="Use the position as Std">Use</button></div>
          <div class="slot"><input id="duc" class="num" inputmode="decimal" autocomplete="off"></div>
          <button class="btn">Add</button>
        </form>
        <table class="num" id="table" aria-label="Readings, newest first" hidden><tbody id="rows"></tbody></table>
        <p class="empty" id="empty">Move the scale and press Use to take its position as Std. Then type what the tape under test shows as DUC.</p>
      </section>
      <section>
        <div class="head"><h2>Instrument</h2></div>
        <div class="lines" id="details"></div>
        <div class="row"><button class="btn" id="save">Save as CSV</button><button class="btn" id="next">New instrument</button></div>
      </section>
    </div>
  </div>
</div>

<div class="page" id="network" hidden>
  <div class="sheet glass">
    <section>
      <div class="head"><h2>Where to find the scale</h2></div>
      <div class="way"><span class="soft">Its own hotspot, always on</span><strong>ScaleCalibrate</strong><span class="num">http://192.168.4.1</span></div>
      <div class="way"><span class="soft" id="wifi-state">Your Wi-Fi</span><strong id="wifi-name"></strong><span class="num" id="wifi-address"></span></div>
    </section>
    <form id="net" novalidate>
      <div class="head"><h2>Wi-Fi settings</h2></div>
      <div class="field"><label for="ssid">Wi-Fi name</label><div class="box"><input id="ssid" name="ssid" maxlength="32" autocomplete="off" autocapitalize="none" spellcheck="false"></div><em></em></div>
      <div class="field"><label for="password">Password</label><div class="box"><input id="password" name="password" type="password" maxlength="63" autocomplete="new-password" placeholder="Unchanged if empty"><button type="button" id="reveal" aria-pressed="false">Show</button></div><em></em></div>
      <div class="seg" id="mode" role="radiogroup" aria-label="IP address"><label class="chosen"><input type="radio" name="dhcp" value="1" checked>Automatic, DHCP</label><label><input type="radio" name="dhcp" value="0">Static IP</label></div>
      <div class="field manual"><label for="ip">IP address</label><div class="box"><input id="ip" name="ip" class="num" inputmode="decimal" autocomplete="off"></div><em></em></div>
      <div class="field manual"><label for="mask">Subnet mask</label><div class="box"><input id="mask" name="mask" class="num" inputmode="decimal" autocomplete="off"></div><em></em></div>
      <div class="field manual"><label for="gateway">Gateway, your router</label><div class="box"><input id="gateway" name="gateway" class="num" inputmode="decimal" autocomplete="off"></div><em></em></div>
      <div class="field"><label for="dns">Domain server, DNS</label><div class="box"><input id="dns" name="dns" class="num" inputmode="decimal" autocomplete="off" placeholder="Optional, for later"></div><em></em></div>
      <div class="row"><button class="btn main" id="join">Save and connect</button></div>
      <p class="soft" style="margin-top:12px">The hotspot may drop for a moment while the scale connects.</p>
    </form>
  </div>
</div>
</main>
<div class="toast" id="toast" role="alert"></div>

<script>
const $ = id => document.getElementById(id), root = document.documentElement;
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const store = { get(k) { try { return JSON.parse(localStorage[k]) } catch { return null } },
                set(k, v) { try { localStorage[k] = JSON.stringify(v) } catch {} } };
const format = (n, d = 4) => (n < 0 ? '\u2212' : '') + Math.abs(n).toFixed(d);

async function api(path, body, wait = 4000) {
  const r = await fetch('/api/' + path, { signal: AbortSignal.timeout(wait),
    ...body && { method: 'POST', headers: { 'X-Scale': '1' }, body: new URLSearchParams(body) } });
  const answer = await r.json();
  if (!r.ok) throw Object.assign(new Error(answer.error), { refused: true, field: answer.field });
  return answer;
}

let toastTimer;
function toast(text) {
  $('toast').textContent = text;
  $('toast').classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').classList.remove('show'), 5000);
}
const failed = e => toast(e.refused ? e.message : 'The scale did not answer. Check your Wi-Fi and try again.');

// Set a text; fade it in if `key` is new
function say(el, text, key = text) {
  el.textContent = text;
  if (el.dataset.key === String(key)) return;
  el.dataset.key = key;
  el.classList.remove('swap');
  void el.offsetWidth;
  el.classList.add('swap');
}

// ---------------------------------------------------------------- position
let now = { state: 'idle', move: 0, position: 0, desired: 0, progress: 0 };
let pollTimer, misses = 0, stopping = false;

function show(s) {
  misses = 0;
  $('link').className = 'link on';
  $('link').textContent = 'Connected';
  if (s.move !== now.move) scale.restart(s.position);
  now = s;
  const moving = s.state === 'moving', stopped = s.state === 'stopped';
  $('position').textContent = format(s.position);
  say($('state'), {
    idle: 'Ready', moving: s.returning ? 'Going back to the start' : 'Moving',
    stopped: (s.lostContact ? 'Stopped, this page lost contact: ' : 'Stopped with ')
             + format(Math.abs(s.desired - s.position), 3) + ' mm left',
    done: 'Move finished', end: 'Stopped at the end of the rail' }[s.state], s.state + s.returning + s.move);
  say($('target'), s.move ? `Target ${format(s.desired, 3)} mm` : 'No target yet');
  $('bar').querySelector('circle').style.cssText = `stroke-dashoffset:${1 - Math.max(0, Math.min(1, s.progress))};opacity:${s.progress > 0 ? 1 : 0}`;
  $('bar').setAttribute('aria-valuenow', Math.round(s.progress * 100));
  $('move').disabled = moving;
  $('choices').classList.toggle('gone', !stopped);
  $('note').classList.toggle('gone', stopped);
  if (s.move) $('note').textContent = `The motor travels ${format(s.commanded)} mm to correct the known error`;
  scale.wake();
}

function poll(delay = 0) {    // the scale stops by itself if this stays away for 3 s
  clearTimeout(pollTimer);
  pollTimer = setTimeout(async () => {
    if (!stopping) try {
      const s = await api('status', null, 1500);
      if (!stopping) show(s);
    } catch {
      if (++misses > 1) {
        $('link').className = 'link off';
        $('link').textContent = 'No contact';
      }
    }
    poll(now.state === 'moving' || misses ? 200 : 1000);
  }, delay);
}

async function act(path, body) {
  try { show(await api(path, body)); poll(200); } catch (e) { failed(e); }
}

async function stop() {
  if (stopping) return;
  stopping = true;    // no polling: if STOP gets lost, the silence stops the motor
  for (let i = 0; i < 4 && stopping; i++)
    try { show(await api('stop', { go: 1 }, 1200)); stopping = false; } catch {}
  if (stopping) toast('Stop got no answer. The scale stops by itself 3 seconds after losing contact.');
  stopping = false;
  poll();
}
$('stop').onclick = stop;
addEventListener('keydown', e => { if (e.key === 'Escape' && now.state === 'moving') stop(); });
document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
$('resume').onclick = () => act('resume', { value: now.move });
$('again').onclick = () => act('again', { value: now.move });

let back = false;    // phones have no minus key on the number keyboard
function direction(b) {
  back = b;
  $('sign').textContent = b ? '\u2212' : '+';
  $('sign').setAttribute('aria-label', 'Direction: ' + (b ? 'back' : 'forward'));
}
$('sign').onclick = () => direction(!back);
$('mm').oninput = () => {
  const sign = $('mm').value.trim()[0];
  if (sign === '-' || sign === '\u2212' || sign === '+') {
    direction(sign !== '+');
    $('mm').value = $('mm').value.trim().slice(1);
  }
};
const number = text => /^[+-]?(\d+\.?\d*|\.\d+)$/.test(text.trim());
$('drive').onsubmit = e => {
  e.preventDefault();
  if (now.state === 'moving') return;
  const mm = $('mm').value.trim();
  if (!number(mm)) return toast(mm ? `"${mm}" is not a number. Write it like 12.5` : 'Enter a distance first.');
  act('move', { value: (back ? '-' : '') + mm });
};

// A glass scale slides under a lens that shows tenths of a millimetre. It follows
// the reported position; the number above is always the last value the scale sent.
const scale = (() => {
  let at = 0, seen = 1, last = 0, frame = 0, ink, mark;
  function surface(id) {
    const canvas = $(id), c = canvas.getContext('2d'), ratio = devicePixelRatio || 1;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
      canvas.width = Math.round(w * ratio);
      canvas.height = Math.round(h * ratio);
    }
    c.setTransform(ratio, 0, 0, ratio, 0, 0);
    c.clearRect(0, 0, w, h);
    c.globalAlpha = seen;
    c.fillStyle = ink;
    c.textAlign = 'center';
    return [c, w, h];
  }
  // `part` marks per mm, each `gap` pixels from the next
  function marks(c, w, part, gap, top, heights, label, y) {
    const middle = at * part, reach = w / 2 / gap + 3;
    for (let i = Math.floor(middle - reach); i <= middle + reach; i++) {
      const x = w / 2 + (i - middle) * gap, ten = i % 10 === 0;
      const wide = ten ? 1.6 : 1;
      c.globalAlpha = seen * (ten ? 1 : .6);
      c.fillRect(x - wide / 2, top, wide, ten ? heights[0] : i % 5 === 0 ? heights[1] : heights[2]);
      if (ten) c.fillText(format(label(i), 0), x, y);
    }
    c.globalAlpha = seen;
  }
  function draw() {
    let [c, w, h] = surface('band');
    if (!w) return;
    const gap = w < 640 ? 8 : 11;
    c.font = '400 16px Hanken,system-ui,sans-serif';
    marks(c, w, 1, gap, 0, [40, 28, 18], i => i, 64);
    if (now.state === 'moving' || now.state === 'stopped') {    // where it is going
      const x = w / 2 + (now.desired - at) * gap;
      c.fillStyle = mark;
      c.beginPath(); c.moveTo(x - 9, h); c.lineTo(x, h - 14); c.lineTo(x + 9, h); c.fill();
    }
    [c, w, h] = surface('lens');
    c.font = '500 26px Hanken,system-ui,sans-serif';
    marks(c, w, 10, 7, 44, [56, 40, 26], i => i / 10, 140);
    c.fillStyle = mark;
    c.fillRect(w / 2 - 1, 20, 2, 88);
  }
  function step(t) {
    const dt = Math.min(64, t - last);
    last = t;
    at += (now.position - at) * (calm.matches ? 1 : 1 - Math.exp(-dt / 110));
    seen = calm.matches ? 1 : Math.min(1, seen + dt / 240);
    if (Math.abs(now.position - at) < .0005) at = now.position;
    draw();
    frame = at !== now.position || seen < 1 ? requestAnimationFrame(step) : 0;
  }
  function colors() {
    const css = getComputedStyle(root);
    ink = css.getPropertyValue('--ink');
    mark = css.getPropertyValue('--mark');
    draw();
  }
  colors();
  new ResizeObserver(draw).observe($('band'));
  document.fonts.ready.then(draw);
  return {
    colors,
    wake() { if (!frame) { last = performance.now(); frame = requestAnimationFrame(step); } },
    // A new move counts from 0: fade over, a slide would look like real movement
    restart(position) { at = position; seen = 0; }
  };
})();

// ---------------------------------------------------------------- camera
// The picture goes from the USB camera to this browser only, never to the scale.
const video = $('video');
let turn = 0;    // only the latest request may show its picture
function cameraOn(on) {
  $('cam').hidden = !on;
  $('see').hidden = on;
  $('top').classList.toggle('seeing', on);
}
function hideCamera(why = '') {
  turn++;
  video.srcObject?.getTracks().forEach(t => { t.onended = null; t.stop(); });
  video.srcObject = null;
  cameraOn(false);
  $('hint').textContent = why;
  $('hint').hidden = !why;
}
const camera = id => navigator.mediaDevices.getUserMedia(
  { video: { width: { ideal: 1280 }, height: { ideal: 960 }, ...id && { deviceId: { exact: id } } } });
const cameraList = async () => (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');

async function showCamera(id) {
  hideCamera();
  if (!navigator.mediaDevices) {
    $('hint').innerHTML = 'Browsers only allow a camera on <code>http://localhost</code>. On the computer with the camera, run <code>python3 open_website.py</code> and use the page it opens.';
    $('hint').hidden = false;
    return;
  }
  const mine = turn;
  let stream;
  try {
    stream = await camera(id);    // the browser asks here
    const all = await cameraList();    // names and ids are only known from here on
    let used = stream.getVideoTracks()[0].getSettings().deviceId;
    // First time: take the rig's USB camera, not the one in the laptop's lid
    const rig = all.find(d => /05e3:0510|UVC PC Camera/i.test(d.label));
    // By name: browsers may change the id
    const wanted = all.find(d => d.deviceId === id) || all.find(d => d.label && d.label === store.get('camera')) || rig;
    if (wanted && wanted.deviceId !== used) {
      stream.getTracks().forEach(t => t.stop());
      stream = null;
      stream = await camera(used = wanted.deviceId);
    }
    if (mine !== turn) return stream.getTracks().forEach(t => t.stop());
    $('cameras').replaceChildren(...all.map((d, i) => new Option(d.label || `Camera ${i + 1}`, d.deviceId, false, d.deviceId === used)));
    if (id) store.set('camera', all.find(d => d.deviceId === used)?.label);
    stream.getVideoTracks()[0].onended = () => hideCamera('The camera was unplugged. Plug it in and press Show camera.');
    video.srcObject = stream;
    cameraOn(true);
  } catch (e) {
    stream?.getTracks().forEach(t => t.stop());
    if (mine === turn) hideCamera({
      NotAllowedError: 'The camera is blocked. Allow it with the camera icon next to the address, then press Show camera.',
      NotFoundError: 'No camera found. Plug it in and press Show camera.',
      NotReadableError: 'Another program is using the camera. Close it, for example the Python app, and press Show camera.' }[e.name]
      || 'The camera did not start: ' + e.message);
  }
}
$('see').onclick = () => showCamera();
$('hide').onclick = () => hideCamera();
$('cameras').onchange = e => showCamera(e.target.value);

// ---------------------------------------------------------------- readings
const NAMES = ['Name', 'Sl. No.', 'Model / Type No.', 'Sensor', 'Location', 'Code No.', 'Make', 'Range', 'Resolution', 'Cal by'];
let record = store.get('record') || { details: {}, readings: [], savedFor: null, saved: 0 };
const keep = () => store.set('record', record);

NAMES.forEach((name, i) => {
  $('details').insertAdjacentHTML('beforeend',
    `<div class="field"><label for="d${i}">${name}</label><div class="box"><input id="d${i}" autocomplete="off"></div></div>`);
  $('d' + i).oninput = e => { record.details[name] = e.target.value; keep(); };
});

function list(added) {
  const n = record.readings.length;
  $('number').textContent = n + 1;
  $('rows').replaceChildren(...record.readings.map((r, i) => {
    const row = document.createElement('tr');
    [i + 1, ...r].forEach(v => row.insertCell().textContent = v);
    if (added && i === n - 1) row.className = 'new';
    return row;
  }).reverse());
  $('table').hidden = !n;
  $('empty').hidden = !!n;
  $('count').textContent = n ? `${n} ${n === 1 ? 'reading' : 'readings'}` : '';
}
function fill() {
  NAMES.forEach((name, i) => $('d' + i).value = record.details[name] || '');
  list();
}
fill();

$('use').onclick = () => { $('std').value = now.position.toFixed(4); $('duc').focus(); };
$('add').onsubmit = e => {
  e.preventDefault();
  for (const id of ['std', 'duc']) if (!number($(id).value)) {
    $(id).focus();
    return toast(`${id.toUpperCase()}: ${$(id).value ? `"${$(id).value}" is not a number. Write it like 12.5` : 'enter a value first.'}`);
  }
  record.readings.push([$('std').value.trim(), $('duc').value.trim()]);
  keep();
  $('std').value = $('duc').value = '';
  list(true);
};

$('save').onclick = () => {
  const serial = (record.details['Sl. No.'] || '').trim();
  if (!serial) { $('d1').focus(); return toast('Enter the Sl. No. first.'); }
  if (record.savedFor && record.savedFor !== serial)
    return toast(`These readings belong to ${record.savedFor}. Press New instrument first.`);
  const d = new Date(), two = n => String(n).padStart(2, '0');
  const day = [d.getFullYear(), two(d.getMonth() + 1), two(d.getDate())], time = [two(d.getHours()), two(d.getMinutes()), two(d.getSeconds())];
  const lines = [...NAMES.map(n => [n, record.details[n] || '']), ['Timestamp', day.join('-') + ' ' + time.join(':')], [],
                 ['sl_no', 'std_reading', 'duc_reading'], ...record.readings.map((r, i) => [i + 1, ...r])];
  const csv = '\ufeff' + lines.map(l => l.map(v => /[",\r\n]/.test(v) ? `"${String(v).replaceAll('"', '""')}"` : v).join(',')).join('\r\n') + '\r\n';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = `calibration_${serial.replace(/[^\w.-]+/g, '_')}_${day.join('')}${time.join('')}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  record.savedFor = serial;
  record.saved = record.readings.length;
  keep();
  toast('Saved to your downloads. Press New instrument when you have the file.');
};

let sure;
$('next').onclick = () => {
  const lost = record.readings.length - record.saved;
  if (lost && !sure) {    // ask in the button: a dialog would stop a running move
    $('next').textContent = `Discard ${lost} unsaved?`;
    sure = setTimeout(calmDown, 4000);
    return;
  }
  calmDown();
  record = { details: {}, readings: [], savedFor: null, saved: 0 };
  keep();
  fill();
};
function calmDown() { clearTimeout(sure); sure = 0; $('next').textContent = 'New instrument'; }

// ---------------------------------------------------------------- network
let netTimer, edited = false;
const isStatic = () => $('net').elements.dhcp.value === '0';

function mode() {
  const s = isStatic();
  $('mode').classList.toggle('second', s);
  [...$('mode').children].forEach((l, i) => l.classList.toggle('chosen', s === !!i));
  document.querySelectorAll('.manual').forEach(f => {
    f.classList.toggle('auto', !s);
    f.querySelector('input').readOnly = !s;
  });
}
function wrong(field, text) {
  document.querySelectorAll('#net .field.wrong').forEach(f => { f.classList.remove('wrong'); f.querySelector('em').textContent = ''; });
  if (!field) return;
  const f = $(field).closest('.field');
  f.querySelector('em').textContent = text;
  f.classList.add('wrong');
  $(field).focus();
}
function showNetwork(n) {
  say($('wifi-state'), { connected: 'Your Wi-Fi, connected', connecting: 'Your Wi-Fi, connecting', off: 'Your Wi-Fi, not connected' }[n.wifi]);
  $('wifi-name').textContent = n.ssid;
  say($('wifi-address'), n.address ? `http://${n.address}  (signal ${n.signal} dBm)`
    : n.wifi === 'connecting' ? 'This takes up to 20 seconds.' : 'Check the name and password, and that the router is on.');
  if (edited) return;
  $('ssid').value = n.ssid;
  $('net').elements.dhcp.value = n.dhcp ? '1' : '0';
  for (const k of ['ip', 'mask', 'gateway', 'dns']) $(k).value = /^[1-9]/.test(n[k]) ? n[k] : '';
  mode();
}
async function pollNetwork() {
  clearTimeout(netTimer);
  if ($('network').hidden) return;
  try { showNetwork(await api('network')); } catch {}
  netTimer = setTimeout(pollNetwork, 2000);
}
$('net').oninput = () => { edited = true; mode(); };
$('reveal').onclick = () => {
  const hide = $('password').type === 'text';
  $('password').type = hide ? 'password' : 'text';
  $('reveal').textContent = hide ? 'Show' : 'Hide';
  $('reveal').setAttribute('aria-pressed', !hide);
};
$('net').onsubmit = async e => {
  e.preventDefault();
  wrong();
  $('join').disabled = true;
  try {
    const n = await api('network', new FormData($('net')));
    edited = false;
    $('password').value = '';
    showNetwork(n);
    toast('Saved. If this page stops answering, join the hotspot ScaleCalibrate and open http://192.168.4.1');
  } catch (e) {
    if (e.field) wrong(e.field, e.message); else failed(e);
  }
  $('join').disabled = false;
};
mode();

// ---------------------------------------------------------------- tabs, theme
function open(page) {
  for (const b of $('tabs').children) {
    const chosen = b.dataset.page === page;
    b.classList.toggle('chosen', chosen);
    chosen ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current');
    $(b.dataset.page).hidden = !chosen;
  }
  $('tabs').classList.toggle('second', page === 'network');
  pollNetwork();
}
$('tabs').onclick = e => { if (e.target.dataset.page) location.hash = e.target.dataset.page; };
const follow = () => open(location.hash === '#network' ? 'network' : 'calibrate');
addEventListener('hashchange', follow);
follow();

const dark = () => root.dataset.theme === 'dark';
$('theme').setAttribute('aria-checked', dark());
$('theme').onclick = () => {
  root.dataset.theme = dark() ? 'light' : 'dark';
  $('theme').setAttribute('aria-checked', dark());
  scale.colors();
};

poll();
</script>
</body>
</html>
)PAGE";
