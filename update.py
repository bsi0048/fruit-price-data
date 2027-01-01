"""전국 도매시장의 과일 경매 자료를 받아 품종별 가격(prices.json)과 최근 거래(deals/)를 만든다. 하루 세 번 깃허브가 돌린다.
인증키는 환경 변수 DATA_GO_KR_KEY로만 받고, 화면과 파일 어디에도 적지 않는다."""
import datetime, json, os, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

KST = datetime.timezone(datetime.timedelta(hours=9))
API = "https://apis.data.go.kr/B552845/katOrigin/trades"  # 경매원천정보
CODE = dict(an="370401", db="220001", gi="371501", ph="370101", ga="110001", gu="311201", gs="110008", nc="230001", ss="230003",
            sw="310101", ay="310401", **{"as": "310901"}, cc="320101", wj="320201", gr="320301", cj="330101", ch="330201", ca="340101",
            oj="250001", ne="250003", eo="210001", by="210009", us="380201", pl="380101", ns="380303", jj="380401", gk="240001",
            sb="240004", jn="350101", ik="350301", je="350402", sc="360301")
# 품목 코드: (이름, 이보다 가벼운 상자는 뺌). 수입 과일과 곶감은 넣지 않는다
FRUIT = {"01": ("사과", 5), "02": ("배", 5), "03": ("포도", 1), "04": ("복숭아", 2), "05": ("단감", 2), "06": ("떫은감", 2), "08": ("자두", 2),
         "10": ("살구", 2), "11": ("참다래", 3), "14": ("감귤", 3), "15": ("만감", 2), "25": ("매실", 3), "27": ("무화과", .4),
         "57": ("체리", .4), "59": ("블루베리", .4), "71": ("플럼코트", 2)}
HOME = tuple("서울 부산 대구 인천 광주 대전 울산 세종 경기 강원 충 전 경 제주".split())
SHORT = {"경상북도": "경북", "경상남도": "경남", "전라북도": "전북", "전북특별자치도": "전북", "전라남도": "전남", "충청북도": "충북", "충청남도": "충남",
         "강원도": "강원", "강원특별자치도": "강원", "경기도": "경기", "제주도": "제주", "제주특별자치도": "제주", "서울특별시": "서울", "부산광역시": "부산",
         "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종"}
NAME = {"샤인마스캇": "샤인머스캣", "마스캇베리에이": "머스캣베일리에이", "골드키위": "골드"}
WEEK = 7       # 최근 며칠의 거래로 가격을 내는지
AGAIN = 4      # 늦게 들어오는 시장이 있어 최근 며칠은 날마다 다시 받는다
ENOUGH = 100   # 모든 시장을 합쳐 이만큼은 거래돼야 새 가격으로 바꾼다. 모자라면 지난 가격을 날짜와 함께 그대로 둔다
SMALL = .005   # 그 과일 거래의 이 비율이 안 되는 품종은 새로 넣지 않는다
KEEP = 20      # 시장과 품종마다 하루에 남기는 거래 수
SHOW = 31      # 하루별 가격을 보여주는 날 수(오늘까지)
LOW = 20  # 하루 거래가 이보다 적으면 오르내림을 적지 않는다. 계산기의 LOW와 같다
FEWEST = 20    # 거래가 있는 시장이 이보다 적으면 자료가 잘못된 것으로 보고 올리지 않는다
PART = .5      # 오늘은 거래가 평소 하루의 이만큼은 들어와야 최근 날로 본다
DONE = .2      # 끝난 날은 이만큼이면 된다. 연말이나 명절 앞에는 장이 작아 평소의 40%도 안 되는 날이 있다(2026-12-31)
CUT = (20, 60, 20)  # 비싼 순서로 세워 무게로 나누는 비율(%): 고가, 중가, 저가. 농넷의 전국 도매시장 화면과 같다. 바꾸면 base의 가격도 다시 만든다
MAIN = .3      # 그 과일의 기준 상자가 시장 거래의 이만큼은 되면 그 상자의 거래로만 가격을 낸다. 모자라면 그 시장에서 가장 많은 상자를 쓴다
LIMIT = 2100   # 받는 데 쓰는 시간(초)


