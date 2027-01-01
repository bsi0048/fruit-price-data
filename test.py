"""키 없이 가격 계산이 맞는지 본다: python3 test.py"""
import copy, json
import update as u

assert u.split([(100, 20), (50, 60), (1, 20)]) == [100, 50, 1] and u.split([(1, 50), (100, 50)]) == [100, 50, 1] and u.split([(7, 3)]) == [7, 7, 7]
assert u.split([(100, 10), (90, 20), (50, 40), (1, 30)]) == [100, 63, 1], "경계에 걸친 줄은 아래 칸에"
g = lambda day, kg, n, won, place, grade: ["03", "36", "샤인마스캇", day, kg, n, won, place, "", grade, "법인", ""]
l = [g("2027-01-05 08:00", 2, 5, 20000, "경북 상주", "특"), g("2027-01-05 09:00", 4, 5, 20000, "경북 상주", "특"), g("2027-01-05", 2, 35, 8000, "경북 상주", "상"), g("2027-01-05", 2, 50, 2000, "경북 김천", "상")]
assert u.price(l) == [66667, 40000, 10000, 4], "같은 법인, 산지, 등급은 상자 무게가 달라도 한 줄로 묶음"
assert u.place("경상북도 영천시 화남면") == "경북 영천" and u.place("") == "" and u.place("제주특별자치도 서귀포시") == "제주 서귀포"
raw = dict(gds_mclsf_cd="01", gds_sclsf_cd="03", gds_sclsf_nm="후지", unit_qty="10", unit_nm="kg", qty="2", scsbd_prc="50000", plor_nm="경상북도 안동시", corp_nm="㈜대구", sz_nm=".")
assert u.row(raw, "2026-12-31") == ["01", "03", "후지", "2026-12-31", 10, 2, 50000, "경북 안동", "", "", "대구", ""]
assert not u.row({**raw, "plor_nm": "미국"}, "") and not u.row({**raw, "unit_qty": "1"}, "") and not u.row({**raw, "scsbd_prc": "0"}, "") and not u.row({**raw, "gds_sclsf_nm": "후지(수입)"}, "")

old = json.load(open("base/prices.json", encoding="utf-8"))
deals = {i["id"]: json.load(open(f"base/deals/{i['id']}.json", encoding="utf-8")) for i in old["items"]}
kind = lambda d, k: next(x for x in d["kinds"] if x["k"] == k)
r = lambda k, name, won, t="2027-01-05": ["01", k, name, t, 10, 1, won, "", "", "", "", ""]
rows = {m: [] for m in u.CODE}
rows["ga"] = [r("03", "후지", 50000)] * 60 + [r("40", "미얀마", 30000, "2027-01-06")] * 60
rows["db"] = [r("03", "후지", 40000)] * 60 + [r("77", "새품종", 20000)] * 150 + [r("88", "드문품종", 20000)] * 20
new, fresh = u.build(copy.deepcopy(old), copy.deepcopy(deals), rows, "2027-01-01", {"gs"})
a = kind(new, "all")
assert a["w"] == "2027-01-01" and a["m"]["db"] == [40000, 40000, 40000, 60] and a["m"]["ga"][3] == 120 and a["m"]["ga"][0] == 50000
assert a["m"]["gs"] == kind(old, "all")["m"]["gs"], "다 받지 못한 시장은 지난 값"
assert a["m"]["an"] == kind(old, "all")["m"]["an"], "사과의 안동은 비우지 않음"
assert "gu" not in a["m"], "거래가 없는 시장은 뺌"
assert kind(new, "my") == kind(old, "my"), "거래가 모자란 품종은 지난 가격 그대로"
assert "77" in "".join(x["k"] for x in new["kinds"] if x["i"] == "01") and not any(x["n"] == "드문품종" for x in new["kinds"])
assert [x["k"] for x in new["kinds"]][:3] == ["all", "fj", "my"] and kind(new, "02-all") == kind(old, "02-all")
d = copy.deepcopy(deals); u.build(copy.deepcopy(old), d, rows, "2027-01-01", set())
assert len(d["01"]["all"]["ga"]) == 2 * u.KEEP and d["01"]["all"]["ga"][0][0] == "01-06" and d["02"] == deals["02"]
same, none = u.build(copy.deepcopy(old), copy.deepcopy(deals), {m: [] for m in u.CODE}, "2027-01-01", set())
assert none == 0 and {x["k"]: x for x in same["kinds"]} == {x["k"]: x for x in old["kinds"]}
days = ["2027-01-04", "2027-01-05", "2027-01-06"]
v = u.daily(new["kinds"], rows, days, {"01": {"all": {"2027-01-03": {"ga": [1]}, "2027-01-04": {"ga": [2]}, "2027-01-05": {"ga": [3]}}}})["01"]
assert v["all"]["2027-01-05"] == {"db": [40000, 40000, 40000, 60], "ga": [50000, 50000, 50000, 60]}
assert v["all"]["2027-01-04"] == {"ga": [2]} and "2027-01-03" not in v["all"], "거래가 없는 날은 지난번 것을 쓰고, 오래된 날은 버림"
assert list(v["my"]) == ["2027-01-06"] and v["my"]["2027-01-06"]["ga"][3] == 60
n = lambda k: {"ga": [1, 1, 1, k]}
assert u.latest({"01-04": n(100), "01-05": n(90), "01-06": n(10)}) == "01-05", "막 들어오기 시작한 날은 건너뜀"
assert u.latest({"01-04": n(100), "01-05": n(90), "01-06": n(35)}, "01-07") == "01-06" and u.latest({"01-04": n(100), "01-05": n(90), "01-06": n(35)}, "01-06") == "01-05", "끝난 날은 거래가 적어도 보여주고, 오늘은 기다림"
assert u.latest({"01-04": n(100), "01-05": n(90), "01-06": n(10)}, "01-07") == "01-05", "끝난 날도 거래가 거의 없으면 건너뜀"
assert u.latest({"01-04": n(100), "01-05": n(90), "01-06": n(50)}) == "01-06" and u.latest({"01-04": n(1)}) == "01-04" and u.latest({}) is None
p = lambda k, w: [9, w, 1, k]
assert u.before({"01-04": {"ga": p(50, 100), "db": p(50, 7)}, "01-05": {"ga": p(19, 200), "db": p(50, 8)}, "01-06": {"ga": p(30, 300), "db": p(20, 9), "an": p(40, 5)}}, "01-06") == {"db": 8}, "직전 거래일에 거래가 적으면 비교하지 않음"
assert u.before({"01-04": {"ga": p(50, 100)}, "01-05": {"db": p(50, 7)}, "01-06": {"ga": p(30, 300)}}, "01-06") == {"ga": 100}, "그 시장이 쉰 날은 건너뜀"

