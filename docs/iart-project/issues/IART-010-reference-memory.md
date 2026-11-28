# IART-010 — Third original RedisAI runtime exhausted memory

| Field | Record |
|---|---|
| Discovery date | November 15, 2026 |
| Component | Independent original-reference orchestration/RedisAI model loading |
| Status | Operationally resolved by verified reuse; historical failure retained |
| Associated commits | `7e72a8ea` reference wrapper; `860475e8` tested demo |

## Problem, expected behavior and reproduction

A third fresh RedisAI instance on 6383 was OOM-killed while loading the original
CLIP graphs. Expected behavior was a genuinely independent original reference
without changing model precision, weights or inference settings, and without
disrupting the successful existing systems.

The failure is preserved in
`D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203/runtime-failure.json`
and original reference logs/container-state evidence. There is no need to repeat
the failing large-memory allocation. The existing two RedisAI instances each
already held the verified original models.

## Hypotheses, unsuccessful approach and confirmed cause

The fresh container exited137 with `OOMKilled=true` during registration, while
the old services remained available. This confirms the observed resource
failure; it does not justify substituting smaller or quantized model assets.
Repeated third-model loading or treating the new adapter as both sides would
not improve the scientific comparison.

## Selected solution and rationale

The new reference process reuses the already verified independent original
RedisAI 6382 runtime. It checks the saved successful proof, live5008 health,
actual container/image/Redis-run identities, original source/archive hashes,
three asset hashes and CPU/TORCH model metadata. Original plugins naturally
recognize the existing registered keys. It has its own seventeen-image entries
and never consumes implementation vectors. Implementation RedisAI 6381 remains
separate; the twelve-image reference collection is preserved.

Exact implementation is `services/iart-public-comparison/reference.py` and its
documented verified-reuse initialization. No mathematical model function,
preprocessing or ranking method changed. Blindly bypassing stale-model guards,
changing model precision or stopping unrelated services were rejected.

## Results, checks and residual limitation

After verified reuse, all seventeen images and five sentences completed; vectors
and rankings matched vitrivr under the documented identical-input condition.
Current diagnostic reference processes also use this verified independence
boundary. Loading/execution counts and errors are recorded with runtime proof.

Loaded graph blobs are not exported and rehashed; the proof is continuity with
the previously verified original runtime, not a claim of the exact historical
RedisAI binary. Preserve the original failure logs and do not report this
operational resolution as public-server model-provenance proof.