def tidy(v):
    v = str(v or "").strip()
    return "" if v in (".", "-") else v


def number(x):
    return int(x) if float(x).is_integer() else float(x)


def place(t):
    w = t.split()[:2]
    if not w:
        return ""
    w[0] = SHORT.get(w[0], w[0])
    return re.sub(r"(..)[시군]$", r"\1", " ".join(w))


def row(t, day):
    """거래 하나를 쓸 값만 남긴다: [품목, 품종, 품종 이름, 시각, 상자 kg, 상자 수, 한 상자 값, 산지, 크기, 등급, 법인, 포장]. 쓰지 않을 거래면 None"""
    item, kind, name, where = t.get("gds_mclsf_cd"), t.get("gds_sclsf_cd"), t.get("gds_sclsf_nm") or "", (t.get("plor_nm") or "").strip()
    if item not in FRUIT or not kind or "수입" in name or (where and not where.startswith(HOME)):
        return None
    try:
        kg, n, won = float(t["unit_qty"]), float(t["qty"]), float(t["scsbd_prc"])
    except (KeyError, TypeError, ValueError):
        return None
    if t.get("unit_nm") != "kg" or kg < FRUIT[item][1] or n <= 0 or won <= 0:
        return None
    corp = re.sub(r"㈜|\(주\)|주식회사", "", tidy(t.get("corp_nm"))).strip()
    return [item, kind, name, tidy(t.get("scsbd_dt")) or day, number(kg), number(n), number(won), place(where), tidy(t.get("sz_nm")), tidy(t.get("grd_nm")), corp, tidy(t.get("pkg_nm"))]


def ask(key, code, day, page):
    """(전체 건수, 거래 목록). 응답이 이상하면 까닭의 이름만 담아 멈춘다. 주소에 키가 있으므로 주소와 본문은 적지 않는다"""
    q = {"returnType": "json", "pageNo": page, "numOfRows": 1000, "cond[trd_clcln_ymd::EQ]": day, "cond[whsl_mrkt_cd::EQ]": code, "cond[gds_lclsf_cd::EQ]": "06"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q) + "&serviceKey=" + key, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            b = json.loads(r.read().decode("utf-8"))["response"]["body"]
        got = b.get("items") or {}
        got = got.get("item", []) if isinstance(got, dict) else got
        return int(b.get("totalCount") or 0), got if isinstance(got, list) else [got]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}") from None
    except Exception as e:
        raise RuntimeError(type(e).__name__) from None


def fetch(key, code, day, until):
    out, seen, page = [], 0, 1
    while True:
        for turn in range(6):
            if time.time() > until:
                raise RuntimeError("시간이 모자람")
            try:
                total, got = ask(key, code, day, page)
                break
            except RuntimeError as e:
                why = e
                time.sleep(1 + turn * 2)
        else:
            raise why
        seen += len(got)
        out += [r for r in (row(t, day) for t in got) if r]
        if not got or seen >= total or page >= 30:
            return out
        page += 1


def split(v):
    """[(10kg 값, 무게)]를 비싼 순서로 세워 무게를 CUT으로 나눈 평균 가격 셋. 경계에 걸친 거래는 무게를 나눠 넣는다"""
    whole, out, lo = sum(w for _, w in v), [], 0.0
    v = sorted(v, reverse=True)
    for c in CUT:
        hi, at, money, weight = lo + c / sum(CUT) * whole, 0.0, 0.0, 0.0
        for won, w in v:
            take = max(0.0, min(at + w, hi) - max(at, lo))
            money, weight, at = money + won * take, weight + take, at + w
        out.append(round(money / weight) if weight else 0)
        lo = hi
    return out


def box(l, unit):
    """이 시장의 가격을 낼 상자 무게. unit은 그 과일의 기준 상자"""
    by = {}
    for r in l:
        by[round(r[4], 1)] = by.get(round(r[4], 1), 0) + r[4] * r[5]
    return unit if by.get(unit, 0) >= MAIN * sum(by.values()) else max(by, key=lambda k: (by[k], k))


