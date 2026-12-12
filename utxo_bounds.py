"""Offline exact arithmetic on a fixed Bitview snapshot. --fetch replays the public HTTP queries."""
from pathlib import Path
from decimal import Decimal
from datetime import datetime, timezone
from hashlib import sha256
from urllib.request import Request, urlopen
import argparse
import csv
import json

HERE = Path(__file__).resolve().parent
RAW = HERE
HEIGHT = 979764
ANCHOR = 979746
H0HASH = "00000000000000000000ca085512da28b8edf4967f7f7022a67835d6a61d5bf0"
BLOCK = "000000000000000000010fd30cb8bb92620ca8e097114649b5defaeaef8947ed"
BASE = "https://bitview.space/api/"
NAMES = ("0_sats 1_to_10_sats 10_to_100_sats 100_to_1k_sats 1k_to_10k_sats "
         "10k_to_100k_sats 100k_to_1m_sats 1m_to_10m_sats 10m_to_100m_sats "
         "1_to_10_btc 10_to_100_btc 100_to_1k_btc 1k_to_10k_btc 10k_to_100k_btc over_100k_btc").split()
KEYS = ["utxo_count", "amount_0_sats_utxo_count"] + [
    f"amount_{name}_{kind}" for name in NAMES[1:] for kind in ("utxo_count", "supply")
]
URLS = {
    "anchor_bands.json": BASE + "series/bulk?series=" + ",".join(KEYS) + f"&index=height&start={ANCHOR}&limit=1",
    "anchor_hash.txt": BASE + f"block-height/{ANCHOR}",
    "anchor_block.json": "https://blockstream.info/api/block/" + H0HASH,
    "dust.json": "https://data.satoshibench.com/snapshots/dust.json",
    "supply.json": "https://data.satoshibench.com/snapshots/supply.json",
    "bands.json": BASE + "series/bulk?series=" + ",".join(KEYS) + f"&index=height&start={HEIGHT}&limit=1",
    "count.json": BASE + f"series/utxo_count/height/data?start={HEIGHT}&limit=1",
    "hash.txt": BASE + f"block-height/{HEIGHT}",
    "block.json": BASE + "block/" + BLOCK,
    "blockstream.json": "https://blockstream.info/api/block/" + BLOCK,
}
WU = {"secp256k1":267, "P-521":369, "P-521+secp256k1":468,
      "SHRINCS-stateful":769, "SHRINCS-stateless":5998}
RATES = (10, 50, 200)


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf8") as out:
        csv.writer(out, lineterminator="\n").writerows([fields, *rows])


def fetch():
    RAW.mkdir(exist_ok=True)
    entries = []
    existing = {}
    if (RAW/"sources.csv").exists():
        with (RAW/"sources.csv").open(encoding="utf8") as f:
            existing = {row["file"]:row for row in csv.DictReader(f)}
    updates = {}
    for name,url in URLS.items():
        # SatoshiBench rotates these two public files nightly. Keep the archived pair.
        if name in ("dust.json","supply.json") and name in existing:
            entries.append(tuple(existing[name].values()))
            continue
        with urlopen(Request(url, headers={"User-Agent":"UTXO-distribution-research/1.0"}), timeout=25) as f:
            raw = f.read(100001)
            assert len(raw) <= 100000 and f.status == 200
            entries.append((name,url,f.headers["Date"],sha256(raw).hexdigest()))
        if name in ("dust.json","supply.json"):
            assert json.loads(raw)["height"] == ANCHOR, "This source rotates. Use the archived bytes."
        updates[name] = raw
    for name,raw in updates.items():
        (RAW/name).write_bytes(raw)
    write_csv(RAW/"sources.csv", ("file","url","http_date_utc","sha256"), entries)


def load_raw():
    with (RAW/"sources.csv").open(encoding="utf8") as f:
        entries = {row["file"]:row for row in csv.DictReader(f)}
    data = {}
    for name,url in URLS.items():
        raw = (RAW/name).read_bytes()
        assert entries[name]["url"] == url and entries[name]["sha256"] == sha256(raw).hexdigest()
        if name.endswith(".json"):
            data[name] = json.loads(raw, parse_float=Decimal)
        else:
            assert raw.decode().strip() == (H0HASH if name=="anchor_hash.txt" else BLOCK)
    for key in ("block.json","blockstream.json"):
        block = data[key]
        assert (block["height"],block["id"],block["timestamp"]) == (HEIGHT,BLOCK,1797055213)
    return data


