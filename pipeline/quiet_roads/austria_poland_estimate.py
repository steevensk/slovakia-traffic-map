"""Marks for Austria or Poland. Usage: austria_poland_estimate.py <work folder> <data folder> at|pl <output .geojson>"""
from austria_poland_model import *

SC=S[S.counted]; AC=A[A.counted&(A.state!='')];
which=sys.argv[3]
def alone(train,un,cal,t,extra=None):
    """cal rows give the threshold"""
    g=groups(cal,sq(cal)); full=pd.concat([cal,extra]) if extra is not None else cal
    o=oof(cal,g,extra); q=po(cal); s=pd.Series(score(full,un),un.index); p=po(un)
    return p,s[p.index],{x:thr(q,o[q.index].values,x) for x in t}
if which=='at':
    U=A[~A.counted&(A.state!='')].copy(); R={'at own+SKCZ':alone(None,U,AC,(.95,.97,.98),SC)}; col='state'
else:
    w=pd.Series('',P.index); pt=shapely.points(P.x,P.y)
    for r in 'malopolskie slaskie podkarpackie opolskie dolnoslaskie'.split():
        for l in open(f'{WORK}/pl/border_{r}.txt'):
            x=json.loads(l.strip('\x1e\n'));n=x['properties'].get('name','')
            if n.startswith('województwo'):
                g=shapely.transform(shape(x['geometry']),to,interleaved=False); shapely.prepare(g)
                if n in('województwo małopolskie','województwo śląskie','województwo podkarpackie','województwo opolskie','województwo dolnośląskie'): w[shapely.contains(g,pt)]=n[12:]
    P['woj']=w; U=P[~P.counted&(P.woj!='')].copy(); col='woj'
    R={}
    tr=pd.concat([SC,AC])
    R['pl from SK+CZ+AT']=alone(None,U,tr,(.95,.97,.98))
for k,(p,s,T) in R.items():
    for t,h in T.items():
        m=s>=h; print(k,t,round(h,3),f'marked {p.km[m].sum():.0f} of {p.km.sum():.0f}')
        a=p.groupby(col).km.sum(); b=p[m].groupby(col).km.sum(); print(pd.DataFrame({'uncounted':a.round(),'marked':b.round(),'share':(b/a).round(2)}))

# ---------------- the map file, cleaned up as in estimate.py
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import re,os
w=which; C=w.upper(); off=0 if w=='at' else 2*10**6
sv=pickle.load(open(f'{WORK}/{w}/clues.pkl','rb')); PIE=sv['pieces']; cov=sv['covered']; G=pickle.load(open(f'{WORK}/{w}/graph.pkl','rb'))
(p,s,T),=R.values()
ref=AC if w=='at' else pd.concat([SC,AC])
L=[c for c in CL if c not in('cz','at','pl','lanes','width','limit','asphalt')]
al=pd.concat([ref[ref.whole],U[U.whole]]); lab=al.counted.astype(int); pr=pd.Series(0.,al.index)
for a,b in GroupKFold(4).split(al,groups=sq(al)): pr.iloc[b]=lgb.LGBMClassifier(n_estimators=150,learning_rate=.05,num_leaves=15,min_child_samples=40,verbose=-1,n_jobs=2,random_state=0,deterministic=True).fit(al.iloc[a][L].astype(float),lab.iloc[a]).predict_proba(al.iloc[b][L].astype(float))[:,1]
rem=(pr[U[U.whole].index]<pr[ref[ref.whole].index].quantile(.02)).groupby(U[U.whole].unit).first()
M=p[s>=T[.98]].copy(); M['remote']=M.unit.map(rem).astype(bool)
D=DATA+'/'; cl=[]
for n in(['poland_traffic_2025'] if w=='pl' else ['austria_'+x for x in('burgenland_traffic_2023','lower_traffic_2025','salzburg_traffic_2025','upper_traffic','west_traffic','noise_roads')]):
    cl+=[shapely.transform(shape(f['geometry']),to,interleaved=False) for f in json.load(open(D+n+'.geojson'))['features']]
tree=shapely.STRtree(cl)
busy=[shapely.LineString(l) for l,v in json.load(open(f'{WORK}/pl/krakow_lines.json')) if v>LIMIT] if w=='pl' else []
bt=shapely.STRtree(busy) if busy else None; busykm=0
roads={}; seen=set()
tags=G['tags']; way=G['way']
def name(e,r):
    if w=='at': return re.sub(r'^(LR?)(\d+)([A-Z]?)$',lambda m:f'{m[1]} {m[2]}{m[3].lower()}',r)
    m=re.search(r'\d{4}[A-Z]',tags[way[e]][1] or ''); return m[0] if m else ''
for r,i in zip(M.itertuples(),M.index):
    for e in PIE[i-off]:
        if e in seen or cov[e]: continue
        l=shapely.LineString(G['xy'][G['nodes'][e]])
        if bt is not None and len(bt.query(l,'dwithin',1)) and l.intersection(shapely.union_all([busy[k].buffer(3) for k in bt.query(l,'dwithin',1)])).length>.5*l.length: busykm+=l.length/1000; seen.add(e); continue
        q=tree.query(l,'dwithin',25)
        if len(q) and l.intersection(shapely.union_all([cl[k].buffer(25) for k in q])).length>.5*l.length: continue
        seen.add(e); roads.setdefault((name(e,r.road),r.remote),[]).append(l)
print('left out by Krakow counts km',round(busykm,1))
loose=[l for v in roads.values() for l in v]; near=shapely.STRtree(loose).query(loose,'dwithin',30)
g=connected_components(coo_matrix((np.ones(near.shape[1]),near),(len(loose),)*2),directed=False)[1]; met=np.bincount(g,[l.length for l in loose]); small={id(l) for l,k in zip(loose,g) if met[k]<500}
back=Transformer.from_crs(3035,4326,always_xy=True).transform; F=[]; tot={}
def add(rd,rm,ls):
    mg=[l for l in shapely.get_parts(shapely.line_merge(shapely.union_all(ls))) if l.length>=30]
    if not mg: return
    tot[rm]=tot.get(rm,0)+sum(l.length for l in mg)/1000
    F.append(dict(type='Feature',properties=dict(c=C,r=rd,**({'m':1} if rm else {})),geometry=dict(type='MultiLineString',coordinates=[[[round(float(x),5),round(float(y),5)] for x,y in zip(*back(*shapely.get_coordinates(shapely.simplify(l,6)).T))] for l in mg])))
for (rd,rm),ls in sorted(roads.items()):
    ls=[l for l in ls if id(l) not in small]
    if not ls: continue
    # state road numbers repeat between states and unnumbered roads have none: one feature per connected group
    n=shapely.STRtree(ls).query(ls,'dwithin',30 if rd=='' else 3000); k=connected_components(coo_matrix((np.ones(n.shape[1]),n),(len(ls),)*2),directed=False)[1]
    if rd=='':  # one road from junction to junction
        for l in shapely.get_parts(shapely.line_merge(shapely.union_all(ls))): add(rd,rm,[l])
    else:
        for x in np.unique(k): add(rd,rm,[l for l,y in zip(ls,k) if y==x])
o=sys.argv[4]
json.dump(dict(type='FeatureCollection',features=F),open(o,'w',encoding='utf8'),separators=(',',':'),ensure_ascii=False)
print({k:round(v) for k,v in tot.items()},round(sum(tot.values())),'features',len(F),'MB',os.path.getsize(o)/1e6,'without number',sum(f['properties']['r']=='' for f in F))
