# R09 · Preregistered experiments and scale

The initial protocol compares the declared overhead proxy in five arms using nine paired seeds, keeping 45 planned rows even if an arm fails. A seed/run pair, not a participant, is the uncertainty unit. Bootstrap intervals are descriptive across these seeds, not proof of real-world outcomes. Selection uses a fixed first-third fixture, not a calibrated representation of a population. A structural overhead difference is not empirical superiority. See `examples/preregistered.json`; the engine preserves null and adverse results. Altering the question, metric, cohort or seeds creates a new protocol digest. Three size cases provide one sensitivity screen, not topology or model-family qualification.

```sh
python -m phipopulation.experiments examples/commons.json --plan examples/preregistered.json
python -m phipopulation.experiments examples/commons.json --sensitivity examples/preregistered.json
python -m phipopulation.experiments examples/commons.json --scale 1000
python -m phipopulation.experiments examples/commons.json --scale 10000
```

Each benchmark caps the run at 100 ticks and admits at most 512 participants/tick by rotation. It does not execute every participant every tick or any LLM. Report elapsed and recovery wall time and SQLite bytes separately (not physical I/O). Wall-time and memory on the comparison host are observations, not universal bounds. WaveLab telemetry remains separate and unverified. Do not auto-admit a GPU; any future model benchmark requires separately scoped permission.

Formal appendix: `python formal/run.py` checks three abstract SMT constraints (reserve conservation and nonnegative payer, settlement conservation and nonnegative escrow, guard refusal with a missing precondition). Each check first requires a satisfiable domain witness, then absence of a counterexample. It does not verify SQLite or runtime authorization; those have separate implementation and crash tests.
