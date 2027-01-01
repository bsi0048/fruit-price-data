import json,os,time,urllib.parse
from concurrent.futures import ThreadPoolExecutor
import update as u
key=urllib.parse.quote(urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip()),safe="")
def one(j):
    d,m=j
    for _ in range(3):
        try:return d,m,u.fetch(key,u.CODE[m],d,time.time()+150)
        except Exception as e:x=str(e);time.sleep(3)
    print("못 받음",d,m,x);return d,m,None
with ThreadPoolExecutor(6) as p:got=list(p.map(one,[(d,m) for d in("2026-12-31","2026-12-30") for m in u.CODE]))
f=lambda l:[r for r in l if r[0]=="01" and r[1]=="03"]
for d in("2026-12-31","2026-12-30"):
    A=[];B=[]
    for dd,m,n in got:
        if dd!=d or n is None:continue
        p=f"raw/{d}/{u.CODE[m]}.json";o=json.load(open(p)) if os.path.exists(p) else []
        if len(o)!=len(n) or len(f(o))!=len(f(n)):print("@@",d,m,"과일 전체",len(o),"->",len(n),"후지",len(f(o)),"->",len(f(n)))
        A+=f(o);B+=f(n)
    for t,l in(("전에 받은 것",A),("지금 받은 것",B)):
        k=sum(r[4]*r[5] for r in l);print("@@",d,t,"후지",len(l),"건",round(k/1000,1),"톤",[round(x/10) for x in u.price(l)[:3]],"평균",round(sum(r[5]*r[6] for r in l)/k),"대구 산지",sorted({r[7] for r in l if r[7].startswith("대구")}))
