"""Replacement replay, in WU. All amounts in satoshis. Python 3.10+."""
import csv, os
from collections import Counter
from pathlib import Path
from math import ceil
from decode import dump

os.chdir(Path(__file__).resolve().parent)
N, BLOCKS, B = 161372919, 18, 4_000_000
T = BLOCKS * B // 4
C = N * 485 * BLOCKS / 144  # one reference 271 WU native P2WPKH input + 214 WU framing
LEAVES = {'k1':267, 'P':369, 'H':468, 'D1':769, 'S':5998}


def rows(name):
    with open(name+'.csv') as file:
        yield from list(csv.reader(file))[1:]


shape = [tuple(map(int,row)) for row in rows('shapes')]
single = {(r[0],r[1]) for r in shape if r[2]==1}
flows = [(int(h),int(i),int(p),int(a),int(w)) for h,i,p,k,a,w,fee,pi in rows('turnover')
         if k=='v0' and (int(h),int(i)) in single]
assert len({r[:2] for r in flows}) == len(flows)
assert sum(r[2] for r in shape)==sum(int(n) for _,n in rows('old'))+sum(1 for _ in rows('turnover'))
assert max(r[6]+48*r[11]+(6030 if r[2]==1 else 0) for r in shape)<=400000
print('noncoinbase tx / inputs / old / turns / same block / total old turn IWU')
print(len(shape),sum(r[2] for r in shape),sum(int(n) for _,n in rows('old')),len(flows),
      sum(h==p for h,i,p,a,w in flows),sum(r[-1] for r in flows))
print('input weights',sorted(Counter(r[-1] for r in flows).items()))
dump('turns-by-block.csv','child_block count same_block prior_input_WU',
     [(b,len(s),sum(b==x[2] for x in s),sum(x[4] for x in s))
      for b in range(979747,979765) for s in [[r for r in flows if r[0]==b]]])
fresh = [(int(a),int(n)) for a,n in rows('new-cohort')]
print('new stock',sum(n for a,n in fresh),sum(n*a for a,n in fresh))
cost = []
for m in (0,1):
    for key,l in LEAVES.items():
        iw = l+32*m
        for rate in (10,50,200):
            for basis,wu in [('input',iw),('solo',4*ceil((214+iw)/4))]:
                for name,pop in [('fresh',fresh),('turns',[(r[3],1) for r in flows])]:
                    affected = [(a,n) for a,n in pop if 4*a < rate*wu]
                    cost.append((name,m,key,basis,rate,wu*rate/4,sum(n for a,n in affected),
                                 sum(a*n for a,n in affected)))
dump('exact.csv','cohort depth key basis rate fee_sat count value_sat',cost)

mix = []
for m in (0,1):
    for key,l in LEAVES.items():
        iw = l+32*m
        delta = sum(iw+48-w for h,i,p,a,w in flows)
        for r in (0,.05,.09,.095,.10,.11,.25,1):
            extra = r*delta
            residual = T-extra
            days = C/residual if residual>0 else 'saturated'
            mix.append((m,key,r,round(extra/BLOCKS,3),round(residual/BLOCKS,3),
                        round(days,3) if residual>0 else days,
                        *(round(extra*f/4/BLOCKS,3) for f in (10,50,200))))
        if m==1:
            print('key / extra WU for all turns / max adoption at T')
            print(key,delta,T/delta)
dump('capacity.csv','depth key fraction extra_WU_block residual_WU_block sweep_days sat10_block sat50_block sat200_block',mix)

# 20x: for k selected turns with sum of old input weights A, D_j=k*(I_j+48)-A.
# T-D_ref >= 20*(T-D_S)  iff  k*(20*(I_S+48)-(I_ref+48))-19*A >= 19*T.
# The residual for S must still be strictly positive.
bounds = []
for m in (0,1):
    s = LEAVES['S']+32*m+48
    for key in ('P','H'):
        j = LEAVES[key]+32*m+48
        for order in ('lightest','heaviest'):
            weights = sorted((r[4] for r in flows),reverse=order=='heaviest')
            a = 0
            hits = []
            for k,v in enumerate(weights,1):
                a += v
                rs,rj = T-k*s+a,T-k*j+a
                if rs<=0:
                    break
                if rj>=20*rs:
                    hits.append((k,round(rj/rs,5)))
            bounds.append((m,key,order,*hits[0],*hits[-1],k))
dump('threshold.csv','depth reference old_order first20 ratio last_finite ratio_last first_saturated',bounds)
for r in bounds:
    print(*r)
# Empirical sensitivity. Keep each subset's per-block amount of spare capacity fixed.
cuts = []
for start,end in [(979747,979755),(979756,979764),(979747,979764)]:
    base = (end-start+1)*B//4
    for name,fn in [('all',lambda r:True),('cross_block',lambda r:r[0]!=r[2]),
                    ('input_covers_S_at_200',lambda r:4*r[3]>=6030*200)]:
        sub = [r for r in flows if start<=r[0]<=end and fn(r)]
        ds,dp,dh = [sum(i+48-r[4] for r in sub) for i in (6030,401,500)]
        cuts.append((start,end,name,len(sub),ds,dp,dh,*[round(19*base/(20*ds-d),6) for d in (dp,dh)],
                     round(base/ds,6)))
