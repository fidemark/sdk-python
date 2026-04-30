# fidemark (Python SDK)

Python port of `@fidemark/sdk`. Mirrors the TypeScript surface: on-chain
attestations (Human / AI / multi-party / PoP), off-chain EIP-712 envelopes,
ENS verification, hash lookup, and chain walks.

## Install (development)

```bash
cd sources/sdk/python
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Quickstart

```python
from fidemark import Fidemark, load_local_network, hash_content

network = load_local_network()
fid = Fidemark(network=network, private_key="0xac0974...")

result = fid.attest_human(content="hello world", content_type="text/plain")
print(result.uid, result.verify_url)

attestation = fid.verify(result.uid)
print(attestation.human.creator)
```

## Tests

```bash
pytest                                           # unit only
FIDEMARK_RUN_INTEGRATION=1 pytest                # plus integration (requires devnet)
```

Integration tests use freshly generated wallets funded from Hardhat account 0,
mirroring the TypeScript SDK's strategy. Run `npm run dev:chain` in
`sources/contracts/` first.

## Surface

| TypeScript                       | Python                              |
| -------------------------------- | ----------------------------------- |
| `Fidemark`                       | `Fidemark`                          |
| `hashContent`, `hashPrompt`      | `hash_content`, `hash_prompt`       |
| `loadLocalNetwork`               | `load_local_network`                |
| `loadDeploymentArtifact`         | `load_deployment_artifact`          |
| `signHumanOffchain`              | `sign_human_offchain`               |
| `signAIOffchain`                 | `sign_ai_offchain`                  |
| `verifyOffchain`, `decodeOffchain` | `verify_offchain`, `decode_offchain` |
| `resolveVerifiedENS`             | `resolve_verified_ens`              |
| `signMultiPartyClaim`            | `sign_multi_party_claim`            |
| `actionForContent`               | `action_for_content`                |
| `externalNullifierFor`           | `external_nullifier_for`            |
| `signalHashFor`                  | `signal_hash_for`                   |
| `FidemarkError`                  | `FidemarkError`                     |
