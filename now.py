import json,os,time,urllib.parse,collections
from concurrent.futures import ThreadPoolExecutor
import update as u
key=urllib.parse.quote(urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip()),safe="")
def one(j):
    d,m=j;out=[];p=1
    while True:
        for k in range(5):
            try:n,g=u.ask(key,u.CODE[m],d,p);break
            except Exception as e:x=str(e);time.sleep(2)
        else:print("못 받음",d,m,p,x);break
        out+=g
        if not g or len(out)>=n:break
        p+=1
    return d,m,out
with ThreadPoolExecutor(8) as p:got=list(p.map(one,[(d,m) for d in("2026-12-31","2026-12-30") for m in u.CODE]))
for d in("2026-12-31","2026-12-30"):
    A=[(m,t) for dd,m,l in got if dd==d for t in l if t.get("gds_mclsf_cd")=="01" and t.get("gds_sclsf_cd")=="03"]
    w=lambda l:sum(float(t["qty"])*float(t["unit_qty"]) for _,t in l)
    s=lambda l:sum(float(t["qty"])*float(t["scsbd_prc"]) for _,t in l)
    def show(n,l):
        if l:print("@@",d,n,len(l),"건",round(w(l)/1000,1),"톤 평균",round(s(l)/w(l)) if w(l) else None)
    show("모두",A);X=[x for x in A if not u.row(x[1],d)];show("뺀 것",X);show("쓰는 것",[x for x in A if u.row(x[1],d)])
    for m,t in X[:25]:print("@@   뺀 거래",m,{k:t.get(k) for k in("gds_sclsf_nm","unit_qty","unit_nm","qty","scsbd_prc","plor_nm","grd_nm","corp_nm")})
    for key_ in("trd_se","unit_nm","spm_no"):
        pass
    print("@@ 칸",sorted(A[0][1]))
    for k in A[0][1]:
        c=collections.Counter(str(t.get(k)) for _,t in A)
        if 1<len(c)<9:
            for v in c:show(f"{k}={v}",[x for x in A if str(x[1].get(k))==v])
    for m in u.CODE:show("시장 "+m,[x for x in A if x[0]==m])
    for v in("대구","경상북도 청송"):show(v,[x for x in A if str(x[1].get("plor_nm")).startswith(v)])
    print("@@ 대구 산지",[(m,t["plor_nm"],t["corp_nm"],t["qty"],t["scsbd_prc"]) for m,t in A if str(t.get("plor_nm")).startswith("대구")][:12])