dump('sensitivity.csv','start end rule turns extra_S extra_P extra_H frac20_P frac20_H saturated_S',cuts)
# Shape controls. Unsplit weights, excluding creator-side changes. 
for name,group in [('fanout',[r for r in shape if r[2]==1 and r[4]>=10]),
                   ('merge',[r for r in shape if r[2]>=10 and r[5]>=0])]:
    print(name,len(group),'tx',sum(r[2] for r in group),'inputs',sum(r[4] for r in group),'kept outputs')
    for key,iw in LEAVES.items():
        new = [r[6]+r[2]*(iw+32)+2-r[7] for r in group]
        print(key,'increment WU',(sum(new)-sum(r[6] for r in group)),'over 400k',sum(t>400000 for t in new))

# Each selected edge has a one-input child. Its old fee follows exactly
# from the observed parent's output minus ALL child outputs, including data.
from fractions import Fraction
fees = {(int(h),int(i)):int(f) for h,i,p,k,a,w,f,pi in rows('turnover')
        if k=='v0' and (int(h),int(i)) in single}
assert min(fees.values())>=0 and len(fees)==len(flows)
child_wu = {r[:2]:r[6] for r in shape if r[2]==1}
print('observed total child fee',sum(fees.values()))
table = []
for key,iw in [('old',None),('P',401),('H',500),('S',6030)]:
    clearing = []
    for h,i,p,a,w in flows:
        vb = (child_wu[h,i] - w + (iw or w) + 3)//4
        clearing.append((Fraction(fees[h,i],vb),vb,fees[h,i],a,w))
    clearing.sort(reverse=True)
    for k in (2949,2950,2953,3099,3100,3101):
        if key=='S':
            print('S fee/vB ceiling rank',k,str(clearing[k-1][0]),float(clearing[k-1][0]))
    if key=='S':
        points = []
        for rate in sorted({x[0] for x in clearing if Fraction(267,1000)<=x[0]<=Fraction(27,100)}|
                           {Fraction(1,10),Fraction(1),Fraction(10),Fraction(50),Fraction(200)}):
            sub = [x for x in clearing if x[0]>=rate]
            left = [T-sum(i+48-x[4] for x in sub) for i in (6030,401,500)]
            points.append((str(rate),round(float(rate),7),len(sub),*left,
                           *[round(j/left[0],5) if left[0]>0 else 'saturated' for j in left[1:]]))
        dump('matched.csv','rate decimal n remaining_S remaining_P remaining_H S_days_over_P S_days_over_H',points)
    for f in (Fraction(1,10),1,10,50,200):
        sub = [x for x in clearing if x[0]>=f]
        table.append((key,str(f),len(sub),sum(x[3] for x in sub),sum(x[2] for x in sub),
                      sum(max(0,ceil(x[1]*f)-x[2]) for x in clearing)))
dump('budget.csv','key rate affordable value_sat paid_fee_sat shortfall_all_sat',table)

# In a chain a child can itself be a switched output's creator. 
parents = {(int(h),int(i)):(int(p),int(pi)) for h,i,p,k,a,w,f,pi in rows('turnover')
           if k=='v0' and (int(h),int(i)) in single}
assert all(k>v for k,v in parents.items()) and flows==sorted(flows)
print('candidate parents also candidates',sum(v in parents for v in parents.values()))
overlap = []
degree = Counter(parents.values())
lo,hi = Fraction(423,1592),Fraction(429,1592)
events = {lo,hi}
must,can = [],[]
for h,i,p,a,w in flows:
    t = (h,i)
    vb = (child_wu[t]-w+6030+3)//4
    cuts = [Fraction(fees[t],vb+12*d) for d in range(degree[t]+1)]
    events.update(x for x in cuts if lo<x<hi)
    if cuts[-1]>=lo:
        must.append(w)
    if cuts[0]>hi:
        can.append(w)
for title,group in [('mandatory at or below low',must),('possible above high',can)]:
    print(title,len(group),[T-sum(i+48-w for w in group) for i in (6030,401,500)])
print('critical events inclusive',len(events))
for f in sorted(events | set(map(Fraction,('1/10','429/1604','1','10','50','200')))):
    for rule in ('edge','reverse'):
        due = Counter()
        chosen = {}
        for h,i,p,a,w in reversed(flows):
            t = (h,i)
            vb = (child_wu[t]-w+6030+3)//4
            extra = 12 if rule=='edge' else due[t]*12
            if fees[t]>=f*(vb+extra):
                chosen[t] = w
                due[parents[t]] += 1
        external = sum(n for t,n in due.items() if t not in chosen)
        left = [T-sum(i+48-w for w in chosen.values()) for i in (6030,401,500)]
        overlap.append((str(f),rule,len(chosen),external,*left,
                        *[round(j/left[0],5) if left[0]>0 else 'saturated' for j in left[1:]]))
dump('overlap.csv','rate rule n outside_parent_edges remaining_S remaining_P remaining_H S_days_over_P S_days_over_H',overlap)
