# How much would cost more to spend than it holds?

At Bitcoin height **979,764** (2026-12-12 06:00:13 UTC), the Bitview index reports **161,372,919 UTXOs**. The [block header](https://blockstream.info/api/block/000000000000000000010fd30cb8bb92620ca8e097114649b5defaeaef8947ed) matches Bitview's hash and time. These figures describe a counterfactual spend of each existing face value under each proposed input type. They include zero-value outputs, immature coinbases and outputs with unknown or lost keys. The counts measure fee exposure. They cannot establish how many people will migrate, which outputs they control or whether an existing script can use a new signature scheme.

## Replay

Run `python -B utxo_bounds.py` and `python -B test_bounds.py` here with Python 3 and its standard library. The first script needs `new-cohort.csv` from the block decoder. The committed aggregate data suffice for the default offline run. `--fetch` refreshes height-pinned public GETs and keeps the two archived nightly files, whose live URLs change daily. [sources.csv](sources.csv) records full URLs, HTTP dates and SHA-256 digests. The scripts check heights, hashes, counts, amounts, integer satoshi conversion and interval nesting.

| File | Contents |
|---|---|
| [bands.csv](bands.csv) | Inclusive satoshi intervals, counts and satoshi totals. The final upper endpoint is open. |
| [cohort-ledger.csv](cohort-ledger.csv) | Outputs alive at the end, split between new and old, and outputs spent from the old set. |
| [bounds.csv](bounds.csv) | Main count and value bounds for 5 methods × 3 rates × 2 fee bases. |
| [bounds-coarse.csv](bounds-coarse.csv) | Sensitivity using the end-height Bitview bands alone. |
| [stateless-excess.csv](stateless-excess.csv) | Extra exposure under stateless SHRINCS relative to P-521 or the hybrid. Each lower bound subtracts the comparator's upper bound from the stateless lower bound, floored at zero. |

For face value `x` in satoshis, rate `r` in sat/vB and input weight `w`, count only `4x < r*w`. The whole-transaction sensitivity uses `x < r*ceil((214+w)/4)`. The 214 WU are the fixed non-input weight for the modeled one-input, one-output transaction. Fees equal to the value do not qualify. In both models the largest qualifying integer is `ceil(fee)-1`. No uniform distribution inside a bin is assumed.

## Data and limits

[Bitview](https://bitview.space/api/) gives [the UTXO count](https://bitview.space/api/series/utxo_count/height/data?start=979764&limit=1) and [amount bands](https://bitview.space/studio/presets/utxos/). Its [count definition](https://bitview.space/api/series/utxo_count) follows Core's unspent-output convention. The [band definition](https://bitview.space/api/series/amount_1k_to_10k_sats_utxo_count) includes the lower endpoint and excludes the upper. The 15 counts sum to the reported count. We assume correct indexing of values and spends at both heights. This is a third-party index. Block-header agreement alone cannot verify a UTXO set.

At height 979,746, [SatoshiBench's node](https://satoshibench.com/explore/supply/) and Bitview agree on the hash, 161,398,690 outputs and 2,012,397,919,613,668 sat. Its [dust census](https://satoshibench.com/explore/dust-limit/) gives 64,198,037 outputs worth 30,100,774,495 sat at **≤546 sat**. We rely on that stated inclusive cutoff. An index discrepancy or different cutoff invalidates the extra refinement for the 667 and 922 sat rows. The end-height-only table remains available.

The decoded 18-block cohort has 62,043 surviving new outputs, about 0.0384% of the final count. We subtract its actual count and value from each final bin, bound the old survivors, then add back exactly the qualifying new outputs. We never extrapolate its frequencies to the full set. This small cohort alone changes the bounds modestly. The earlier dust split does most of the work at low cutoffs.

## Why the intervals hold

Let `t=ceil(fee)`. For a bin of `n` integers in `[L,U]` with total `S`, include the entire bin if `U<t` and exclude it if `L>=t`. Otherwise the unknown qualifying count `k` and qualifying sum `v` obey

```
max(0, ceil((n*t-S)/(t-L))) <= k <= min(n, floor((n*U-S)/(U-t+1)))
max(k*L, S-(n-k)*U) <= v <= min(k*(t-1), S-(n-k)*t)
```

The second line comes from bounding each of the two subgroups separately. Their sum intervals must overlap, giving the first line. Every intermediate integer subgroup sum can be attained by incrementing values within the subgroup limits. Both endpoints for `v` increase weakly with `k`, so evaluating the extreme counts suffices. Different cutoffs need not attain their extreme values simultaneously.

For `547<t<=999`, split the old [100,999] bin into A = [100,546] and B = [547,999]. The old population lost 28,057 outputs worth 13,931,503 sat from this bin. Enumerate the possible count removed from A. For each count, intersect the four feasible sum intervals for removed A, removed B, surviving A and surviving B. All surviving A qualify. Raising the amount removed from A lowers surviving A's sum and raises surviving B's sum equally. Both qualifying count endpoints for B decrease weakly, and the qualifying value endpoints for B can increase by at most the same amount. Testing the two feasible sum endpoints therefore suffices. The toy tests exhaust 5,310 single-bin and 19,350 split-bin cases against direct enumeration.

A full face-value histogram at this block could give exact counts. Any verified total outside these intervals would contradict an input, the decoding, the cutoff convention or the arithmetic.
