"""Shared by the steps for Austria and Poland (see README.md): clues of all countries, model, threshold, test."""
import pickle,json,sys,numpy as np,pandas as pd,lightgbm as lgb,shapely
from joblib import Parallel,delayed
from shapely.geometry import shape
from pyproj import Transformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import GroupKFold
LIMIT=3000
def load(p):
    s=pickle.load(open(p,'rb')); return s['rows'],s
WORK,DATA=sys.argv[1:3]  # work folder with skcz/, at/ and pl/ (each with clues.pkl), and the map's data folder
S,_s=load(f'{WORK}/skcz/clues.pkl'); A,sa=load(f'{WORK}/at/clues.pkl'); P,sp=load(f'{WORK}/pl/clues.pkl')
for d,k in((S,'SC'),(A,'AT'),(P,'PL')):
    d['cz']=np.where(d.country=='CZ',1.,np.where(d.country=='SK',0.,np.nan)); d['src']=k; d['at']=float(k=='AT'); d['pl']=float(k=='PL')
S['unit']+=10**6; P['unit']+=2*10**6
S.index=np.arange(len(S))+10**6; P.index=np.arange(len(P))+2*10**6
to=Transformer.from_crs(4326,3035,always_xy=True).transform
state={}
for l in open(f'{WORK}/at/border.txt'):
    x=json.loads(l.strip('\x1e\n'));q=x['properties']
    if q.get('admin_level')=='4' and q.get('name'): state[q['name']]=shapely.transform(shape(x['geometry']),to,interleaved=False)
A['state']=''
pt=shapely.points(A.x,A.y)
for n,g in state.items(): shapely.prepare(g); A.loc[shapely.contains(g,pt),'state']=n
BAD=('unit','whole','country','cls','road','count','heavy','uid','counted','x','y','km','src','state','woj')
CL=[c for c in A if c not in BAD]
def sq(d,size=40000,seed=0):
    s=np.random.RandomState(seed).rand(2)*size
    return (((d.x+s[0])//size)*100000+(d.y+s[1])//size).astype(int).values
def sure(tr,rows,fast=False):
    X,B,y=tr[CL].astype(float),rows[CL].astype(float),(tr['count']<=LIMIT).astype(int)
    b=[lgb.LGBMClassifier(n_estimators=250,learning_rate=.03,num_leaves=12,min_child_samples=25,subsample=.7,subsample_freq=1,colsample_bytree=.4,reg_lambda=5,verbose=-1,n_jobs=1,random_state=s).fit(X,y).predict_proba(B)[:,1] for s in(0,1)]
    m=X.median().fillna(0); t=ExtraTreesClassifier(300,min_samples_leaf=4,max_features=.4,n_jobs=1,random_state=0).fit(X.fillna(m),y).predict_proba(B.fillna(m))[:,1]
    return (np.mean(b,0)+t)/2
def score(tr,rows):
    p=pd.Series(sure(tr[tr.whole],rows),rows.index); w=p[rows.whole.values].groupby(rows.unit[rows.whole.values]).first()
    return np.minimum(p.values,rows.unit.map(w).values)
def po(d): return d[~d.whole|~d.unit.isin(d.unit[~d.whole])]
def thr(p,s,target):
    o=np.argsort(-s);ok=(p['count'].values<=LIMIT)[o];km=p.km.values[o]
    a=np.cumsum(ok*km)/np.cumsum(km);f=~pd.Series(p.unit.values[o]).duplicated().values
    r=np.cumsum(ok&f)/np.cumsum(f);g=np.where((np.minimum(a,r)>=target)&(np.cumsum(f)>=40))[0]
    return s[o][g[-1]] if len(g) else 2.
def groups(d,g): return d.unit.map(dict(zip(d.unit[d.whole],g[d.whole.values]))).values
def oof(rows,g,extra=None,n=5):
    s=pd.Series(0.,rows.index)
    n=min(n,len(set(g)))
    for a,b in GroupKFold(n).split(rows,groups=g):
        tr=rows.iloc[a]; tr=pd.concat([tr,extra]) if extra is not None else tr
        s.iloc[b]=score(tr,rows.iloc[b])
    return s
def fold(rows,g,a,b,targets,extra=None,size=40000):
    tr,te=rows.iloc[a],rows.iloc[b]; full=pd.concat([tr,extra]) if extra is not None else tr
    s=pd.Series(score(full,te),te.index); p=po(te); q=po(tr); o=oof(tr,groups(tr,sq(tr,size)),extra)[q.index].values
    return pd.DataFrame({t:s[p.index]>=thr(q,o,t) for t in targets}|{'s':s[p.index]},index=p.index)
def rep(p,m,lab):
    ok=p['count']<=LIMIT
    if not m.sum(): return print(lab,'none marked')
    print(f"{lab:34s} marked {p.km[m].sum()/p.km.sum():.0%} of {p.km.sum():.0f} km (calm {p.km[ok].sum()/p.km.sum():.0%}); right {p.km[m&ok].sum()/p.km[m].sum():.1%} km, {ok[m].groupby(p.unit[m]).min().mean():.1%} of {p.unit[m].nunique()} roads; >5000 {p.km[m&(p['count']>5000)].sum()/p.km[m].sum():.1%}")
