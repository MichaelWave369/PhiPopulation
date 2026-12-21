# Rung receipts

- R01 [#1](https://github.com/MichaelWave369/PhiPopulation/pull/1), main `3fb2e359983480144c040be8ce87e3737d0847ba`. Three Python tests, one frontend test, typecheck/build and 390px Chromium constitution DOM on Linux. [Hosted PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701168532) passed the Linux and Windows gates. No inference or runs in R01.

- R02 [#2](https://github.com/MichaelWave369/PhiPopulation/pull/2), main `3be08de2b0e6427159be21a473d64c493bcd04bc`. Six Python tests; [Linux/Windows PR CI](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701413866). Local Python 3.12.16, 1,000 fictional entities: 34.0 ms uninstrumented, 1,466,873 bytes traced allocator peak (not RSS), 276,848 bytes canonical snapshot, same hash across runs (`ac7d87a5…`).

- R03 [#3](https://github.com/MichaelWave369/PhiPopulation/pull/3), main `a313e4ad0704fc3cfe1c6cda46ea04748b5f9b43`. 10 local Python tests; [Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701601184). 369 participants × 100 rule ticks replayed to the same state and chain digest; restart after an actual subprocess crash was tested.

- R04 [#4](https://github.com/MichaelWave369/PhiPopulation/pull/4), main `1881ffccec0209fc3a6ea686947c445dd087af35`. 13 local Python tests; [Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701767996). Fixture completed 1,000 typed proposals in 40 serial batches. No live model call.

- R05 [#5](https://github.com/MichaelWave369/PhiPopulation/pull/5), main `25ebf1b8b31e75bb7e231b45f9cf4498da65466c`. 15 local Python tests; [Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701909790). Collaboration, refusal and scarcity are retained together.

- R06 [#6](https://github.com/MichaelWave369/PhiPopulation/pull/6), main `982e2e411a5d4bb9b053a17ba2faa07b4d48419c`. 19 local Python tests; [Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50702057490). Concurrent duplicate payment committed once; denied, stale, faulted and expired operations did not leak escrow.

- R07 [#7](https://github.com/MichaelWave369/PhiPopulation/pull/7), main `7dacae21c6b388babb4823ed0aff26d2dfe2d1a3`. 21 local Python tests; [Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50702240498). Branch-only institutions preserved modeled dissent and adverse overhead.

- R08 [#8](https://github.com/MichaelWave369/PhiPopulation/pull/8), main `547789ed1a93ae6483dde2dc178afba5a9223f6a`. 23 local Python tests; [Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50702441857). Local Chromium ran the actual Studio at 1280 px and 390 px, including exact export/import, fork, reopening, and no off-origin requests.

- R09 first red gate: exact head `e2243e3`; [Windows PR job](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50702639915/job/156454835253) reported `WinError 32` when deleting a live SQLite file. The independent test now explicitly closes Python's SQLite connection on both the normal and exception paths before temporary-directory teardown. All assertions and required jobs are preserved.

- R09 [#9](https://github.com/MichaelWave369/PhiPopulation/pull/9), main `effb4dd955bb0bf01a6cb26f2fc758ee332fabf1`. 26 local Python tests and [final Linux/Windows PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50702753882). Three scoped Z3 checks; 45/45 paired trials; 10,000-entity CPU replay replicated at 512 admissions per tick. Independent reference recomputed the state from journal actions. A separate read-only reviewer also reproduced all 23 tests at R08 and separately tested stale terms, refusal, and zero-balance acceptance.
