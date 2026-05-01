# Deployment artifacts (Python SDK)

Per-network JSON artifacts that ship inside the published `fidemark` wheel.

The post-deploy script in `sources/contracts/scripts/post-deploy.ts` writes
a JSON file here for every public-network deploy (e.g. `base-sepolia.json`,
`base.json`). The SDK loader (`fidemark/local.py`) reads from this folder
via `importlib.resources` so a `pip install fidemark` install can resolve
network names without ever talking to the monorepo.

`local.json` is intentionally NOT shipped here.
