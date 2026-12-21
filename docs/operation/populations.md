# R02 · The fictional population

One scenario seed creates stable fictional IDs, nine ring locations (or fewer if the group is smaller), bounded supply counters, and traits. The SHA-256 rejection-sampled substreams differentiate independent draws and the deliberately correlated exploration/cooperation traits. This is deterministic pseudorandom generation, not an identity or authorization primitive. Equal scenario seed and indexed identity retain the same identity across rebuilds. Other seeds define other synthetic populations.

Genesis snapshots use sorted, ASCII JSON without insignificant whitespace and an integrity digest of the state. Loading regenerates the expected genesis; a rehashed edit therefore cannot be accepted as original genesis. Versions are fail-closed. No earlier population schema exists, so there is no automatic migration. Names are generated labels, not real people. Memory starts empty; ongoing world event persistence lands in R03. Balances/authority are not introduced in this rung.

The benchmark reports uninstrumented elapsed seconds, deterministic payload bytes and a separate Python allocator peak on the repeated run; these are not RSS or hardware qualification. Run `python -m phipopulation benchmark-population examples/commons.json --size 1000`.
