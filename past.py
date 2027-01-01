"""옛날의 하루별 가격을 모은다. past/<연-월>/<품목>.json에 {품종: {날짜: {시장: [고가, 중가, 저가, 거래 수]}}}, past/list.json에 가격이 있는 날들.
가격을 받을 때마다 최근 가격을 여기에도 쌓고(keep), 작년 것은 하루에 하루치씩 더 받는다(more).
한꺼번에 받을 때: python3 past.py get 2026-10-01:2026-12-01 2025-12-01:2026-02-28, 이어서 python3 past.py put (같은 기간)"""
import datetime, json, os, shutil, sys, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import update as u

CALLS = 7000   # 한꺼번에 받을 때 쓰는 호출 수. 하루 한도는 10,000번이고 평소에 1,200번쯤 쓴다. 실패한 것도 센다
LATE = 3       # 낙찰한 뒤 정산 자료로 들어오기까지 기다리는 날 수
BIG = ("ga", "db", "gs")  # 일요일에는 큰 시장부터 물어 모두 쉬었으면 나머지는 묻지 않는다
STOP = 40      # 잇달아 이만큼 실패하면 한도를 넘었거나 연결이 끊긴 것으로 보고 멈춘다


def shift(d, n):
    return (datetime.date.fromisoformat(d) + datetime.timedelta(days=n)).isoformat()


def span(a, z):
    out = []
    while a <= z:
        out.append(a)
        a = shift(a, 1)
    return out


def read(path, other):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else other


def write(path, v):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".new", path)


def keep(new, out="out/past"):
    """{품목: {품종: {날짜: {시장: 값}}}}를 월별 파일에 얹는다. 같은 날은 새것으로 바꾼다"""
    month, had = {}, read(f"{out}/list.json", {"days": []})
    for i, ks in new.items():
        for k, v in ks.items():
            for d, m in v.items():
                month.setdefault((d[:7], i), {}).setdefault(k, {})[d] = m
    for (ym, i), ks in month.items():
        all_ = read(f"{out}/{ym}/{i}.json", {})
        for k, v in ks.items():
            all_[k] = dict(sorted({**all_.get(k, {}), **v}.items()))
        write(f"{out}/{ym}/{i}.json", all_)
    had["days"] = sorted({*had["days"], *(d for ks in new.values() for v in ks.values() for d in v)})
    write(f"{out}/list.json", had)


def day(kinds, d, load):
    """낙찰일이 d인 거래의 가격. load(날짜)는 그날 정산된 {시장: 거래 목록}"""
    rows = {m: [] for m in u.CODE}
    for e in span(shift(d, -1), shift(d, LATE)):
        for m, l in load(e).items():
            rows[m] += [r for r in l if r[3][:10] == d]
    return {i: got for i, ks in u.daily(kinds, rows, [d], {}).items() if (got := {k: v for k, v in ks.items() if v})}


def loader(home):
    last = {}

    def load(d):
        if d not in last:
            if len(last) > LATE + 3:
                last.pop(min(last))
            last[d] = {m: read(f"{home}/{d}/{m}.json", []) for m in u.CODE}
        return last[d]
    return load