def price(l, kg):
    """무게가 kg인 상자의 거래로만 낸 10kg 값 [고가, 중가, 저가, 거래 수]. 그런 거래가 없으면 None"""
    v = [(r[6] * 10 / r[4], r[5] * r[4]) for r in l if round(r[4], 1) == kg]
    return split(v) + [len(v)] if v else None


def units(items):
    """품목마다 기준 상자 무게. 사과는 20kg으로 보여주지만 안동 밖에서는 10kg 상자로 판다"""
    return {i["id"]: 10 if i["id"] == "01" else i["u"] for i in items}


def group(rows):
    """{시장: 거래 목록} -> {(품목, 품종): {시장: 거래 목록}}"""
    by = {}
    for m, l in rows.items():
        for r in l:
            by.setdefault((r[0], r[1]), {}).setdefault(m, []).append(r)
    return by


def gather(by, x):
    """품종 x의 {시장: 거래 목록}"""
    want, l = picks(x["k"]), {}
    for (i, k), ms in by.items():
        if i == x["i"] and (want is None or k in want):
            for m, v in ms.items():
                l.setdefault(m, []).extend(v)
    return l


def picks(k):
    """품종 이름표가 가리키는 품종 코드들. None이면 그 품목 전부"""
    return {"all": ("03", "40"), "fj": ("03",), "my": ("40",)}.get(k) or (None if k.endswith("-all") else (k.split("-")[1],))


def some(l):
    """늦은 거래부터, 하루에 KEEP건씩만"""
    out, n = [], {}
    for r in sorted(l, key=lambda r: r[3], reverse=True):
        d = r[3][:10]
        n[d] = n.get(d, 0) + 1
        if n[d] <= KEEP:
            out.append(r)
    return out


def daily(kinds, rows, days, before, unit):
    """하루별 가격 {품목: {품종: {날짜: {시장: [고가, 중가, 저가, 거래 수]}}}}. 날짜는 낙찰된 날이다. before는 지난번 것으로, 이번에 거래를 갖고 있지 않은 날만 이어 쓴다"""
    by, have = group(rows), {d for l in rows.values() for r in l if days[0] <= (d := r[3][:10]) <= days[-1]}
    out = {}
    for x in kinds:
        new = {}
        for m, l in gather(by, x).items():
            kg, each = box(l, unit[x["i"]]), {}
            for r in l:
                if r[3][:10] in have:
                    each.setdefault(r[3][:10], []).append(r)
            for d, v in each.items():
                if p := price(v, kg):
                    new.setdefault(d, {})[m] = p
        old = before.get(x["i"], {}).get(x["k"], {})
        now = {d: v for d, v in old.items() if days[0] <= d <= days[-1] and d not in have} | {d: {m: v[m] for m in CODE if m in v} for d, v in new.items()}
        out.setdefault(x["i"], {})[x["k"]] = dict(sorted(now.items()))
    return out


def before(v, d):
    """오르내림(▲▼)에 쓸 값 {시장: 직전 거래일의 중가}. 계산기의 시세와 같이, 두 날 모두 거래가 LOW건은 돼야 넣는다"""
    out = {}
    for m, x in v[d].items():
        past = [e for e in sorted(v) if e < d and m in v[e]]
        if past and x[3] >= LOW and v[past[-1]][m][3] >= LOW:
            out[m] = v[past[-1]][m][1]
    return out


