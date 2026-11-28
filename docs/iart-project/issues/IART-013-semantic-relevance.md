# IART-013 — Faithful numerical retrieval does not guarantee semantic relevance

| Field | Record |
|---|---|
| Discovery date | Collection limitation recorded November 13, 2026; reevaluated November 16, 2026 |
| Component | Original CLIP ranking, target collection and semantic assessment |
| Status | Observed original-model/collection limitation; no accuracy tuning selected |
| Associated commits | Original semantic baseline `9df585f6`; current source-mode fix remains uncommitted with recorded source/build fingerprints |

## Problem, expectation and reproduction

The user requires a functioning semantic search, but equality to the original
model does not mean that every returned image literally depicts the sentence.
Expected reporting must distinguish technical reproduction, observed relevance
and corpus coverage. The fixed fifty-image collection has no verified literal
man-behind-white-piano scene; this cannot be repaired by reordering or changing
the original model during a fidelity milestone.

Reproduce with the five existing full-sentence queries against the new
fifty-image source-mode production run and independent reference:
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`. The table below
records the independent original Top-1 values and the contemporaneous manual
image assessment; frontend/API correspondence remains a separate validation.

| Query | Original Top-1 | Cosine | Semantic assessment |
|---|---|---:|---|
| a man behind a white piano |architecture_03.jpg|0.2825477081137394|Obvious false positive: children holding an architectural drawing; no piano |
| a woman holding a child |religious_03.jpg|0.31171616730340795|Relevant Virgin-and-Child depiction |
| a painting of a religious scene |religious_04.jpg|0.2823368707346764|Partial: photograph of an altar containing religious paintings, rather than an entirely painted scene |
| a landscape with mountains and a river |landscapes_03.jpg|0.3228017098564335|Relevant mountains and water |
| an abstract geometric painting |still_life_10.jpg|0.2810588341395027|Partial style match: Cubist/geometric still life |

## Hypotheses, experiments and confirmed scope

Potential causes include corpus absence, limitations of the original checkpoint
and the original small center-crop behavior. These semantic attributions cannot
be separated conclusively by a Top-1 observation alone. The matching original
and vitrivr rankings demonstrate reproduction of the behavior, not proof of
which semantic cause dominates.

The earlier twelve-image demo likewise returned an unrelated artwork for the
white-piano sentence when that scene was absent. The public service's much
larger collection contains actual piano results; its scores/order and historical
preprocessing remain a separate investigation. Comparing unequal corpora is not
a controlled semantic recall or full-public ranking test.

## Selected response, alternatives and exact changes

Retain the original models, tokenizer, pinned crop/resize, thresholds and scores.
Document shared false positives and qualified relevance. Do not introduce
classifier-tag fusion, prompt/candidate tuning, alternate encoders, manual order
changes or test-image-specific exceptions to improve the demonstration.

The implementation change for IART-001 fixes first-decoder fidelity only; it is
not an accuracy correction and is not claimed to resolve this issue. No semantic
model or ranking change is selected here. Before/after numerical parity and
actual API/UI correspondence are reported in the verification ledger.

## Regression criteria, limitations and completion wording

Regression expectations concern the unchanged original outputs and API/UI
identity/order, not fabricated semantic labels. Full functional completion may
be stated only for the validated basic faithful Text-to-Image workflow, with
these mixed relevance observations explicit. Do not state that all five queries
are semantically correct, that the fixed collection contains every requested
scene, or that the complete public system has been reproduced.

Broader semantic evaluation requires a representative, independently annotated
collection and relevant-scene coverage. It is a separate task and does not
authorize altering original iART methods in this milestone.
