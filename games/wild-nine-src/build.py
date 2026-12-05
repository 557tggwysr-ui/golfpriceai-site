import json
t=open('template.html').read()
t=t.replace('/*ENGINE*/',open('engine.js').read()).replace('/*QUIPS*/',open('quips.js').read()).replace('/*KIT*/',json.dumps(json.load(open('kit.json')),separators=(',',':'))).replace('/*SHOPP*/',json.dumps(json.load(open('shopprices.json')),separators=(',',':'))).replace('/*PROMO*/',json.dumps(json.load(open('promo.json')),separators=(',',':'))).replace('/*UI*/',open('ui.js').read())
# Keep the game master's difficulty tuning (John approves it through the Fix pack). It lives only in the
# built page, so a rebuild from template.html used to wipe it: on 4 Dec 2026 a week of approved tuning was
# merged at 17:09 and gone by 19:40. Carry over whatever the live page holds; the game master prunes old days.
import re, os
LIVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'play', 'wild-nine', 'index.html')
TUNE = re.compile(r'window\.WN_TUNING=(\{.*?\});</script>', re.S)
try:
    live = TUNE.search(open(LIVE).read())
except OSError:
    live = None
if live:
    json.loads(live.group(1))  # never carry over anything that isn't valid JSON
    m = TUNE.search(t)
    t = t[:m.start(1)] + live.group(1) + t[m.end(1):]
open('index.html','w').write(t)

# a test copy for John: unlimited Birdies, every monthly drop in the shop now
tt=t.replace('<body>','<body><div class="testban">TEST COPY · UNLIMITED BIRDIES · NOT FOR SHARING</div><script>window.WN_TEST=true</script>',1)
assert tt!=t
open('index-test.html','w').write(tt.replace('<title>Wild Nine · GolfPrice AI</title>','<title>Wild Nine TEST · GolfPrice AI</title>'))
