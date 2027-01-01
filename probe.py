"""옛 거래를 주는지와 한 해를 받는 데 드는 호출 수를 본다(임시). 값과 인증키는 적지 않는다"""
import os, math, urllib.parse, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import update as u
key = urllib.parse.quote(urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip()), safe="")
n = 0
def see(m, d):
    global n
    for _ in range(2):
        n += 1
        try:
            total, got = u.ask(key, u.CODE[m], d, 1)
            return total, len([r for r in (u.row(t, d) for t in got) if r])
        except RuntimeError as e: why = str(e)[:60]
    return why, 0
first = see("db", "2026-12-30"); print("대구 2026-12-30", first)
if isinstance(first[0], str): raise SystemExit("이 컴퓨터는 연결되지 않음")
for d in ("2026-01-06", "2025-12-30", "2025-06-17", "2024-12-30", "2023-12-28", "2021-12-28", "2018-12-27"): print("대구", d, see("db", d))
for d in ("2025-12-30", "2025-08-12"):
    with ThreadPoolExecutor(4) as p: r = dict(zip(u.CODE, p.map(lambda m: see(m, d), u.CODE)))
    ok = {m: t for m, (t, _) in r.items() if isinstance(t, int)}
    print(d, "자료 있는 시장", sum(t > 0 for t in ok.values()), "거래", sum(ok.values()), "필요한 호출", sum(max(1, math.ceil(t / 1000)) for t in ok.values()), "실패", len(r) - len(ok))
print("쓴 호출", n)
