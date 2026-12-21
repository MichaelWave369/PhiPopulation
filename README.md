# ΦPopulation

A local-first lab for voluntary organization among fictional participants. It is not a workplace simulator, a human survey, or a claim of consciousness. No accounts, mandatory hosted services, live dispatch, or monetary value.

## Start a synthetic world

The offline CLI validates a scenario; the Observatory opens a persistent rule-clock world and displays separate social, ANC and institution fixtures. Start with 27 entities and seed 369.

```sh
python -m phipopulation validate examples/commons.json
python -m unittest discover -s tests -v
npm --prefix studio ci --ignore-scripts --no-audit --no-fund
npm --prefix studio test
npm --prefix studio run build
python -m phipopulation.observatory
```

Use Python 3.12 and Node 22.22.1. Prerequisites and the first npm install can require network; scenario validation and the built Studio do not. Open http://127.0.0.1:8769. Do not expose the local server to other hosts. See [constitution](docs/operation/constitution.md) and the [requirements register](docs/operation/requirements.json).

## Reproduce the evidence

- [Operations and original scope](docs/operation/constitution.md)
- [Operator guide, launch, backup and recovery](docs/operation/operator.md)
- [Preregistered comparisons and benchmark commands](docs/operation/experiments.md)
- [Recorded Linux measurements](docs/operation/measurement-local.json)
- [Versioned mock integration mappings](docs/operation/interop.md)
- [Rung test and merge receipts](docs/operation/rung-receipts.md)

No installation writes are required to run an already built candidate. This project does not deploy itself, change another repository, or interact with a real workforce or wallet.
