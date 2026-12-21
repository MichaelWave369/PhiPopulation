# R03 · World clock

Each bounded tick admits a deterministic rotational slice, takes immutable observations, checks exactly one action per participant, ignores response ordering, and appends an integrity-bound event and state cursor atomically. The reference rules rotate participants regardless of balance (no ledger yet). SQLite uses WAL and FULL synchronous mode; its transport and file permissions depend on the local OS. There is one local controller; competing writes fail on a cursor change. Pause and cancel are visible at the next atomic tick boundary. An explicit single step works while paused; cancelled namespaces can only be continued as a fork. Branching creates a separate chain referencing the parent digest. New run UUIDs are outside deterministic state; compare state digests across independent runs and chain digests within the same run. Inherited rule-only history is populated in the initial branch transaction. Operational authorization is never inherited. Complete-history replay recomputes and validates every transition. This rung records rules only; later model decisions must be explicitly captured, not re-inferred.

```sh
python -m phipopulation init examples/commons.json world.sqlite
python -m phipopulation resume world.sqlite
python -m phipopulation step world.sqlite 0 --count 100
python -m phipopulation pause world.sqlite
python -m phipopulation replay world.sqlite
python -m phipopulation branch world.sqlite fork.sqlite
```
