"""One-tap copying on the content pack page (John, 1 Jan 2027: "a copy button next to each platform's name... without clicking
the drop downs each time... if you can think of an even more efficient way, that would be great").

  * rows(): a copy button beside every platform's name; nothing to open first.
  * BAR: one button that stays at the bottom of the screen. Each tap copies the next thing to paste (TikTok caption, YouTube
    title, YouTube description, X, Pinterest title, Pinterest description) for the day's posts, and remembers where you are,
    so it's: tap, paste in the app, come back, tap. Kept on this device only.
"""
from html import escape as esc

ORDER = ["TikTok", "YouTube", "X", "Pinterest", "Instagram", "WhatsApp"]
AUTO = {"Instagram"}  # posts itself once ticked, so the bar leaves it out

CSS = """.cp{border-top:1px solid #eee;margin-top:8px;clear:both}.cp-r{display:flex;align-items:center;gap:8px;flex-wrap:wrap;border-bottom:1px solid #eee;padding:8px 0}
.cp-n{flex:1 1 96px;font-weight:700;line-height:1.2}.cp-n small{display:block;font-weight:400;color:#777;font-size:12px}
.cp-b{background:#14211a;color:#fff;border:0;border-radius:999px;padding:11px 16px;font:700 14px/1 system-ui;min-height:40px}.cp-b.on{background:#e6f4e2;color:#2b7a1c}
.padel .cp-b{background:#1F4FB8}.padel .cp-b.on{background:#e6edfb;color:#1F4FB8}.cp textarea{display:none}.cp-see[open] p{white-space:pre-wrap;font-size:13px;background:#f7f5ef;border-radius:8px;padding:8px 10px;margin:6px 0;overflow-wrap:anywhere}
body{padding-bottom:96px!important}#cpbar{position:fixed;left:0;right:0;bottom:0;z-index:20;background:#14211a;color:#fff;padding:8px 10px calc(8px + env(safe-area-inset-bottom));display:flex;gap:8px;align-items:center;box-shadow:0 -4px 18px rgba(0,0,0,.25)}
#cpbar[hidden]{display:none}#cpbar .go{flex:1;min-width:0;background:#3fae29;border-radius:12px;padding:10px 12px;text-align:left;font:700 16px/1.25 system-ui;color:#fff;border:0}#cpbar .go small{display:block;font-weight:400;font-size:12px;opacity:.9;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#cpbar .sm{background:#2c3d33;border:0;color:#fff;border-radius:12px;padding:14px 12px;font:700 14px/1 system-ui}#cpbar.pd .go{background:#1F4FB8}"""


def rows(pid, day, blocks, times, title, tiktok=True):
    """blocks: [(name, text)] as the pack page builds them, e.g. ("YouTube Shorts title", "...")."""
    by = {}
    for name, text in blocks:
        plat = name.split(" ")[0]
        part = "Title" if "title" in name.lower() else "Description" if "description" in name.lower() else "Copy"
        by.setdefault(plat, []).append((part, text))
    out = []
    for plat in sorted(by, key=lambda p: ORDER.index(p) if p in ORDER else 9):
        when = (times or {}).get(plat) or (times or {}).get(plat + " Shorts") or ""
        note = "posts itself once ticked" if "itself" in when or plat in AUTO and not when else (f"post at {when.split(' (')[0]}" if when else "")
        auto = plat in AUTO and "hand" not in when or (plat == "TikTok" and not tiktok)
        b = "".join(f'<button type="button" class="cp-b" data-p="{esc(plat)}" data-k="{part}"{" data-auto" if auto else ""} onclick="cpTap(this)">{part}</button>'
                    f"<textarea readonly tabindex='-1' aria-hidden='true'>{esc(text)}</textarea>" for part, text in by[plat])
        out.append(f'<div class="cp-r"><span class="cp-n">{esc(plat)}<small>{esc(note)}</small></span>{b}</div>')
    see = "".join(f"<p><b>{esc(n)}</b>\n{esc(t)}</p>" for n, t in blocks)
    return (f'<div class="cp" data-id="{esc(pid)}" data-day="{esc(day)}" data-title="{esc(title)}">{"".join(out)}'
            f'<details class="cp-see"><summary>See the words</summary>{see}</details></div>')


