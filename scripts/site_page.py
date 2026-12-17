"""The interactive page behind the profile images, published with GitHub Pages.

build.py calls write_site(data, tokens, out_dir). The page reads the same data
as the images and takes every colour from the livery tokens.
"""
import html, json, os

THEME_KEYS = ["bg.ground", "bg.panel", "bg.control", "bg.hover", "line.default", "line.subtle",
              "text.primary", "text.secondary", "text.tertiary",
              "signal.critical", "signal.caution", "signal.ok", "signal.ask", "signal.select",
              "data.1", "data.2", "data.3"]


def css_vars(theme):
    return ";".join("--%s:%s" % (k.replace(".", "-"), theme[k]) for k in THEME_KEYS)


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>zathi</title>
<meta name="description" content="always one more lap to go">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@300;400;500&family=Geist+Mono&display=swap" rel="stylesheet">
<link rel="icon" href="mark.svg">
<style>
:root{%(dark)s;--ramp0:var(--bg-control);--ramp1:var(--line-default);--ramp2:var(--data-3);--ramp3:var(--data-2);--ramp4:var(--data-1);--caliper:#4A4B50;--ease:cubic-bezier(%(ease)s);--t:%(morph)sms;color-scheme:dark}
@media (prefers-color-scheme:light){:root{%(light)s;--ramp0:%(l0)s;--ramp1:%(l1)s;--ramp2:%(l2)s;--ramp3:%(l3)s;--ramp4:%(l4)s;color-scheme:light}}
*{box-sizing:border-box;min-width:0}
html{background:var(--bg-ground)}
body{margin:0;color:var(--text-primary);font:15px/1.5 Geist,system-ui,sans-serif;min-height:100vh;position:relative}
body::before{content:"";position:fixed;inset:0;pointer-events:none;opacity:.06;background-image:url("data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='200'%%3E%%3Cfilter id='n'%%3E%%3CfeTurbulence type='fractalNoise' baseFrequency='.85'/%%3E%%3C/filter%%3E%%3Crect width='200' height='200' filter='url(%%23n)'/%%3E%%3C/svg%%3E")}
main{max-width:920px;margin:0 auto;padding:56px 24px 80px;display:grid;gap:24px}
.label{font:11px/1 'Geist Mono',ui-monospace,monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--text-tertiary)}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}
h1{margin:24px 0 8px;font-weight:300;font-size:clamp(56px,12vw,96px);line-height:.9;letter-spacing:-.04em}
.bio{margin:0;color:var(--text-secondary);font-size:18px}
a{color:inherit}
.built{display:inline-flex;align-items:center;gap:10px;color:var(--text-secondary);text-decoration:none;border-radius:10px;padding:6px 8px;margin:-6px -8px}
.built b{font-weight:300;font-size:22px;letter-spacing:-.03em;color:var(--text-primary)}
.built svg{color:var(--text-primary)}
.built:hover{background:var(--bg-hover)}
:focus-visible{outline:1.5px solid var(--signal-select);outline-offset:2px}
section{background:var(--bg-panel);border-radius:20px;padding:28px}
.stats{display:flex;gap:48px;flex-wrap:wrap;margin:20px 0 24px}
.stats b{display:block;font-weight:300;font-size:32px;line-height:1.1}
.stats span{color:var(--text-tertiary);font-size:12px}
.grid{display:grid;grid-auto-flow:column;grid-template-rows:repeat(7,1fr);gap:3px;overflow-x:auto;padding:4px}
.grid button{all:unset;width:11px;height:11px;border-radius:2.5px;cursor:pointer;transition:box-shadow var(--t) var(--ease)}
.grid button[data-l="0"]{background:var(--ramp0)}.grid button[data-l="1"]{background:var(--ramp1)}.grid button[data-l="2"]{background:var(--ramp2)}.grid button[data-l="3"]{background:var(--ramp3)}.grid button[data-l="4"]{background:var(--ramp4)}
.grid button.lit{box-shadow:0 0 0 1.5px var(--text-primary)}
.grid button[aria-pressed="true"]{box-shadow:0 0 0 1.5px var(--signal-select),0 0 10px color-mix(in srgb,var(--signal-select) 50%%,transparent)}
.grid button:focus-visible{outline:none;box-shadow:0 0 0 1.5px var(--signal-select)}
.day{margin-top:20px;border-top:1px solid var(--line-subtle);padding-top:16px;min-height:120px}
.day h3{margin:0 0 10px;font-weight:500;font-size:15px}
.day ol{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.day li{display:flex;gap:12px;font-size:14px;color:var(--text-secondary)}
.day li time{font:12px/1.7 'Geist Mono',monospace;color:var(--text-tertiary);flex:none}
.day li b{font-weight:500;color:var(--text-primary);flex:none}
.empty{color:var(--text-tertiary);font-size:14px;margin:0}
.rhythm{display:grid;grid-template-columns:repeat(24,1fr);gap:4px;align-items:end;height:72px;margin-top:20px}
.rhythm button{all:unset;cursor:pointer;height:100%%;display:flex;align-items:flex-end;border-radius:3px}
.rhythm i{display:block;width:100%%;border-radius:2px;background:var(--ramp2);transition:background var(--t) var(--ease)}
.rhythm button[data-peak] i{background:var(--ramp4)}
.rhythm button:hover i,.rhythm button:focus-visible i{background:var(--text-primary)}
.rhythm button:focus-visible{outline:1.5px solid var(--signal-select);outline-offset:3px}
.hours{display:grid;grid-template-columns:repeat(4,1fr);font:10px 'Geist Mono',monospace;color:var(--text-tertiary);margin-top:8px}
.row{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;align-items:baseline}
.note{color:var(--text-secondary);font-size:13px}
.bar{display:flex;gap:3px;margin:18px 0 12px}.bar i{height:6px;border-radius:1.5px}
.langs{display:flex;gap:24px;flex-wrap:wrap;font-size:13px;color:var(--text-secondary)}
.langs span::before{content:"";display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:var(--c)}
footer{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;color:var(--text-tertiary);font-size:13px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
</head>
<body>
<main>
<header>
<div><span class="label">%(login_upper)s</span><h1>%(login)s</h1><p class="bio">always one more lap to go</p></div>
<a class="built" href="https://github.com/%(login)s/livery">built on <b>livery</b>%(mark)s</a>
</header>
<section aria-labelledby="act">
<div class="row"><span class="label" id="act">activity</span><span class="label">updated %(updated)s</span></div>
<div class="stats" id="stats"></div>
<div class="grid" id="grid" role="grid" aria-label="contributions in the last year, one square a day"></div>
<div class="day" id="day" aria-live="polite"></div>
</section>
<section aria-labelledby="rh">
<div class="row"><span class="label" id="rh">rhythm</span><span class="note" id="rhnote"></span></div>
<div class="rhythm" id="rhythm"></div>
<div class="hours"><span>00</span><span>06</span><span>12</span><span>18</span></div>
</section>
<section aria-labelledby="lg">
<span class="label" id="lg">languages</span>
<div class="bar" id="bar"></div>
<div class="langs" id="langs"></div>
</section>
<footer><a href="https://github.com/%(login)s">github.com/%(login)s</a><span>livery v%(version)s</span></footer>
</main>
<script id="data" type="application/json">%(data)s</script>
<script>
{
const D=JSON.parse(document.getElementById('data').textContent);
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const days=D.days;
const byDay={};D.commits.forEach(c=>{(byDay[c.day]=byDay[c.day]||[]).push(c)});
const counts=days.map(d=>d.n).filter(n=>n).sort((a,b)=>a-b);
const top=counts[Math.floor(counts.length*.9)]||1;
const lvl=n=>!n?0:Math.min(4,1+Math.floor(3*n/top));
const total=days.reduce((a,d)=>a+d.n,0);
let longest=0,run=0;days.forEach(d=>{run=d.n?run+1:0;longest=Math.max(longest,run)});
let cur=0;for(let i=days.length-1;i>=0;i--){if(days[i].n)cur++;else if(i<days.length-1||cur)break}
$('stats').innerHTML=[[total.toLocaleString('en'),'contributions this year'],[longest+' d','longest streak'],[cur+' d','current streak']].map(([b,s])=>`<div><b>${b}</b><span>${s}</span></div>`).join('');
const fmt=iso=>new Date(iso+'T12:00:00').toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'}).toLowerCase();
const pad=new Date(days[0].date+'T12:00:00').getDay();
$('grid').innerHTML='<span></span>'.repeat(pad)+days.map((d,i)=>`<button data-i="${i}" data-l="${lvl(d.n)}" tabindex="-1" aria-label="${fmt(d.date)}, ${d.n} contributions" aria-pressed="false"></button>`).join('');
const cells=[...$('grid').querySelectorAll('button')];
let sel=days.length-1;for(let i=days.length-1;i>=0;i--)if(days[i].n){sel=i;break}
function show(i){const d=days[i],list=byDay[d.date]||[];
$('day').innerHTML=`<h3>${fmt(d.date)} · ${d.n} contribution${d.n==1?'':'s'}</h3>`+(list.length?`<ol>${list.map(c=>`<li><time>${c.time}</time><b>${esc(c.repo)}</b><span>${esc(c.message.toLowerCase())}</span></li>`).join('')}</ol>`:`<p class="empty">${d.n?'contributions outside public commits':'nothing that day'}</p>`)}
function pick(i,focus){cells[sel].setAttribute('aria-pressed','false');cells[sel].tabIndex=-1;sel=i;cells[i].setAttribute('aria-pressed','true');cells[i].tabIndex=0;if(focus)cells[i].focus();show(i)}
cells.forEach((b,i)=>{b.onmouseenter=()=>show(i);b.onclick=()=>pick(i)});
$('grid').onmouseleave=()=>show(sel);
$('grid').onkeydown=e=>{const m={ArrowUp:-1,ArrowDown:1,ArrowLeft:-7,ArrowRight:7}[e.key];if(m===undefined)return;e.preventDefault();const j=sel+m;if(j>=0&&j<days.length)pick(j,true)};
pick(sel);
const hours=Array(24).fill(0);D.commits.forEach(c=>hours[c.hour]++);
const max=Math.max(...hours,1),peak=hours.indexOf(Math.max(...hours));
$('rhnote').textContent=D.commits.length?`most commits around ${String(peak).padStart(2,'0')} h, local time`:'';
$('rhythm').innerHTML=hours.map((n,h)=>`<button data-h="${h}" ${h===peak?'data-peak':''} aria-label="${String(h).padStart(2,'0')} h, ${n} commits"><i style="height:${Math.max(3,72*n/max)}px"></i></button>`).join('');
const light=h=>cells.forEach((b,i)=>b.classList.toggle('lit',h!==null&&(byDay[days[i].date]||[]).some(c=>c.hour===h)));
$('rhythm').querySelectorAll('button').forEach(b=>{const h=+b.dataset.h;b.onmouseenter=b.onfocus=()=>{light(h);$('rhnote').textContent=`${String(h).padStart(2,'0')} h · ${hours[h]} commits, days lit above`};b.onmouseleave=b.onblur=()=>{light(null);$('rhnote').textContent=`most commits around ${String(peak).padStart(2,'0')} h, local time`}});
const L=D.languages,lt=L.reduce((a,[,v])=>a+v,0)||1,shades=['var(--ramp4)','var(--ramp3)','var(--ramp2)','var(--ramp1)'];
$('bar').innerHTML=L.map(([n,v],i)=>`<i style="flex:${v};background:${shades[i]}"></i>`).join('');
$('langs').innerHTML=L.map(([n,v],i)=>`<span style="--c:${shades[i]}">${esc(n.toLowerCase())} ${Math.round(100*v/lt)}%%</span>`).join('');
}
</script>
</body>
</html>
"""


def write_site(data, tokens, out_dir, mark_svg, local):
    dark, light = tokens["themes"]["dark"], tokens["themes"]["light"]
    b = {k.split(".")[-1]: v for k, v in tokens["base"].items() if k.startswith("base.color.")}
    langs = sorted(data["languages"].items(), key=lambda kv: -kv[1])
    parts = langs[:3] + ([("other", sum(v for _, v in langs[3:]))] if len(langs) > 3 else [])
    commits = []
    for c in data.get("commits", []):
        t = local(c["date"])
        commits.append({"repo": c["repo"], "message": c["message"], "day": t.date().isoformat(),
                        "time": t.strftime("%H:%M"), "hour": t.hour})
    payload = {"days": [{"date": d["date"], "n": d["contributionCount"]} for d in data["days"][-364:]],
               "commits": commits, "languages": parts}
    os.makedirs(out_dir, exist_ok=True)
    page = PAGE % {
        "dark": css_vars(dark), "light": css_vars(light),
        "l0": light["bg.group"], "l1": light["line.default"], "l2": b["slate"],
        "l3": light["text.secondary"], "l4": light["text.primary"],
        "ease": ",".join(str(x) for x in tokens["base"]["easing.default"]),
        "morph": tokens["base"]["duration.morph"],
        "login": html.escape(data["login"]), "login_upper": html.escape(data["login"].upper()),
        "updated": local(data["now"]).strftime("%d %b, %H:%M").lower(),
        "version": html.escape(str(data.get("livery_version", "0.1"))),
        "mark": '<svg width="24" height="24" viewBox="0 0 26 26" aria-hidden="true">%s</svg>' % mark_svg(0, 0, 26, "currentColor", "var(--caliper)"),
        "data": json.dumps(payload).replace("</", "<\\/"),
    }
    with open(os.path.join(out_dir, "index.html"), "w") as f:
        f.write(page)
    with open(os.path.join(out_dir, "mark.svg"), "w") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 26 26">%s</svg>' % mark_svg(0, 0, 26, "#ECEAE4", "#4A4B50"))
