import json,urllib.request,concurrent.futures as cf,math
P=json.load(open('points.json'));B='http://127.0.0.1:5000/route/v1/driving/%f,%f;%f,%f?overview=false&steps=true&geometries=geojson'
def d(a,b):
    r=math.pi/180;h=math.sin((b[1]-a[1])*r/2)**2+math.cos(a[1]*r)*math.cos(b[1]*r)*math.sin((b[0]-a[0])*r/2)**2;return 12742*math.asin(math.sqrt(h))
def route(a,b,names=None):
    j=json.load(urllib.request.urlopen(B%(a[1],a[0],b[1],b[0]),timeout=60))['routes'][0];toll=mot=0
    for s in j['legs'][0]['steps']:
        c=s['geometry']['coordinates'];I=s['intersections'];k=0;cl=I[0].get('classes',[]);marks={tuple(round(z,5) for z in i['location']):i.get('classes',[]) for i in I};T=M=A=0
        for u,v in zip(c,c[1:]):
            cl=marks.get(tuple(round(z,5) for z in u),cl);x=d(u,v);A+=x;T+=x*('toll' in cl);M+=x*('motorway' in cl)
        f=s['distance']/1000/A if A else 0;toll+=T*f;mot+=M*f
        if names is not None and s['distance']>3000:names.append(f"{s.get('ref') or s.get('name')} {s['distance']/1000:.0f}km 유료{T*f:.0f}")
    return j['distance']/1000,toll,mot,j['duration']/60
for n,a,b in [('영천~가락',(35.973,128.939),(37.493,127.111)),('북대구IC~서울TG',(35.9105,128.5900),(37.3625,127.1035)),('영천~안동',(35.973,128.939),(36.585,128.62)),('영천~대구',(35.973,128.939),(35.901,128.54)),('영천~구미',(35.973,128.939),(36.185,128.328)),('청송~가락',(36.436,129.057),(37.493,127.111))]:
    N=[];r=route(a,b,N);print('@@',n,'거리%.1f 유료%.1f 고속%.1f 분%.0f 추정통행료%d'%(*r,900+44.3*r[1]),' / '.join(N))
def one(p):return p[0],[[round(x,1) for x in route(p[1:],t[1:])] for t in P['to']]
with cf.ThreadPoolExecutor(8) as e:R=dict(e.map(one,P['from']))
json.dump({'to':[t[0] for t in P['to']],'from':R},open('road.json','w'),ensure_ascii=False,separators=(',',':'));print('@@ 다 됨',len(R))
