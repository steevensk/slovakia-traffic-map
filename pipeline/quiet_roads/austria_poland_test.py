"""Test for Austria (hidden squares, hidden states) and Poland (Krakow county). Usage: austria_poland_test.py <work folder> <data folder>"""
from austria_poland_model import *
# ---------------- Austria
AC=A[A.counted&(A.state!='')].copy(); SC=S[S.counted]
w=AC[AC.whole]; print(w.groupby('state').agg(n=('km','size'),km=('km','sum'),calm=('count',lambda c:(c<=3000).mean())))
T=(.95,.97,.98)
p=po(AC)
# pure transfer
o=oof(SC,groups(SC,sq(SC))); q=po(SC); s=pd.Series(score(SC,AC),AC.index)[p.index]
for t in T: rep(p,s>=thr(q,o[q.index].values,t),f'transfer SK+CZ {t}')
jobs=[];key=[]
for name,ex in(('own',None),('own+SKCZ',SC)):
    for seed in range(2):
        g=groups(AC,sq(AC,seed=seed))
        for a,b in GroupKFold(8,shuffle=True,random_state=seed).split(AC,groups=g): jobs.append(delayed(fold)(AC,g,a,b,T,ex)); key.append((name,'squares',seed))
    for st in AC.state.unique():
        m=(AC.state==st).values; jobs.append(delayed(fold)(AC,None,np.where(~m)[0],np.where(m)[0],T,ex)); key.append((name,'state',0))
R=Parallel(-1)(jobs); out={}
for k in dict.fromkeys(key): out[k]=pd.concat([r for r,x in zip(R,key) if x==k]).reindex(p.index)
for k,r in out.items():
    for t in T: rep(p,r[t],f'{k} {t}')
for k in out:
    print(k)
    for st in sorted(p.state.unique()): i=p.state==st; rep(p[i],out[k][.97][i],'  '+st)
# ---------------- Poland
PC=P[P.counted].copy(); SC=S[S.counted]; AC=A[A.counted&(A.state!='')]
T=(.95,.97,.98); p=po(PC); print('KR calm share',(PC[PC.whole]['count']<=3000).mean())
for nm,tr in(('SK+CZ',SC),('SK+CZ+AT',pd.concat([SC,AC]))):
    o=oof(tr,groups(tr,sq(tr))); q=po(tr); s=pd.Series(score(tr,PC),PC.index)[p.index]
    for t in(.95,.97,.98,.99): rep(p,s>=thr(q,o[q.index].values,t),f'transfer {nm} {t}')
jobs=[];key=[]
for name,ex in(('own',None),('own+SKCZ',SC)):
    for seed in range(2):
        g=groups(PC,sq(PC,10000,seed))
        for a,b in GroupKFold(6,shuffle=True,random_state=seed).split(PC,groups=g): jobs.append(delayed(fold)(PC,g,a,b,T,ex,10000)); key.append((name,seed))
R=Parallel(-1)(jobs)
for k in dict.fromkeys(key):
    r=pd.concat([x for x,y in zip(R,key) if y==k]).reindex(p.index)
    for t in T: rep(p,r[t],f'{k} {t}')
