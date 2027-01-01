import datetime, json, os, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import update as u
key = urllib.parse.quote(urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip()), safe="")
w = sys.argv[1]; old = json.load(open("base/prices.json", encoding="utf-8")); unit = u.units(old["items"]); until = time.time() + 2400
days = [(datetime.date.fromisoformat(w) + datetime.timedelta(days=n)).isoformat() for n in range(7)]
with ThreadPoolExecutor(8) as p:
    got = list(p.map(lambda j: (j[1], u.fetch(key, u.CODE[j[1]], j[0], until)), [(d, m) for d in days for m in u.CODE]))
rows = {m: [] for m in u.CODE}
for m, l in got: rows[m] += l
print(w, "거래", sum(map(len, rows.values())))
by = u.group(rows)
def was(l):
    u.CUT = (5, 35, 40, 20); r = u.split([(x[6] * 10 / x[4], x[5] * x[4]) for x in l])[:3] + [len(l)]; u.CUT = (20, 60, 20); return r
same = all_ = 0
for x in old["kinds"]:
    if x["w"] != w: continue
    g = u.gather(by, x); m = {}
    for c in u.CODE:
        if c in g:
            m[c] = u.price(g[c], u.box(g[c], unit[x["i"]])); all_ += 1; same += was(g[c]) == x["m"].get(c, [])[:4]
    gone = [c for c in x["m"] if c not in m]
    print("@@" + json.dumps([x["k"], m, gone], separators=(",", ":")))
print("예전 방식으로 다시 계산해 지금 값과 똑같은 시장", same, "/", all_)
