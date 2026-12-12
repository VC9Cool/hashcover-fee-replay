"""Exhaustive toy populations for the sharpness of the integer bounds."""
from itertools import combinations_with_replacement, product
from utxo_bounds import bounds, split_bounds, snapshot, table, retained


def add(cases,key,amounts,t):
    poor = [x for x in amounts if x < t]
    n,s = len(poor),sum(poor)
    a,b,c,d = cases.get(key,(n,n,s,s))
    cases[key] = min(a,n),max(b,n),min(c,s),max(d,s)


def test_basic():
    cases = {}
    for lo in range(3):
        for hi in range(lo,7):
            for n in range(6):
                for values in combinations_with_replacement(range(lo,hi+1),n):
                    for t in range(lo,hi+3):
                        add(cases,((lo,hi,n,sum(values)),t),values,t)
    for (band,t),want in cases.items():
        assert bounds([band],t) == want, (band,t,want)
    return len(cases)


def test_split():
    cases = {}
    for n in range(1,6):
        for source in combinations_with_replacement(range(1,8),n):
            left = [x for x in source if x <= 3]
            A = (1,3,len(left),sum(left))
            B = (4,7,n-len(left),sum(source)-sum(left))
            for keep in product((False,True),repeat=n):
                alive = [x for x,k in zip(source,keep) if k]
                for t in (5,6,7):
                    add(cases,(A,B,len(alive),sum(alive),t),alive,t)
    for key,want in cases.items():
        assert split_bounds(*key) == want, (key,want)
    return len(cases)


if __name__ == "__main__":
    print("Exact extrema checked:",test_basic(),"single bins,",test_split(),"split and retained bins.")
    bands,anchor,dust = snapshot()
    kept,new = retained(bands,anchor)
    rows = list(table(bands,(kept,new,anchor,dust)))
    assert len(rows) == 30
    ordered = sorted(rows,key=lambda r:r[5])
    assert all(all(a[j] <= b[j] for j in range(6,10)) for a,b in zip(ordered,ordered[1:]))
    print("All 30 strict cutoffs, nested intervals and nondecreasing endpoints passed.")
