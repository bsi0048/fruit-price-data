import urllib.error,json,urllib.request,concurrent.futures as cf,math
P=json.load(open('points.json'));B='http://127.0.0.1:5000/route/v1/driving/%f,%f;%f,%f?overview=false&steps=true&geometries=geojson'
def d(a,b):
    r=math.pi/180;h=math.sin((b[1]-a[1])*r/2)**2+math.cos(a[1]*r)*math.cos(b[1]*r)*math.sin((b[0]-a[0])*r/2)**2;return 12742*math.asin(math.sqrt(h))
def one_way(j,names):
    toll=m301=0
    for s in j['legs'][0]['steps']:
        c=s['geometry']['coordinates'];I=s['intersections'];cl=I[0].get('classes',[]);marks={tuple(round(z,5) for z in i['location']):i.get('classes',[]) for i in I};T=A=0
        for u,v in zip(c,c[1:]):
            cl=marks.get(tuple(round(z,5) for z in u),cl);x=d(u,v);A+=x;T+=x*('toll' in cl)
        t=T*s['distance']/1000/A if A else 0;toll+=t
        if '301' in (s.get('ref') or '').split('; '):m301+=t
        if s['distance']>3000:names.append(f"{s.get('ref') or s.get('name')} {s['distance']/1000:.0f}km 유료{t:.0f}")
    # 1종 차: 기본 900원 + 1km 44.3원. 상주영천고속도로(301)는 94km에 6,700원이라 1km 71원
    w=900+44.3*(toll-m301)+71*m301 if toll>1 else 0
    return j['distance']/1000,round(w/100)*100,toll,j['duration']/60
def route(a,b,names=None):
    L=[]
    for q in ('&alternatives=3','&exclude=toll'):
        try:
            for j in json.load(urllib.request.urlopen(B%(a[1],a[0],b[1],b[0])+q,timeout=60))['routes']:
                N=[];L.append((*one_way(j,N),N))
        except urllib.error.HTTPError as e:
            if e.code!=400:raise
    # 가장 빠른 길보다 10분 안쪽으로 늦는 길 가운데, 기름값(1km 225원), 운전 시간(1분 178원), 통행료를 더해 가장 덜 드는 길
    fast=min(r[3] for r in L);L=[r for r in L if r[3]<=fast+10]
    r=min(L,key=lambda r:r[0]*225+r[3]*178+r[1])
    if names is not None:names+=r[4]
    return r[:4]
for n,a,b in [('영천~가락',(35.973,128.939),(37.493,127.111)),('북대구IC~서울TG',(35.9105,128.5900),(37.3625,127.1035)),('영천~안동',(35.973,128.939),(36.585,128.62)),('안동~가락',(36.568,128.73),(37.493,127.111)),('영천~대구',(35.973,128.939),(35.901,128.54)),('영천~구미',(35.973,128.939),(36.185,128.328)),('예천보문~안동',(36.62,128.57),(36.585,128.62)),('청송~가락',(36.436,129.057),(37.493,127.111))]:
    N=[];r=route(a,b,N);print('@@',n,'거리%.1f 통행료%d 유료%.1f 분%.0f'%r,' / '.join(N))
def one(p):return p[0],[[round(x,1) for x in route(p[1:],t[1:])] for t in P['to']]
with cf.ProcessPoolExecutor(5) as e:R=dict(e.map(one,P['from']))
json.dump({'to':[t[0] for t in P['to']],'from':R},open('road.json','w'),ensure_ascii=False,separators=(',',':'));print('@@ 다 됨',len(R))
