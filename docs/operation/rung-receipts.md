# Rung receipts

- R01 [#1](https://github.com/MichaelWave369/PhiPopulation/pull/1), main `3fb2e359983480144c040be8ce87e3737d0847ba`. Three Python tests, one frontend test, typecheck/build and 390px Chromium constitution DOM on Linux. [Hosted PR workflow](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701168532) passed the Linux and Windows gates. No inference or runs in R01.

- R02 [#2](https://github.com/MichaelWave369/PhiPopulation/pull/2), main `3be08de2b0e6427159be21a473d64c493bcd04bc`. Six Python tests; [Linux/Windows PR CI](https://github.com/MichaelWave369/PhiPopulation/actions/runs/50701413866). Local Python 3.12.16, 1,000 fictional entities: 34.0 ms uninstrumented, 1,466,873 bytes traced allocator peak (not RSS), 276,848 bytes canonical snapshot, same hash across runs (`ac7d87a5…`).
