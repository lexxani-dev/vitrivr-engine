# IART-005 — Official CPU/GPU arithmetic is not strict numerical equivalence

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 |
| Component | Official TorchScript distributions, device and numerical precision |
| Status | Characterized limitation; original assets retained |
| Associated commits | No model change; investigation baseline `860475e8` |

## Problem, expectation and reproduction

CPU and GPU graph hashes/sizes differ. Expected analysis must distinguish
different learned values from dtype, serialization, device constants and runtime
effects. Matching architecture or high cosine alone is insufficient for strict
component equality.

Use the original assets and recorded hashes in
[model investigation](../../iart-investigation-models.md). Full tensor inventories,
graph code, identical input arrays and native results are under
`D:/vitrivr-iart/investigation-20261116/models/`.
Isolated helpers are under `services/iart-investigation/`.

## Hypotheses, experiments and unsuccessful approaches

Different checkpoints, embedded resize/normalization, precision and runtime were
investigated. All four graphs expose305 identical state names/shapes. After
lossless FP16→FP32 conversion every numerical state value matches; BPE and
normalization constants match. Neither image graph embeds resizing.

Raw GPU graph loading with CPU map-location fails because device constants are
hardcoded CUDA. Patching an already failed JIT execution plan also failed.
Both failures remain recorded. A fresh device-only CPU emulation subsequently
succeeded without changing weights/dtypes/files; it is labelled separately from
native execution, not claimed as a faithful GPU runtime.

Native CUDA was available in an existing cached runtime. The unedited official
graphs completed22 forwards (six image inputs and five texts per distribution)
in matched Torch2.3.0+cu121, with CPU on CPU and GPU on MX550. Four dtype probes
confirmed Float32 outputs. A cuDNN fallback warning did not prevent inference;
a later text-locale aggregation error was recovered from saved outputs without
repeating the main forwards.

## Confirmed finding and selected policy

CPU has 302 FP32/3 Int64 state entries; GPU has 107 FP32/195 FP16/3 Int64.
Different computation precision/device explains small observed arithmetic
differences, despite identical learned numerical values. It does not establish
the public checkpoint/runtime and does not explain the large pinned-image gap
alone.

Retain original distribution identities and the fixed local CPU comparison;
document cross-device behavior separately. Replacing weights, converting all
parameters to force equality, loosening the original tolerance or treating an
emulated runtime as native are rejected. Production assets/settings remain
unchanged; no source fix is selected for this issue.

## Numerical results and regression boundary

| Native matched-runtime pair | Minimum cosine | Maximum L2 | Maximum component error |
|---|---:|---:|---:|
| Three pinned image inputs |0.9999977309|0.0021303265|0.0006005634|
| Three historical-resize image inputs |0.9999981096|0.0019444504|0.0002618283|
| Five sentences |0.9999993165|0.0011691557|0.0003070086|

All eleven paired embeddings fail the unchanged strict component tolerance.
These are successful execution tests, not numerical-parity passes. Native GPU
historical/public residuals remain; native GPU text projection matches 1/9 public
scores versus matched CPU7/9. Earlier CPU emulation gave0/8 strict passes.

Asset hashes, per-tensor checks, raw inputs/outputs and source normalization
provide the reproducibility/regression boundary. Full GPU archive SHA is unknown
because acquisition stopped after the requested CLIP members; no prefix hash is
reported as the whole archive. Historical RedisAI GPU binary and actual public
GPU/runtime remain unverified. Licensing remains unresolved.
