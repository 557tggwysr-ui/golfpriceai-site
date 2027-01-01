import json,re
g=json.load(open('/tmp/uv/game2.json'));p='/tmp/dgs/play/lab/golf-vs-ufos/index.html';s=open(p).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]);s=s.replace(a,b)
q=lambda t:"'"+t.replace("'","\\'")+"'"
pair=lambda L:', '.join('['+', '.join(str(x) if isinstance(x,int) else q(x) for x in a)+']' for a in L)
# chats
r("[4, 'Aye. Home time.', 'u9e']]\n  ];","[4, 'Aye. Home time.', 'u9e']],\n"+',\n'.join('    ['+pair(c)+']' for c in g['chat'])+"\n  ];")
r("// nine conversations, told in turn","// thirteen conversations, told in turn")
# kev as a mate
i=s.index('var KEV_SAYS = {')
for k,L in g['mate'].items():
    a=s.index(k+': [',i);b=s.index(']]',a)+1;s=s[:b]+', '+pair(L)+s[b:]
# the lads you play as
i=s.index('var ME_SAYS = {')
for w,o in g['me'].items():
    a=s.index(w+': { pick',i);e=s.index('\n',a)
    line=s[a:e]
    for k,L in o.items():
        if not L: continue
        if k=='special': continue
        if k in('save','flag'): b=line.index('lose: [');line=line[:b]+k+': ['+pair(L)+'], '+line[b:];continue
        b=line.index(']]',line.index(k+': ['))+1;line=line[:b]+', '+pair(L)+line[b:]
    s=s[:a]+line+s[e:]
    j=s.index('var SP_SAYS = {');a=s.index(w+': [',j);b=s.index(']]',a)+1;s=s[:b]+(', '+pair(o['special']) if o['special'] else '')+s[b:]
# the commentator
a=s.index('VOXN = {');b=s.index('}',a)+1
s=s[:a]+"""VOXN = { start: ['start1', 'start2', 'start3', 'start4'], run3: ['run3a', 'run3e', 'run3b', 'run3f', 'run3c', 'run3d'], run5: ['run5a', 'run5c', 'run5b', 'run5d'], run8: ['run8', 'run8b', 'run8c'], broke: ['broke', 'broke2', 'broke3'], eagle: ['eagle', 'eagle2', 'eagle3'], albatross: ['albatross', 'albatross2'], flag: ['flag', 'flag2', 'flag3'], last: ['last', 'last2'], buggy: ['buggy', 'buggy2'], boss: ['boss', 'boss2', 'boss3'], bossdown: ['bossdown', 'bossdown2', 'bossdown3'], win: ['win', 'win2', 'win3'], lose: ['lose', 'lose2', 'lose3'], chase: ['chase1', 'chase3', 'chase2', 'chase4'], back: ['back1', 'back3', 'back2', 'back4'], clutch: ['clutch1', 'clutch3', 'clutch2', 'clutch4'], playon: ['playon1', 'playon2', 'playon3'], swarm: ['swarm', 'swarm2', 'swarm3', 'swarm4'], trophy: ['trophy', 'trophy2'], nineteenth: ['nineteenth', 'nineteenth2'], potgone: ['potgone', 'potgone2'], guest: ['guest', 'guest2'], allyours: ['allyours', 'allyours2'] }"""+s[b:]
r("  function loadVox() {","""  // Whose turn is it? Every set is told right through before a line comes round again, and it carries on from round to round.
  function turn(key, len, peek) { var T = save.vk = save.vk || {}, k = (T[key] === undefined ? T[key] = Math.floor(Math.random() * len) : T[key]) % len; if (!peek) T[key] = (k + 1) % len; return k; }
  function leanNet() { var nc = navigator.connection || {}; return nc.saveData || /2g|^3g$/.test(nc.effectiveType || ''); }
  function upNext(ids) { return ids.split(' ').map(function (id) { var v = VOXN[id]; return v ? v[turn('n-' + id, v.length, 1)] : id; }).join(' '); } // only the line that's coming, so more lines don't mean a bigger download
  function setNext(who, O) { var o = []; for (var k in O) { var i = turn(who + '-' + k, O[k].length, 1); o.push(O[k][i][1]); if (k === 'hit' || k === 'miss') o.push(O[k][(i + 1) % O[k].length][1]); } return o.join(' '); }
  function loadVox() {""")
