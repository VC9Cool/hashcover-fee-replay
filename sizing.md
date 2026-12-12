# A. What is 20 times larger?

Measurements and sources checked 2026-12-12 UTC. [Hashcover, 11 Dec](https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559/1) proposes P2MR and SHRINCS. [Maxwell, 12 Dec](https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559/12) compares them to a larger curve. His [follow-up](https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559/14) adds no wire format. The closest match to all four multiples counts **public keys plus signatures**. Including the input outpoint, empty scriptSig and sequence brings the stateless-to-hybrid ratio to **12.82× per input** in this model.

## One P2MR input

One leaf at Merkle depth `m=0`, tapscript version `0xc0`, control byte `0xc1`, no annex, default sighash. [BIP 360 v0.13.0](https://github.com/bitcoin/bips/blob/c1adae92e056679a24d0849d46a9909e5f3cbf93/bip-0360.mediawiki#L261-L286) restored depth-zero execution on [9 Dec](https://github.com/bitcoin/bips/pull/2388). The [reference interpreter](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/script/interpreter.cpp#L2168-L2201) executes this version at every depth. These are proposals for Bitcoin consensus.

| Authorization | Key B | Signature B | Leaf B | Serialized witness B | Input WU | Input WU/4 | 1 in, 1 out vB |
|---|---:|---:|---:|---:|---:|---:|---:|
| secp256k1 Schnorr | 32 | 64 | 34 | 103 | 267 | 66.75 | 121 |
| P-521, modeled | 66 | 132 | 68 | 205 | 369 | 92.25 | 146 |
| P-521 AND k1, modeled | 66+32 | 132+64 | 102 | 304 | 468 | 117 | 171 |
| Stateful SHRINCS, D=1 | 48 | 548 | 50 | 605 | 769 | 192.25 | 246 |
| Stateful SHRINCS, D=21 | 48 | 870 | 50 | 927 | 1091 | 272.75 | 327 |
| Stateful SHRINCS, D=255 | 48 | 4619 | 50 | 4676 | 4840 | 1210 | 1264 |
| Stateless SHRINCS | 48 | 5777 | 50 | 5834 | 5998 | 1499.50 | 1553 |

**Scripts.** Each key has a one-byte push and a one-byte opcode. [BIP 340](https://bips.dev/340/) uses a 32-byte x-only key and a 64-byte signature. The k1 leaf ends in `CHECKSIG`. Both SHRINCS modes end in [`CHECKSHRINCS`, 0xd2](https://github.com/bitcoin-hashcover/bips/blob/e04bddef653a67eced9d3aea7e076a1aa23bbc65/bip-checkshrincs.md#L36-L66). A valid explicit non-default [hash type](https://bips.dev/341/) adds one byte per signature.

**Counterfactual.** The [7 Dec design, amended 8 Dec](https://delvingbitcoin.org/t/design-for-a-bitcoin-cryptography-upgrade/3338/1) names P-521 and its hybrid without fixing the serialization. Assume a BIP340-like x-only key and `R.x || s`, each integer occupying `ceil(521/8)=66` bytes. [RFC 7518 section 3.4](https://www.rfc-editor.org/rfc/rfc7518#section-3.4) corroborates only the integer width for ECDSA. [BIP 342](https://bips.dev/342/) treats 66-byte keys as unknown and performs no P-521 verification. The model assumes a future rule for them. The AND leaf `<P521> CHECKSIGVERIFY <k1> CHECKSIG` consumes two signatures in reverse stack order. An alternative single combined check using an untagged 98-byte key requires `PUSHDATA1`, yielding a 101-byte leaf, a 196-byte signature item and 302 witness bytes.

**SHRINCS.** The [v0.2.0 draft, 10 Dec](https://github.com/SHRINCS/bips/blob/7bfbd444c4dd8b3899413509b4c0fec5a5c3a1de/bip-XXXX.md#L395-L439) and [C++ constants](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/crypto/shrincs.cpp#L21-L55) give a 48-byte key from three 16-byte fields. For indicator `b<255`, internal FXMSS depth `D=255−b` differs from Merkle depth `m`. The [length function](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/crypto/shrincs.cpp#L335-L341) gives `1+16+ceil(min(D,64)/8)+2+32×16+16D`. D=1 is the minimum. For `b=255`, indicator, randomizer, FORS and five hypertree layers total `1+16+16×10×14+5×16×(35+9)=5777`. The [witness parser](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/script/interpreter.cpp#L1862-L1882) includes the indicator in that length.

**Accounting.** [BIP 141](https://bips.dev/141/) counts a stack count followed by length-prefixed items. [CompactSize](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/serialize.h#L291-L315) uses one byte below 253 and three for these larger signatures. At depth zero, the count and control item cost `1+(1+1)` bytes. Add `65+35` for k1, `133+69` for P-521, `65+133+103` for AND, or `(3+signature)+51` for SHRINCS. At depth `m` add `32m` bytes plus two when `m≥8`. A sibling fallback adds 8 vB. Input weight is `4×(36+1+4)+W` for witness length W. Round once per transaction. With one 43-byte P2MR output, stripped size is `4+1+41+1+43+4=94` bytes, hence `ceil((4×94+2+W)/4)` vB including marker and flag.

| Numerator / denominator | P-521 / k1 | AND / k1 | Stateless / P-521 | Stateless / AND |
|---|---:|---:|---:|---:|
| Signatures | 2.063 | 3.063 | 43.765 | 29.474 |
| Keys + signatures | 198/96 | 294/96 | 5825/198 = 29.419 | 5825/294 = 19.813 |
| Witnesses | 1.990 | 2.951 | 28.459 | 19.191 |
| Input weight | 1.382 | 1.753 | 16.255 | 12.816 |
| Whole transaction vB | 1.207 | 1.413 | 10.637 | 9.082 |

**Relay assumption.** The [11 Dec reference code](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/policy/policy.cpp#L321-L346) still applies an [80-byte limit](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/policy/policy.h#L55-L59) to each initial tapscript stack item. The [12 Dec draft](https://github.com/bitcoin-hashcover/bips/blob/e04bddef653a67eced9d3aea7e076a1aa23bbc65/bip-checkshrincs.md#L167) flags this explicitly. Standard relay of the modeled P-521 or SHRINCS items requires a policy change.

## Reproduction

Python 3, standard library. The script measures [published success vectors](https://github.com/bitcoin-hashcover/bitcoin/blob/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/test/data/pq_script_assets.json) by zero-based index and recomputes each depth-one Merkle commitment. Vectors 14 and 15 share the same prevout, script and control block. The model uses byte placeholders. No signatures were generated or cryptographically verified.

```python
from hashlib import sha256
import json, urllib.request

url = "https://raw.githubusercontent.com/bitcoin-hashcover/bitcoin/6c4ad6b946cbcb7830385735d20ff75cd5217a61/src/test/data/pq_script_assets.json"
raw = urllib.request.urlopen(url, timeout=30).read()
print("fixture SHA-256", sha256(raw).hexdigest())
assets = json.loads(raw)

def cs(n):
    return bytes([n]) if n < 253 else b"\xfd" + n.to_bytes(2, "little")

def item(x):
    return cs(len(x)) + x

def witness(parts):
    return cs(len(parts)) + b"".join(map(item, parts))

def tagged(tag, x):
    return sha256(sha256(tag).digest() * 2 + x).digest()

for i in (0, 14, 15):
    v = assets[i]
    sig, leaf, ctrl = parts = list(map(bytes.fromhex, v["success"]["witness"]))
    assert len(ctrl) == 33 and ctrl[0] == 0xc1
    h = tagged(b"TapLeaf", b"\xc0" + item(leaf))
    root = tagged(b"TapBranch", b"".join(sorted([h, ctrl[1:]])))
    assert bytes.fromhex(v["prevouts"][0])[8:] == b"\x22\x52\x20" + root
    print("fixture", i, list(map(len, parts)), len(witness(parts)))
assert assets[14]["prevouts"] == assets[15]["prevouts"]
assert assets[14]["success"]["witness"][1:] == assets[15]["success"]["witness"][1:]

def sf(d):
    return 1 + 16 + (min(d, 64) + 7) // 8 + 2 + 512 + 16*d

sl = 1 + 16 + 16*10*14 + 5*16*(35+9)
k = item(bytes(32)) + b"\xac"
p = item(bytes(66)) + b"\xac"
a = item(bytes(66)) + b"\xad" + k
s = item(bytes(48)) + b"\xd2"
rows = [("k1", [64], k), ("P521", [132], p), ("AND", [64, 132], a),
        ("D1", [sf(1)], s), ("D21", [sf(21)], s), ("D255", [sf(255)], s),
        ("SL", [sl], s), ("packed", [196], b"\x4c\x62" + bytes(98) + b"\xac")]
comparison = []
print("model sig_total leaf W0 W1 input_WU input_vB tx_WU tx_vB")
for name, sizes, script in rows:
    args = list(map(bytes, sizes)) + [script]
    w, w1 = [len(witness(args + [b"\xc1" + bytes(32*m)])) for m in (0, 1)]
    wu, tx = 41*4 + w, 94*4 + 2 + w
    print(name, sum(sizes), len(script), w, w1, wu, wu/4, tx, (tx+3)//4)
    if name in ("k1", "P521", "AND", "SL"):
        keys = len(script) - 2 * len(sizes)
        comparison.append((sum(sizes), sum(sizes)+keys, w, wu, (tx+3)//4))
for k, p, a, s in zip(*comparison):
    print(k, p, a, s, "=>", *(f"{r:.4f}" for r in (p/k, a/k, s/p, s/a)))
```

Raw output on 2026-12-12 UTC. The last five lines use the ratio table's row and column order.

```text
fixture SHA-256 c7c06f3b206dbc9cdab6c88ba3c9620e5bbba920b13ec8301441d441b4467642
fixture 0 [64, 34, 33] 135
fixture 14 [548, 50, 33] 637
fixture 15 [5777, 50, 33] 5866
model sig_total leaf W0 W1 input_WU input_vB tx_WU tx_vB
k1 64 34 103 135 267 66.75 481 121
P521 132 68 205 237 369 92.25 583 146
AND 196 102 304 336 468 117.0 682 171
D1 548 50 605 637 769 192.25 983 246
D21 870 50 927 959 1091 272.75 1305 327
D255 4619 50 4676 4708 4840 1210.0 5054 1264
SL 5777 50 5834 5866 5998 1499.5 6212 1553
packed 196 101 302 334 466 116.5 680 170
64 132 196 5777 => 2.0625 3.0625 43.7652 29.4745
96 198 294 5825 => 2.0625 3.0625 29.4192 19.8129
103 205 304 5834 => 1.9903 2.9515 28.4585 19.1908
267 369 468 5998 => 1.3820 1.7528 16.2547 12.8162
121 146 171 1553 => 1.2066 1.4132 10.6370 9.0819
```
