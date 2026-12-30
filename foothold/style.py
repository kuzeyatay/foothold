"""Style for a self-contained report. Nothing is fetched or executed."""
CSS = """
:root{color-scheme:light dark;--bg:#fafaf7;--ink:#172d31;--soft:#526568;--line:#cdd7d3;
--tint:#eef2ef;--accent:#006754;--alert:#9c421d;--paper:#fff}
@media(prefers-color-scheme:dark){
:root{--bg:#121a1d;--ink:#e3e8e7;--soft:#b1c2c3;--line:#384d50;--tint:#1b2a2a;--paper:#162325;
--accent:#83debd;--alert:#ffae81}}
*{box-sizing:border-box}
body{margin:0 auto;padding:32px max(16px,4vw) 72px;max-width:1140px;background:var(--bg);
color:var(--ink);font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
header,footer{display:flex;justify-content:space-between;gap:12px 20px;flex-wrap:wrap;align-items:center}
header{border-bottom:2px solid var(--ink);padding-bottom:15px}
nav{display:flex;gap:16px;flex-wrap:wrap}
a{color:var(--accent);text-underline-offset:4px}
h1,h2{font-family:Georgia,serif;font-weight:normal;line-height:1.12}
h1{font-size:clamp(2rem,5vw,3.4rem);margin:.8em 0 .2em;letter-spacing:-.035em}
h2{font-size:1.9rem;margin:1.5em 0 .5em}
h3{font-size:1rem;margin:1em 0 .35em}
p{margin:.55em 0 .9em;max-width:82ch}
small,.muted,footer{color:var(--soft);font-size:.9rem}
pre{white-space:pre-wrap;font:inherit;overflow-wrap:anywhere;margin:.35em 0}
mark{color:inherit;background:color-mix(in srgb,var(--accent) 17%,var(--paper));box-decoration-break:clone}
dl{display:grid;grid-template-columns:repeat(4,1fr);margin:1.7em 0 1em;gap:16px}
dl div{border-top:1px solid var(--line);padding-top:10px}
dt,.badge,header b{font-size:.78rem;font-weight:650;letter-spacing:.06em;text-transform:uppercase}
dd{font-size:2.15rem;line-height:1.3;margin:0;letter-spacing:-.02em}
.good{color:var(--accent)}.warn{color:var(--alert)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 36px}
.scroll{overflow:auto}
table{border-collapse:collapse;font-size:.93rem;min-width:100%}
td,th{text-align:right;padding:.48em .68em;white-space:nowrap;border-bottom:1px solid var(--line)}
th:first-child{text-align:left;padding-left:0}
th:last-child,td:last-child{padding-right:0}
tbody th{font-weight:normal}
thead th{color:var(--soft);font-weight:550}
details{border-top:1px solid var(--line);padding:12px 0}
details:last-of-type{border-bottom:1px solid var(--line)}
summary{cursor:pointer;padding:3px 0}
.badge{display:inline-block;margin:0 10px 3px 0}
.review{margin-top:12px;background:var(--tint);padding:14px 18px}
.review p:last-child{margin-bottom:0}
.answers{margin-top:14px;border-top:1px solid var(--line)}
footer{margin-top:3em}
@media(max-width:680px){.grid{grid-template-columns:minmax(0,1fr);gap:8px}dl{grid-template-columns:1fr 1fr}
td,th{padding:.46em .45em}body{font-size:15px}nav{gap:10px}}
@media print{body{padding:0}.scroll{overflow:visible}nav{display:none}summary{break-inside:avoid}}
"""