def read_bands(cells,height):
    assert len(cells) == len(KEYS)
    values = {}
    for key,cell in zip(KEYS,cells):
        assert (cell["index"],cell["start"],cell["end"],len(cell["data"])) == ("height",height,height+1,1)
        assert cell["type"] == ("Count" if key.endswith("_count") else "Bitcoin")
        values[key] = cell["data"][0]
    bands = []
    for i,name in enumerate(NAMES):
        lo = 0 if i == 0 else 10**(i-1)
        hi = 10**i - 1 if i < len(NAMES)-1 else None
        n = values[f"amount_{name}_utxo_count"]
        sats = 0 if i == 0 else values[f"amount_{name}_supply"] * 100_000_000
        assert int(sats) == sats and lo*n <= sats and (hi is None or sats <= hi*n)
        bands.append((lo,hi,n,int(sats)))
    assert sum(row[2] for row in bands) == values["utxo_count"]
    return bands


def snapshot():
    data = load_raw()
    anchor = read_bands(data["anchor_bands.json"],ANCHOR)
    block = data["anchor_block.json"]
    assert (block["height"],block["id"]) == (ANCHOR,H0HASH)
    for source in ("dust.json","supply.json"):
        old = data[source]
        assert (old["height"],old["base_hash"],old["block_time"]) == (ANCHOR,H0HASH,block["timestamp"])
        assert old["utxo_count"] == sum(row[2] for row in anchor) == 161398690
    assert data["supply.json"]["total_sats"] == sum(row[3] for row in anchor)
    dust = data["dust.json"]
    assert dust["threshold_sats"] == 546
    bands = read_bands(data["bands.json"],HEIGHT)
    assert sum(row[2] for row in bands) == data["count.json"][0] == 161372919
    print(HEIGHT, datetime.fromtimestamp(data["block.json"]["timestamp"],timezone.utc).isoformat(), 161372919, "outputs")
    return bands,anchor,dust