BAR = """<div id="cpbar" hidden><button class="sm" type="button" onclick="cpBack()" aria-label="Go back one">&#8249;</button>
<button class="go" type="button" onclick="cpGo()"><span id="cpt"></span><small id="cps"></small></button><button class="sm" type="button" onclick="cpSkip()">Skip post</button></div>"""

JS = r"""/* one-tap copying (1 Jan 2027) */
var CP=[],cpD='';
function cpKey(b){var x=b.closest('.cp');return 'cp-'+x.dataset.id+'-'+b.dataset.p+'-'+b.dataset.k}
function cpGet(k){try{return localStorage.getItem(k)}catch(e){return null}}
function cpSet(k,v){try{v?localStorage.setItem(k,v):localStorage.removeItem(k)}catch(e){}}
function cpMark(b,on){b.classList.toggle('on',on);b.textContent=(on?'✓ ':'')+b.dataset.k}
function cpPut(t){if(navigator.clipboard&&navigator.clipboard.writeText)return navigator.clipboard.writeText(t);var a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove();return Promise.resolve()}
function cpTap(b){return cpPut(b.nextElementSibling.value).then(function(){cpSet(cpKey(b),'1');cpMark(b,true);cpShow(b)},function(){b.textContent='Press and hold to copy';b.closest('.cp').querySelector('.cp-see').open=true})}
function cpName(b){return b.dataset.p+(b.dataset.k==='Copy'?(b.dataset.p==='X'?' post':' caption'):' '+b.dataset.k.toLowerCase())}
function cpNext(){return CP.find(function(b){return !cpGet(cpKey(b))})}
function cpShow(last){var bar=document.getElementById('cpbar'),n=cpNext(),left=CP.filter(function(b){return !cpGet(cpKey(b))}).length;
 if(!CP.length){bar.hidden=true;return}bar.hidden=false;
 var t=document.getElementById('cpt'),s=document.getElementById('cps');
 if(!n){t.textContent='All copied for '+cpD+' ✓';s.textContent='Nothing left to paste';bar.classList.remove('pd');return}
 bar.classList.toggle('pd',!!n.closest('.padel'));
 t.textContent='Copy '+cpName(n);s.textContent=(last?cpName(last)+' copied ✓ · ':'')+left+' left · '+n.closest('.cp').dataset.title}
function cpGo(){var n=cpNext();if(n)cpTap(n)}
function cpSkip(){var n=cpNext();if(n){CP.forEach(function(b){if(b.closest('.cp')===n.closest('.cp')&&!cpGet(cpKey(b)))cpSet(cpKey(b),'skip')});cpShow()}}
function cpBack(){var n=cpNext(),i=n?CP.indexOf(n):CP.length,b=CP[i-1];if(!b)return;var k=cpGet(cpKey(b))==='skip';CP.slice(0,i).forEach(function(x){if(x===b||(k&&x.closest('.cp')===b.closest('.cp')&&cpGet(cpKey(x))==='skip')){cpSet(cpKey(x),'');cpMark(x,false)}});cpShow()}
(function(){var all=[].slice.call(document.querySelectorAll('.cp-b'));all.forEach(function(b){if(cpGet(cpKey(b))==='1')cpMark(b,true)});
 var p={};new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).forEach(function(x){p[x.type]=x.value});
 var today=p.year+'-'+p.month+'-'+p.day,days=all.map(function(b){return b.closest('.cp').dataset.day}).filter(function(d){return d>=today}).sort(),day=days[0];
 if(!day)return;cpD=day===today?'today':new Date(day+'T12:00:00').toLocaleDateString('en-GB',{weekday:'long'});
 CP=all.filter(function(b){return b.closest('.cp').dataset.day===day&&!('auto' in b.dataset)});cpShow()})();"""
