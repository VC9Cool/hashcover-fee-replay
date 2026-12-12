"""Exact block accounting and new outputs surviving through 979764 (stdlib)."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from struct import unpack
import csv, json, os

ROOT = Path(__file__).resolve().parent


def h(data):
    return sha256(sha256(data).digest()).digest()


def size(s):
    b = s.read(1)[0]
    return b if b < 253 else int.from_bytes(s.read(2 << (b - 253)), 'little')


def decode(data):
    s = BytesIO(data)
    s.seek(80)
    count = size(s)
    overhead = 4 * s.tell()
    rows = []
    for _ in range(count):
        start = s.tell()
        version = s.read(4)
        segwit = s.read(1) == b'\0'
        if segwit:
            assert s.read(1) == b'\1'
        else:
            s.seek(-1, 1)
        start_io = s.tell()
        n = size(s)
        pre = s.tell()
        ins, weights = [], []
        for j in range(n):
            ins.append((s.read(32), unpack('<I', s.read(4))[0]))
            k = size(s)
            s.read(k+4)
            weights.append(4*(40+k+(1 if k<253 else 3)))
        base_inputs = s.tell()-pre
        m = size(s)
        outs, total_out = [], 0
        for j in range(m):
            amount = unpack('<Q', s.read(8))[0]
            total_out += amount
            script = s.read(size(s))
            if not script.startswith(b'\x6a') and len(script) <= 10000:
                kind = ('v1' if len(script)==34 and script[:2]==b'\x51\x20' else
                        'v0' if len(script)==22 and script[:2]==b'\x00\x14' else 'other')
                outs.append((j, amount, len(script), kind))
        end_io = s.tell()
        if segwit:
            for j in range(n):
                pos = s.tell()
                for k in range(size(s)):
                    s.read(size(s))
                weights[j] += s.tell()-pos
        txid = h(version + data[start_io:end_io] + s.read(4))
        base = end_io-start_io+8
        witness = s.tell()-start-base
        assert sum(weights)+2*segwit == 4*base_inputs+witness
        rows.append((txid, list(zip(ins, weights)), outs, m, 4*base+witness, 4*base_inputs+witness, h(data[start:s.tell()]), total_out))
    assert s.tell() == len(data)
    return rows, overhead


def merkle(ids):
    while len(ids) > 1:
        if len(ids)%2:
            ids.append(ids[-1])
        ids = [h(a+b) for a,b in zip(ids[::2], ids[1::2])]
    return ids[0]


def dump(name, headings, rows):
    with open(name, 'w', newline='', encoding='utf8') as out:
        w = csv.writer(out, lineterminator='\n')
        w.writerow(headings.split())
        w.writerows(rows)


if __name__ == '__main__':
    os.chdir(ROOT)
    alive, shapes, flow = {}, [], []
    old = []
    blocks = json.loads(Path('blocks.json').read_bytes())
    blocks += json.loads(Path('earlier.json').read_bytes())[:8]
    for b, line in reversed(list(zip(blocks, Path('blocks.sha256').read_text().splitlines(), strict=True))):
        height = b['height']
        data = (ROOT / 'raw' / str(height)).read_bytes()
        assert sha256(data).hexdigest() == line.split()[1]
        txs, overhead = decode(data)
        assert len(txs) == b['tx_count']
        assert overhead+sum(t[4] for t in txs) == b['weight']
        assert merkle([t[0] for t in txs])[::-1].hex() == b['merkle_root']
        assert data[36:68][::-1].hex() == b['merkle_root']
        commitment = h(merkle([bytes(32)]+[t[6] for t in txs[1:]]) + bytes(32))
        # These eighteen coinbases all use a zero witness reserved value.
        assert b'\x6a\x24\xaa\x21\xa9\xed'+commitment in data[:80+9+txs[0][4]]
        for index,(key,ins,outs,m,wu,total_iw,_,total_out) in enumerate(txs):
            fresh = []
            for prev, iw in ins:
                parent = alive.pop(prev,None)
                if parent:
                    value, kind, parent_height, parent_index = parent
                    fresh.append((kind,iw))
                    flow.append((height, index, parent_height, kind, value, iw, value-total_out if len(ins)==1 else -1, parent_index))
                elif index:
                    old.append(iw)
            for j,amount,length,kind in outs:
                alive[key,j] = (amount, kind, height,index)
            if index:
                length = outs[0][2] if m == len(outs) == 1 else -1
                funded = [(a,b) for a,b in fresh if a in ('v0','v1')]
                shapes.append((height,index,len(ins),m,len(outs),length,wu,total_iw,
                               len(fresh),len(funded),sum(v for _,v in funded),
                               sum(k=='v0' for _,_,_,k in outs),sum(k=='v1' for _,_,_,k in outs)))
        print(height, len(txs), b['weight'], len(alive), sum(a[0] for a in alive.values()))
    dump('shapes.csv', 'height tx_index inputs outputs retained solo_script_B wu inputs_plus_marker_wu recent recent_v recent_v_iwu created_v0 created_v1', shapes)
    dump('new-cohort.csv', 'sat n', sorted(Counter(v[0] for v in alive.values()).items()))
    dump('turnover.csv', 'height tx_index parent_height family sat input_wu solo_fee_or_minus_one parent_index', flow)
    dump('old.csv', 'input_wu n', sorted(Counter(old).items()))