import os, tempfile, time, past
with tempfile.TemporaryDirectory() as t:  # 옛날 가격 모으기
    o = t + "/past"
    past.keep({"01": {"fj": {"2026-01-31": {"ga": [1, 1, 1, 1]}, "2026-02-01": {"ga": [2, 2, 2, 2]}}}}, o)
    past.keep({"01": {"fj": {"2026-02-01": {"ga": [3, 3, 3, 3]}}, "my": {"2026-02-02": {"db": [4, 4, 4, 4]}}}}, o)
    assert past.read(o + "/list.json", 0)["days"] == ["2026-01-31", "2026-02-01", "2026-02-02"]
    assert past.read(o + "/2026-02/01.json", 0) == {"fj": {"2026-02-01": {"ga": [3, 3, 3, 3]}}, "my": {"2026-02-02": {"db": [4, 4, 4, 4]}}}
    asked = []
    def fake(key, code, day, page):  # 금요일에 팔린 것이 토요일 자료에 섞여 들어온다
        asked.append((day, code))
        if day == "2026-01-04":
            return 0, []
        w = lambda when, won: {**raw, "scsbd_dt": when + " 09:00:00", "scsbd_prc": won}
        return (2, [w("2026-01-02", "50000"), w("2026-01-03", "70000")]) if day == "2026-01-03" else (1, [w(day, "50000")])
    real, u.ask = u.ask, fake
    g = past.Getter("", t + "/old", 999, time.time() + 60)
    assert not g.run(past.span("2026-01-01", "2026-01-06")) and g.n == 5 * 32 + 3 and len(asked) == g.n, "쉬는 일요일은 큰 시장만 물음"
    v = past.day(old["kinds"], "2026-01-02", past.loader(t + "/old"))["01"]
    assert v["fj"]["2026-01-02"]["ga"] == [50000, 50000, 50000, 2] and v["all"] and "my" not in v, "늦게 정산된 거래도 낙찰한 날에 넣음"
    assert not past.Getter("", t + "/old", 999, time.time() + 60).run(past.span("2026-01-01", "2026-01-06")) and len(asked) == g.n, "받은 것은 다시 받지 않음"
    g = past.Getter("", t + "/old2", 40, time.time() + 60)
    assert g.run(["2026-01-01", "2026-01-02"]) == ["2026-01-02"] and g.n == 40, "정한 호출 수에서 멈춤"
    assert past.Getter("", t + "/old2", 40, time.time() + 60).run(["2026-01-02"]) and len(asked) == 163 + 40, "다시 돌려도 이어서 셈"
    past.write(o + "/list.json", {"days": ["2026-02-01"], "next": "2026-01-02"})
    past.more("", old["kinds"], "2027-01-02", t + "/more", o); n = len(asked)
    l = past.read(o + "/list.json", 0)
    assert l == {"days": ["2026-01-02", "2026-02-01"], "next": "2026-01-03", "on": "2027-01-02"}
    past.more("", old["kinds"], "2027-01-02", t + "/more", o)
    assert len(asked) == n, "작년 것은 하루에 한 번만"
    past.more("", old["kinds"], "2027-01-03", t + "/more", o)
    assert len(asked) == n + 32 and past.read(o + "/list.json", 0)["next"] == "2026-01-04", "다음 날은 하루치만 더 받음"
    u.ask = real
print("계산 시험 통과")
