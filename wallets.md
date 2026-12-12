# Hashcover signer safety and curve choices

Sources checked 12 December 2026 UTC. [O’Beirne](https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559) proposes P2MR and SHRINCS verification. [Maxwell’s deployment warning](https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559/12) and [follow-up](https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559/14) identify a limit of consensus. Consensus cannot prevent signer rollback.

## d. What survives recovery?

Reusing one FXMSS WOTS+C leaf for different messages can permit forgery. [SHRINCS 0.2.0](https://github.com/SHRINCS/shrincs-bip/blob/9a04e765197b8699ba694a9e4be7e29d257aae34/SHRINCS.md#on-managing-state) requires one signer at a time. Durably advance the per-key counter or mark exhaustion **before computing** a signature. A crash may waste a leaf. Never reclaim it. Chain rescans miss unpublished signatures and superseded transactions.

Back up seed, derivation, tree shape/depth and spending policy. Never back up, clone or restore counters. After static recovery, exhaustion or uncertainty, use the same key’s stateless path, then rotate to a fresh key for compact signing. The [implementation guide](https://raw.githubusercontent.com/SHRINCS/shrincs-bip/9a04e765197b8699ba694a9e4be7e29d257aae34/docs/state.md) allows host storage authenticated by a rollback-resistant device commitment. A dedicated HSM is optional.

For depth-255 UXMSS, 256 leaf choices plus exhaustion give 257 states. Fixed-width records require ⌈log₂(257)⌉ = 9 bits each, or 1,125,000 bytes per million keys before authentication and indexing.

- [SHRINCSnet’s BDK fork](https://github.com/shrincsnet/bdk-dev/blob/feat/p2mr/examples/p2mr_signet.rs#L27) demonstrates signet signing with `FileStateStore` and warns against directory restoration.
- [Blockstream](https://blog.blockstream.com/hardware-wallets-post-quantum-signatures) timed earlier UXMSS variants on Jade Plus, Trezor Safe, Ledger Nano and BitBox02 Nova. [COLDCARD](https://blog.coinkite.com/coldcard-post-quantum-signature-benchmarks/) excludes its benchmark from normal firmware. [Safe 7](https://trezor.io/guides/trezor-devices/trezor-safe-7/trezor-safe-7-faqs) uses post-quantum protection for firmware and authentication.
- [nShield](https://nshielddocs.entrust.com/pqcop-docs/create-lms-keys.html) can partition LMS signing capacity across devices. [AWS CloudHSM SDK 5](https://docs.aws.amazon.com/cloudhsm/latest/userguide/pkcs11-mechanisms.html) lists ML-DSA but omits SHRINCS. None of these documents establishes production FXMSS rollback protection.

Defaulting to stateless signing is prudent. Adoption remains unknown. Power-loss, rollback and concurrent-restore tests on released signers could change this assessment.

## e. What fits, and what does GLV buy?

[SEC 1 §2.3.3](https://www.secg.org/sec1-v2.pdf#page=16) compressed [P-521](https://www.secg.org/sec2-v2.pdf#page=16) uses `02/03` plus 66 bytes of x (67 total). Seven high bits are zero (528−521). A custom encoding packing parity into x leaves six flags. [SHRINCSnet](https://github.com/shrincsnet/bitcoin-dev/blob/26-12-08-p2mr-shrincs-p521/doc/p2mr-pqc.md#L156) uses even-y x-only keys, leaving seven. Opt-in tripwire flags require new consensus rules. Commit it in the leaf, reject undefined bits, validate the remaining coordinate and preserve an independent fallback.

[Osuntokun’s](https://mirror.b10c.me/lists/bitcoindev/CAOLy5taHq9KauCf5H7xFbjcfJuqq1EZBs5mX7-ca5q2--3MmyQ%40mail.gmail.com/t/) [secp384k1](https://raw.githubusercontent.com/Roasbeef/secp384k1/main/docs/wiki/curves/secp384k1.md) has j=0. Its order-three automorphism plus negation gives six equivalent points versus two on P-521. [Bos, Costello and Miele](https://www.microsoft.com/en-us/research/wp-content/uploads/2013/10/644.pdf#page=9) explain why idealized rho gains overstate practical speedups. At equal order, the ideal loss is log₂√(6/2) ≈ 0.7925 bits. Order size alone contributes (521−384)/2 ≈ 68.5 bits. This supports a conservative preference for P-521 without predicting a catastrophic break. Neither curve provides post-quantum security.

The [published M4 Max benchmark](https://raw.githubusercontent.com/Roasbeef/secp384k1/main/docs/wiki/implementation/benchmarks.md) gives 60.5→38.8 µs for kP, saving 35.9%. My Windows x64 CPython 3.12.10 affine test including the [GLV split](https://raw.githubusercontent.com/Roasbeef/secp384k1/main/docs/wiki/concepts/glv-endomorphism.md) saved 35.8% (14.386→9.236 ms). All eight public test vectors matched. Multiplication timings cannot establish a universal 20% signature speedup.

### Reproduction

Milliseconds per multiplication across five batches, then median. Plain first, GLV second. Public inputs only.

```python
import hashlib, statistics, timeit

p = 2**384 - 225114369
n = 0xfffffffffffffffffffffffffffffffffffffffffffffffe267ad6b9071c17330362ea374cbd1d5136432c91592e0c71
beta = 0x7096eccefa2057c85292100cf31e330d82ba2e5a7fa3ed0d44a178f27282f01b4b1ac1a17616e57647a1cf30efa78cfc
y = 0x74ca6fba6612e219b7e2e1100ca93b9ca808c90a692df81d671c842fceeaed9422614bee9aece32569bd9f8e6eef0065
P = (beta,y)
assert y*y % p == 8 and beta != 1 and pow(beta,3,p) == 1

def add(A,B):
    if A is None: return B
    if B is None: return A
    (x,u),(z,v) = A,B
    if x == z and (u+v)%p == 0: return None
    s,t = (3*x*x,2*u) if A==B else (v-u,z-x)
    m = s*pow(t,-1,p)%p
    w = (m*m-x-z)%p
    return w,(m*(x-w)-u)%p

A = 4426931732782146525873756167996138179436508151861783272776
B = 2756817100539413827891894226366311444892308428587373936637
assert A*(A+B)+B*B == n

def mul(k,glv):
    a,b,X,Y = k,0,P,None
    if glv:
        u = (k*(A+B)+n//2)//n
        v = (k*B+n//2)//n
        a,b = k-u*A-v*B,u*B-v*(A+B)
        if a<0: X = beta,p-y
        Y = beta*P[0]%p,y if b>=0 else p-y
        a,b = abs(a),abs(b)
    R = None
    for i in reversed(range(max(a.bit_length(),b.bit_length()))):
        R = add(R,R)
        if a>>i & 1: R = add(R,X)
        if b>>i & 1: R = add(R,Y)
    return R

ks = [int(hashlib.sha384(bytes([i])).hexdigest(),16)%n for i in range(8)]
def run(glv):
    return [mul(k,glv) for k in ks]

assert run(False)==run(True)
for glv in (False,True):
    ms = [round(1000*t/8,3) for t in timeit.repeat(lambda: run(glv),number=1,repeat=5)]
    print(ms,statistics.median(ms))
```

```text
[14.738, 14.386, 14.341, 14.513, 14.278] 14.386
[9.236, 9.108, 9.169, 9.543, 9.653] 9.236
```