def latest(v, today=""):
    """하루별 가격 {날짜: {시장: 값}}에서 위젯에 보여줄 가장 최근 날. 아직 들어오는 중인 오늘은 거래가 평소의 PART만큼 쌓일 때까지 건너뛴다"""
    size = {d: sum(x[3] for x in m.values()) for d, m in v.items()}
    for d in sorted(size, reverse=True):
        past = sorted([size[x] for x in sorted(size) if x < d][-7:])
        if not past or size[d] >= (DONE if d < today else PART) * past[len(past) // 2]:
            return d


def build(old, deals, rows, first, lost, wide=None):
    """지난 가격(old, deals)에 새 거래를 얹는다. rows는 {시장: 거래 목록}, first는 첫날, lost는 다 받지 못한 시장들, wide는 상자 무게를 고를 때 볼 더 긴 기간의 거래"""
    by, unit = group(rows), units(old["items"])
    far = group(wide) if wide else by
    names = {r[0] + r[1]: r[2] for l in rows.values() for r in l}
    count = lambda item, kinds=None: sum(len(l) for (i, k), ms in by.items() if i == item and (kinds is None or k in kinds) for l in ms.values())
    kinds = [dict(k) for k in old["kinds"]]
    have = {k["k"] for k in kinds}
    for code, n in names.items():  # 새로 나온 품종
        item, k = code[:2], code[2:]
        t = re.sub(r"\s*\(.*?\)", "", n).strip()
        t = NAME.get(t, t)
        if (not re.fullmatch(r"[가-힣A-Za-z0-9 .·-]+", t) or f"{item}-{k}" in have or k in ("99", "00") or "일반" in n or t == FRUIT[item][0] or item == "01" and k in ("03", "40")
                or not any(x["i"] == item for x in kinds) or any(x["i"] == item and x["n"] == t for x in kinds)):
            continue
        if count(item, (k,)) >= max(ENOUGH, SMALL * count(item)):
            kinds.append({"k": f"{item}-{k}", "i": item, "n": t, "w": "", "m": {}})
    fresh = 0
    for x in kinds:
        l = gather(by, x)
        if sum(map(len, l.values())) < ENOUGH or len(l) < 2:
            continue
        before, sold = x["m"], deals.setdefault(x["i"], {}).get(x["k"], {})
        # 계산기가 안동의 사과 가격을 정산서 견주기에 늘 쓰므로 안동은 비우지 않는다. 다 받지 못한 시장도 지난 값을 둔다
        stay = [m for m in before if m not in l and (m in lost or m == "an" and x["k"] == "all")]
        f = gather(far, x)
        now = {m: price(l[m], box(f.get(m, l[m]), unit[x["i"]])) for m in CODE if m in l}
        x["m"] = {m: v for m, v in now.items() if v} | {m: before[m] for m in stay}
        x["w"] = first
        deals[x["i"]][x["k"]] = {m: [[r[3][5:], *r[4:]] for r in some(l[m])] for m in CODE if m in l} | {m: sold[m] for m in stay if m in sold}
        fresh += 1
    # 지금 나오는 품종부터, 많이 거래된 순서로. 전체(사과는 후지와 미얀마)는 늘 맨 앞
    lead = {"all": 0, "fj": 1, "my": 2}
    order = [i["id"] for i in old["items"]]
    kinds.sort(key=lambda x: (order.index(x["i"]), lead.get(x["k"], 0 if x["k"].endswith("-all") else 3), x["w"] != first, -sum(v[3] for v in x["m"].values())))
    return {"items": old["items"], "kinds": kinds}, fresh


def main():
    key = urllib.parse.quote(urllib.parse.unquote(os.environ.get("DATA_GO_KR_KEY", "").strip()), safe="")
    if not key:
        sys.exit("인증키가 없습니다. 이 저장소의 Settings > Secrets and variables > Actions에 DATA_GO_KR_KEY를 넣어 주세요.")
    now, began = datetime.datetime.now(KST), time.time()
    end = datetime.date.fromisoformat(os.environ["END"]) if os.environ.get("END") else now.date() - datetime.timedelta(days=1)
    days = [(end - datetime.timedelta(days=n)).isoformat() for n in range(WEEK - 1, -1, -1)]
    span = [(end + datetime.timedelta(days=1 - n)).isoformat() for n in range(SHOW - 1, -1, -1)]  # 끝 날의 다음 날(보통 오늘)까지
    for d in os.listdir("raw") if os.path.isdir("raw") else []:
        if d < span[0]:
            shutil.rmtree("raw/" + d)
    again = (now.date() - datetime.timedelta(days=AGAIN)).isoformat()
    path = lambda d, m: f"raw/{d}/{CODE[m]}.json"
    jobs = [(d, m) for d in reversed(span) for m in CODE if d >= again or not os.path.exists(path(d, m))]

    def one(job):
        d, m = job
        try:
            got = fetch(key, CODE[m], d, began + LIMIT)
        except RuntimeError as e:
            print(f"못 받음 {d} {m}: {e}")
            return
        os.makedirs(f"raw/{d}", exist_ok=True)
        with open(path(d, m), "w", encoding="utf-8") as f:
            json.dump(got, f, ensure_ascii=False, separators=(",", ":"))

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, jobs))
    rows, every, lost, size = {}, {}, set(), dict.fromkeys(span, 0)  # 가격은 최근 WEEK일(오늘 빼고), 하루별 가격은 SHOW일
    for m in CODE:
        rows[m], every[m] = [], []
        for d in span:
            if os.path.exists(path(d, m)):
                got = json.load(open(path(d, m), encoding="utf-8"))
                every[m] += got
                size[d] += len(got)
                if d in days:
                    rows[m] += got
            elif d in days:
                lost.add(m)
    live, total = sum(bool(v) for v in rows.values()), sum(map(len, rows.values()))
    print(f"{days[0]}~{days[-1]}: 시장 {live}곳, 거래 {total:,}건, 다 받지 못한 시장 {sorted(lost) or '없음'}, {time.time() - began:.0f}초")
    if live < FEWEST:
        sys.exit("거래가 있는 시장이 너무 적어 올리지 않습니다. 지난 가격이 그대로 남습니다.")
    src, old = "base", json.load(open("base/prices.json", encoding="utf-8"))
    if old.get("cut") != list(CUT):
        sys.exit("base의 지난 철 가격이 다른 비율로 나눈 것이라 올리지 않습니다. 지난 가격이 그대로 남습니다.")
    if os.path.exists("out/prices.json"):
        last = json.load(open("out/prices.json", encoding="utf-8"))
        if last.get("cut") == list(CUT):  # 나누는 비율이 다른 지난 가격은 잇지 않는다
            src, old = "out", last
    old["items"] = json.load(open("base/prices.json", encoding="utf-8"))["items"]  # 과일 이름, 색, 보여줄 상자 무게(u)는 늘 base의 것을 쓴다
    deals = {i["id"]: json.load(open(f"{src}/deals/{i['id']}.json", encoding="utf-8")) for i in old["items"]}
    new, fresh = build(old, deals, rows, days[0], lost, every)
    # "@"에는 하루별 가격을 넣는다. 예전 앱은 이 칸을 읽지 않는다
    for i, v in daily(new["kinds"], every, span, {i: d.pop("@", {}) for i, d in deals.items()}, units(new["items"])).items():
        deals[i]["@"] = v
    for x in new["kinds"]:  # 위젯은 이 파일만 읽으므로 가장 최근 하루의 가격(t)과 날짜(d)를 함께 넣는다
        v = deals[x["i"]]["@"][x["k"]]
        d = latest(v, now.date().isoformat())
        x.pop("d", None), x.pop("t", None), x.pop("p", None)
        if d:
            x["d"], x["t"], x["p"] = d, v[d], before(v, d)
    print("날마다 거래 수:", " ".join(f"{d[5:]}={n}" for d, n in size.items()))
    os.makedirs("out/deals", exist_ok=True)
    text = json.dumps({"made": now.strftime("%Y-%m-%d %H:%M"), "end": days[-1], "cut": CUT, **new}, ensure_ascii=False, separators=(",", ":"))
    open("out/prices.json", "w", encoding="utf-8").write(text)
    for i, d in deals.items():
        open(f"out/deals/{i}.json", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    line = f"{now:%Y-%m-%d %H:%M},{days[0]},{days[-1]},{live},{total},{fresh},{' '.join(sorted(lost))},{size[span[-2]]},{size[span[-1]]}\n"
    head = "" if os.path.exists("log.csv") else "받은 시각,첫날,끝날,시장 수,거래 수,새 가격 품종 수,다 받지 못한 시장,끝날 거래 수,그다음 날 거래 수\n"
    open("log.csv", "a", encoding="utf-8").write(head + line)
    print(f"품종 {len(new['kinds'])}개 가운데 {fresh}개를 새 가격으로 바꿈")


if __name__ == "__main__":
    main()
