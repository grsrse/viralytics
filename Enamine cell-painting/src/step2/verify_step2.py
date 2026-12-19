from pathlib import Path
import csv, statistics as st, itertools, math
root=Path(__file__).resolve().parent
out=root/'step2_local'
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
rows=read(next((root/'private').glob('*4T1*.csv')))
audit=read(out/'audit.csv')
cols=list(rows[0])[5:-1]
assert [a['feature'] for a in audit]==cols
X={j:[float(r[j]) for r in rows] for j in cols}
eligible=[]
for a in audit:
    j=a['feature']
    c=[float(r[j]) for r in rows if r['Row']=='B']
    cv=st.stdev(c)/st.mean(c)
    assert math.isclose(100*cv,float(a['cv_pct']),rel_tol=1e-10)
    if len(set(X[j]))==1: assert a['decision']=='variance'
    elif cv<.001: assert a['decision']=='cv'
    else: eligible.append(j)
    if .001<=cv<.001*math.sqrt(4/3):print('SD-sensitive',j,cv*100)
edges={}
for i,j in itertools.combinations(eligible,2):
    r=st.correlation(X[i],X[j])
    if abs(r)>.95: edges[i,j]=r
E=read(out/'pairs.csv')
assert len(E)==len(edges) and all(math.isclose(edges[e['a'],e['b']],float(e['r']),abs_tol=1e-12) for e in E)
drop={}
for i in eligible:
    if i not in drop:
        for x,j in edges:
            if x==i: drop.setdefault(j,i)
for a in audit:
    j=a['feature']
    if j in drop:
        assert a['decision']=='correlation' and a['representative']==drop[j] and math.isclose(float(a['r']),edges[drop[j],j],abs_tol=1e-12)
    elif j in eligible: assert a['decision']=='keep'
S=read(out/'selected.csv')
assert len(S)==len(rows)==52 and list(S[0])[6:]==[j for j in eligible if j not in drop]
assert all(math.isclose(float(s[j]),float(r[j]),rel_tol=1e-12) for s,r in zip(S,rows) for j in list(s)[6:])
print('PASS',len(cols),len(eligible),len(edges),len(drop),len(S[0])-6)