class Getter:
    """날짜와 시장마다 한 번씩 받아 둔다. 호출 수를 파일에 적어 다시 돌려도 이어서 센다"""
    def __init__(self, key, home, most, until):
        self.key, self.home, self.most, self.until, self.ask = key, home, most, until, u.ask
        self.n, self.bad, self.lock = read(f"{home}/calls.json", 0), 0, threading.Lock()
        self.why, self.took = {}, []  # 실패한 까닭과 걸린 시간(초)

    def count(self, *a):
        with self.lock:
            if self.n >= self.most or self.bad >= STOP:
                raise SystemExit
            self.n += 1
        t = time.time()
        try:
            got = self.ask(*a)
        except RuntimeError as e:
            with self.lock:
                self.bad += 1
                self.why[str(e)] = self.why.get(str(e), 0) + 1
            raise
        self.bad = 0
        self.took.append(time.time() - t)
        return got

    def one(self, d, m):
        p = f"{self.home}/{d}/{m}.json"
        if not os.path.exists(p):
            try:
                write(p, u.fetch(self.key, u.CODE[m], d, self.until))
            except (RuntimeError, SystemExit):
                return False
        return True

    def day(self, d, pool):
        """그날을 모두 받았으면 참"""
        first = BIG if datetime.date.fromisoformat(d).weekday() == 6 else ()
        ok = all(pool.map(lambda m: self.one(d, m), first))
        if first and ok and not any(read(f"{self.home}/{d}/{m}.json", []) for m in first):
            return True
        return all(list(pool.map(lambda m: self.one(d, m), [m for m in u.CODE if m not in first]))) and ok

    def run(self, days):
        u.ask = self.count
        try:
            with ThreadPoolExecutor(10) as pool:
                for d in days:
                    ok = self.day(d, pool)
                    print(d, "받음" if ok else "덜 받음", f"호출 {self.n}", f"한 번에 {sorted(self.took)[len(self.took) // 2]:.1f}초" if self.took else "", f"실패 {self.why}" if self.why else "", flush=True)
                    self.took, self.why = [], {}
                    if self.n >= self.most or self.bad >= STOP or time.time() > self.until:
                        print("멈춤:", "호출 수" if self.n >= self.most else "잇달아 실패" if self.bad >= STOP else "시간", flush=True)
                        break
        finally:
            u.ask = self.ask
            write(f"{self.home}/calls.json", self.n)
        return [d for d in days if not self.done(d)]

    def done(self, d):
        have = [m for m in u.CODE if os.path.exists(f"{self.home}/{d}/{m}.json")]
        return len(have) == len(u.CODE) or datetime.date.fromisoformat(d).weekday() == 6 and set(BIG) <= set(have) and not any(read(f"{self.home}/{d}/{m}.json", []) for m in BIG)


def more(key, kinds, today, home="raw/old", out="out/past"):
    """작년 것을 하루에 하루치씩 더 받는다. 이미 있는 날에 닿으면 그만둔다"""
    had = read(f"{out}/list.json", {})
    d = had.get("next")
    if not d or had.get("on") == today or d in had["days"] or d >= shift(today, -31):
        return
    g = Getter(key, home, 400, time.time() + 420)
    g.n = 0
    if g.run(span(shift(d, -1), shift(d, LATE))):
        return print("작년 것은 다음에 이어 받음", d)
    keep(day(kinds, d, loader(home)), out)
    had = read(f"{out}/list.json", {})
    had.update(next=shift(d, 1), on=today)
    write(f"{out}/list.json", had)
    for e in os.listdir(home):
        if e < shift(d, -1) and os.path.isdir(f"{home}/{e}"):
            shutil.rmtree(f"{home}/{e}")
    print("작년 것 하루 더 받음", d, "호출", g.n)


def main():
    what, parts = sys.argv[1], [p.split(":") for p in sys.argv[2:]]
    if what == "get":
        key = urllib.parse.quote(urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip()), safe="")
        g = Getter(key, "old", CALLS, time.time() + 5 * 3600)
        if all(g.done(d) for a, z in parts for d in span(shift(a, -1), shift(z, LATE))):
            return print("이미 모두 받음")
        for _ in range(2):
            g.n += 1
            try:
                u.ask(key, u.CODE["ga"], parts[0][1], 1)
                break
            except RuntimeError as e:
                print("연결 안 됨", e, flush=True)
        else:
            write("old/calls.json", g.n)
            sys.exit("이 컴퓨터는 공공데이터에 연결되지 않습니다. 다시 돌리세요.")
        want = [d for a, z in parts for d in reversed(span(shift(a, -1), shift(z, LATE)))]
        left = g.run(want)
        if left and g.n < CALLS and g.bad < STOP:
            left = g.run(left)
        print("호출", g.n, "남은 날", left)
        sys.exit(1 if left else 0)
    kinds, load, g, whole = json.load(open("out/prices.json", encoding="utf-8"))["kinds"], loader("old"), Getter("", "old", 0, 0), True
    for i in {k["i"] for k in kinds}:  # 지금 보여주는 최근 가격도 함께 쌓는다
        keep({i: read(f"out/deals/{i}.json", {}).get("@", {})})
    for a, z in parts:
        new = {}
        for d in span(a, z):
            if not all(g.done(e) for e in span(shift(d, -1), shift(d, LATE))):  # 다 받지 못한 날은 다음에 넣는다
                whole = False
                continue
            for i, ks in day(kinds, d, load).items():
                for k, v in ks.items():
                    new.setdefault(i, {}).setdefault(k, {}).update(v)
        keep(new)
    had = read("out/past/list.json", {})
    if whole:
        had["next"] = shift(parts[-1][1], 1)
    write("out/past/list.json", had)
    print("가격이 있는 날", len(had["days"]), "모두 받음" if whole else "아직 덜 받음")


if __name__ == "__main__":
    main()