def bounds(bands, t):
    """Sharp marginal extrema for x < t with integer-valued bins (lo, hi, count, sum)."""
    n0 = s0 = 0
    for lo,hi,n,s in bands:
        if t <= lo:
            return n0,n0,s0,s0
        assert hi is not None
        if t > hi:
            n0 += n
            s0 += s
            continue
        # If k outputs are below t, their sum is in [k*lo, k*(t-1)].
        # The other n-k values must sum to a number in [(n-k)*t, (n-k)*hi].
        kmin = max(0, (n*t-s+t-lo-1)//(t-lo))
        kmax = min(n, (n*hi-s)//(hi-t+1))
        smin = max(kmin*lo, s-(n-kmin)*hi)
        smax = min(kmax*(t-1), s-(n-kmax)*t)
        assert 0 <= kmin <= kmax <= n and 0 <= smin <= smax <= s
        return n0+kmin,n0+kmax,s0+smin,s0+smax
    return n0,n0,s0,s0


def totals(pairs):
    return sum(n for v,n in pairs),sum(n*v for v,n in pairs)


def retained(bands,anchor):
    cohort = HERE/"new-cohort.csv"
    with cohort.open(encoding="utf8") as f:
        new = [(int(r["sat"]),int(r["n"])) for r in csv.DictReader(f)]
    assert all(v >= 0 and n > 0 for v,n in new)
    assert totals(new) == (62043,2679695140238)
    out,ledger = [],[]
    for (lo,hi,n,s),(_,_,old_n,old_s) in zip(bands,anchor):
        added,total = totals([(v,a) for v,a in new if v >= lo and (hi is None or v <= hi)])
        kept,kept_s = n-added,s-total
        spent,spent_s = old_n-kept,old_s-kept_s
        for count,value in ((kept,kept_s),(spent,spent_s)):
            assert count >= 0 and lo*count <= value and (hi is None or value <= hi*count)
        out.append((lo,hi,kept,kept_s))
        ledger.append((lo,hi,added,total,spent,spent_s,kept,kept_s))
    assert sum(r[4] for r in ledger) == 87814
    write_csv(HERE/"cohort-ledger.csv",("min_sat","max_sat","new_alive_n","new_alive_sat",
              "old_spent_n","old_spent_sat","old_alive_n","old_alive_sat"),ledger)
    return out,new


def split_bounds(A,B,kept_n,kept_s,t):
    """Retained outputs below t for a parent band split into A and B at the old height."""
    a,b,na,sa = A
    c,d,nb,sb = B
    assert b+1 == c and c < t <= d
    removed = na+nb-kept_n
    total = sa+sb-kept_s
    low_n,high_n,low_s,high_s = kept_n+1,-1,kept_s+1,-1
    for i in range(max(0,removed-nb),min(na,removed)+1):
        j = removed-i
        # y is the sat value removed from A. All four subpools must be feasible.
        lo = max(i*a,total-j*d,sa-(na-i)*b,total-sb+(nb-j)*c)
        hi = min(i*b,total-j*c,sa-(na-i)*a,total-sb+(nb-j)*d)
        if lo > hi:
            continue
        # Increasing y lowers retained A value and raises retained B value by the same amount.
        for y in (lo,hi):
            p,q,r,s = bounds([(c,d,nb-j,sb-total+y)],t)
            low_n,high_n = min(low_n,na-i+p),max(high_n,na-i+q)
            low_s,high_s = min(low_s,sa-y+r),max(high_s,sa-y+s)
    assert 0 <= low_n <= high_n <= kept_n and 0 <= low_s <= high_s <= kept_s
    return low_n,high_n,low_s,high_s


def refined(kept,new,anchor,dust,t):
    n,s = totals([(v,m) for v,m in new if v < t])
    if 547 < t <= 999:
        na = dust["utxos"]-sum(r[2] for r in anchor[:3])
        sa = dust["sats"]-sum(r[3] for r in anchor[:3])
        A = (100,546,na,sa)
        B = (547,999,anchor[3][2]-na,anchor[3][3]-sa)
        p,q,r,u = split_bounds(A,B,kept[3][2],kept[3][3],t)
        n += sum(row[2] for row in kept[:3])
        s += sum(row[3] for row in kept[:3])
    else:
        p,q,r,u = bounds(kept,t)
    return p+n,q+n,r+s,u+s


def table(bands,extra=None):
    for basis in ("input","whole_tx"):
        for name,w in WU.items():
            for rate in RATES:
                # strict test 4*x < rate*w, or x < rate*ceil((214+w)/4)
                four_fee = rate*w if basis == "input" else 4*rate*((214+w+3)//4)
                t = (four_fee+3)//4
                assert 4*(t-1) < four_fee <= 4*t
                base = bounds(bands,t)
                result = refined(*extra,t) if extra else base
                assert base[0] <= result[0] <= result[1] <= base[1]
                assert base[2] <= result[2] <= result[3] <= base[3]
                yield (basis,name,w,rate,Decimal(four_fee)/4,t-1,*result)


def excess(rows):
    indexed = {(r[0],r[1],r[3]):r for r in rows}
    for basis in ("input","whole_tx"):
        for rate in RATES:
            a = indexed[basis,"SHRINCS-stateless",rate]
            for name in ("P-521","P-521+secp256k1"):
                b = indexed[basis,name,rate]
                assert a[5] > b[5]
                yield (basis,rate,name,max(0,a[6]-b[7]),a[7]-b[6],
                       max(0,a[8]-b[9]),a[9]-b[8])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="replace local API responses with fresh reads of the same height")
    if parser.parse_args().fetch:
        fetch()
    bands,anchor,dust = snapshot()
    write_csv(HERE/"bands.csv",("min_sat","max_sat","count","total_sat"),bands)
    header = ("basis","method","input_wu","rate_sat_vb","fee_sat","max_affected_sat",
              "count_min","count_max","value_sat_min","value_sat_max")
    write_csv(HERE/"bounds-coarse.csv",header,table(bands))
    kept,new = retained(bands,anchor)
    rows = list(table(bands,(kept,new,anchor,dust)))
    write_csv(HERE/"bounds.csv",header,rows)
    write_csv(HERE/"stateless-excess.csv",("basis","rate_sat_vb","compared_with","count_min",
              "count_max","value_sat_min","value_sat_max"),excess(rows))