r("fetchVox('start1 start2 run3a run3b flag win lose back1 clutch1');","fetchVox(upNext('start run3 flag win lose back clutch'));")
a=s.index("    var nc = navigator.connection || {}, rest = ");b=s.index("\n",a)
s=s[:a]+"    var rest = leanNet() ? [] : upNext('run5 run8 broke eagle albatross last buggy boss bossdown chase bank playon potgone nineteenth trophy guest swarm allyours winshot').split(' ');"+s[b:]
a=s.index("var k = (voxSaid['#' + id] = ");b=s.index("if (!b) return;",a)+len("if (!b) return;")
s=s[:a]+"var k = set.length > 1 ? turn('n-' + id, set.length) : 0, b = VOX[set[k]] || set.map(function (n) { return VOX[n]; }).filter(Boolean)[0]; if (set.length > 1 && !leanNet()) fetchVox(set[(k + 1) % set.length]); if (!b) return;"+s[b:]
a=s.index("  function meIds(w) {");b=s.index("\n",a);s=s[:a]+"  function meIds(w) { return setNext(w, ME_SAYS[w]); }"+s[b:]
r("var set = ME_SAYS[S.who][what], n = save.meN = (save.meN || 0) + 1, a = set[n % set.length]; face(PLAY[S.who].i, a[0], n % 2, false);","var set = ME_SAYS[S.who][what], n = turn(S.who + '-' + what, set.length), a = set[n]; fetchVox(set[(n + 1) % set.length][1]); if (what === 'hit' || what === 'miss') fetchVox(set[(n + 2) % set.length][1]); face(PLAY[S.who].i, a[0], n % 2, false);")
r("KEV_SAYS[what], n = save.kevN = (save.kevN || 0) + 1, a = set[n % set.length];","KEV_SAYS[what], n = turn(gz ? 'gaz-' + (what === 'here' ? 'start' : what) : 'mate-' + what, set.length), a = set[n]; fetchVox(set[(n + 1) % set.length][1]);")
r("'k1 k2 k3 k4 k5 k6 k7 k8'","setNext('mate', KEV_SAYS)",2)
r("sayNow(ME_SAYS[w].pick[0][1]);","sayNow(ME_SAYS[w].pick[turn(w + '-pick', ME_SAYS[w].pick.length)][1]);")
r("(ME_SAYS[S.who][won ? 'win' : 'lose'][0][1]);","((function (k) { return ME_SAYS[S.who][k][turn(S.who + '-' + k, ME_SAYS[S.who][k].length)][1]; })(won ? 'win' : 'lose'));")
r("if (flagsLeft() === 2) say('flag', 1);","if (flagsLeft() === 2 && !(S.who && ME_SAYS[S.who].flag && turn('flag', 2) && meSays('flag', 1))) say('flag', 1);")
r("sfx.save(bug); }\n    sfx.boom('raider');","sfx.save(bug); if (!bug && S.who && ME_SAYS[S.who].save) meSays('save', 0); }\n    sfx.boom('raider');")
nar=set(g['nar']);a=s.index('VOXN = {');b=s.index('}',a)+1
blk=s[a:b]
import os
for i in set(re.findall(r"'(\w+)'",blk)):
    if i not in nar and not os.path.exists('/tmp/dgs/play/lab/golf-vs-ufos/voice/'+i+'.mp3'): blk=blk.replace(", '"+i+"'",'');print('left out',i)
s=s[:a]+blk+s[b:]
open(p,'w').write(s)
