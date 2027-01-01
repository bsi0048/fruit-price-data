import datetime, json, os, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import update as u
key = urllib.parse.quote(urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip()), safe="")
old = json.load(open("base/prices.json", encoding="utf-8")); until = time.time() + 2500
def one(j):
    d, m = j; p = f"old/{d}-{m}.json"
    if os.path.exists(p): return True
    try: got = u.fetch(key, u.CODE[m], d, until)
    except Exception as e: print("못 받음", d, m, e, flush=True); return False
    json.dump(got, open(p, "w", encoding="utf-8"), ensure_ascii=False); return True
os.makedirs("old", exist_ok=True)
def was(l):
    v = sorted([(x[6] * 10 / x[4], x[5] * x[4]) for x in l], reverse=True); T = sum(w for _, w in v); o = []; lo = 0
    for c in (5, 35, 40):
        hi = lo + c / 100 * T; a = b = at = 0
        for p, w in v: t = max(0, min(at + w, hi) - max(at, lo)); a += p * t; b += t; at += w
        o.append(round(a / b)); lo = hi
    return o + [len(l)]
for w in ["2026-06-19", "2026-08-06", "2026-09-10", "2026-10-16", "2026-12-25"]:
    days = [(datetime.date.fromisoformat(w) + datetime.timedelta(days=n)).isoformat() for n in range(7)]
    jobs = [(d, m) for d in days for m in u.CODE]
    for t in range(6):
        with ThreadPoolExecutor(6) as p: ok = list(p.map(one, jobs))
        jobs = [j for j, k in zip(jobs, ok) if not k]
        if not jobs: break
        time.sleep(20)
    print(w, "남은 것", jobs, flush=True)
    rows = {m: [] for m in u.CODE}
    for d in days:
        for m in u.CODE:
            if os.path.exists(p := f"old/{d}-{m}.json"): rows[m] += json.load(open(p, encoding="utf-8"))
    by = u.group(rows); same = n = 0
    for x in old["kinds"]:
        if x["w"] != w: continue
        g = u.gather(by, x); m = {c: u.price(g[c]) for c in u.CODE if c in g}
        for c in m: n += 1; same += was(g[c]) == x["m"].get(c, [])[:4]
        print("@@" + json.dumps([x["k"], m, [c for c in x["m"] if c not in m]], separators=(",", ":")))
    print("예전 방식으로 다시 계산해 지금 값과 똑같은 시장", same, "/", n, flush=True)
