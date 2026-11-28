# Production text-to-image validation

This directory contains transparent test instrumentation and a lightweight local
semantic-search demonstration. It does not replace the official iART models,
alter historical resizing, tune rankings, or introduce image-to-image retrieval.

The validated fifty-image run is
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`.
Its manifest fixes all source paths, file hashes, original filenames, identifiers,
model provenance and five baseline sentences. Earlier investigation datasets
and results remain separate and unchanged.

## Runtime contract

- Original implementation bridge: `http://127.0.0.1:5007`, existing independent
  implementation RedisAI instance on port 6381.
- Transparent evaluation proxy: `http://127.0.0.1:5010` forwards exact original
  request bodies to port 5007. Its GET health response preserves model/runtime metadata.
- Independent fifty-image original reference: `http://127.0.0.1:5011`, verified
  original plugin/source execution on reference RedisAI on port 6382. Its collection is
  separate from the existing twelve- and seventeen-image reference servers.
- New fifty-image UI: `http://127.0.0.1:5092`. The original tagging/twelve-image
  demo on port 5090 and public comparison on port 5091 remain unchanged.
- Vitrivr runs the normal production ingestion/query API with the field-scoped
  `imageInput=source` setting. Source bytes are not externally normalized,
  replaced with PNGs, stripped of ICC metadata or converted to sRGB.

The transparent proxy is evaluation-only. It records actual form requests,
payload hashes, unmodified upstream responses, independently reconstructed native
pixel/model-input hashes, and token arrays using the unchanged pinned source.
These are computed from actual observed request bytes, **not direct RedisAI
memory probes**. Requests are forwarded byte-for-byte without substituting those
reconstructed arrays into the production path.

## Commands and preserved evidence

The tools use the existing `D:/vitrivr-iart/reference-venv` environment. Generated
fixtures, packets, tensors, images and CSV/JSON records stay on D:. Completed
validation folders are not overwritten.

```powershell
$python = 'D:/vitrivr-iart/reference-venv/Scripts/python.exe'
$run = 'D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921'
& $python -B scripts/iart-t2i-validation/audit_proxy.py --run $run --port 5010
# Start the separately verified reference50.py server on5011 in another process.
& $python -B scripts/iart-t2i-validation/demo50.py --run $run --port 5092 --reference-url http://127.0.0.1:5011
& $python -B scripts/iart-t2i-validation/validate.py --run $run --output-subdir validation-v2
& $python -B scripts/iart-t2i-validation/codec_regression.py --run $run --generate
& $python -B scripts/iart-t2i-validation/codec_regression.py --run $run --production
& $python -B scripts/iart-t2i-validation/prior17_regression.py --run $run
```

Existing running services should be reused, not started again on occupied ports.
`demo50.py` owns its configured JVM and ensures normal ingestion once, then
retains the JVM for interactive queries. `--engine-base` can reuse an explicitly
owned API instance instead. No UI query reindexes the collection.

The independent reference serves original model outputs rather than saved
implementation vectors. Query equivalence uses actual original-reference HTTP
responses and vitrivr's actual REST query parser/analyser/PostgreSQL retrieval.

## Test methods

`validate.py` checks all fifty observed source-byte requests against immutable
manifest hashes, decoded pixels and exact original configured minimum side of 244 pixels and final 224 x 224 center crop. It
compares original, emitted and persisted512-dimensional vectors; the original
five complete rankings; and four representative text cases:

- ordinary keyword `piano`;
- surrounding whitespace on a complete sentence;
- UTF-8 accents, punctuation and a literal plus sign;
- a sentence exceeding the original 77-token context, retaining upstream
  tokenization/truncation rather than introducing a new policy.

All nine text inputs are checked against original BPE token arrays, image/text
embedding values, full50-result order, actual Top-3 limit behavior and the local
frontend API. Three repeated searches check deterministic output. Fourteen
invalid frontend API requests test blank/missing/non-string text, malformed JSON,
non-object bodies and invalid result limits. Direct blank engine requests are
recorded separately so an HTTP500 rejection cannot be misrepresented as correct
HTTP400 validation.

The initial `validation/` artifact preserves the observed generic-engine blank
HTTP500 behavior. A later `validation-v2/` folder is used after the narrowly
scoped production HTTP400 fix; the earlier finding is retained.

`codec_regression.py` tests ten deterministic supported-mode/format fixtures:
plain and ICC-profiled RGB JPEG/PNG, grayscale JPEG/TIFF, RGB TIFF, RGBA PNG,
palette PNG and CMYK JPEG. Both raw-encoded upstream decoding and production
BytesIO decoding are explicitly compared; filesystem decoding is also checked,
not assumed equivalent. A fresh fixture schema exercises actual source ingestion
and PostgreSQL persistence. The upstream CMYK normalization keeps its first
three channels and drops K; this existing semantic limitation is retained, not
silently replaced by an sRGB conversion.

The initial fixture IDs used filename stems, which collided across `.jpg`,
`.png` and `.tiff`. This caused a false reference guard failure, despite all
actual byte/stream decoding arrays agreeing. The initial suite and explanation
remain in `codec-regression/fixture-identity-failure.json`. Version2 uses full
filenames/extensions as unique IDs and writes separate `codec-regression-v2/`
artifacts. No production result was altered to repair this test harness defect.

`prior17_regression.py` performs fresh normal ingestion of the seventeen original
cached JPEGs. It proves their native pixels equal the existing golden reference
inputs before comparing seventeen vectors and five complete query rankings.
Original golden artifacts are hashed before and after; only a new isolated
schema and new evidence folder are written.

## Numerical and semantic interpretation

The fixed tolerance is `absolute 1e-6 + relative 1e-4  x  abs(original component)`.
Cosine, L2 and maximum component errors use Float64 arithmetic over recorded
vectors. Float32 bit equality is a separate comparison; decimal JSON spelling
can yield tiny nonzero L2 even when encoded Float32 bits agree. Vitrivr's existing
normalized score is displayed as cosine `2  x  score - 1`, preserving API order.

The corrected fifty-image run initially recorded 50/50 source-byte, pixel, preprocessed
input and image-vector agreement; all nine text vectors/tokens and five baseline
rankings matched. The initial direct blank engine queries returned HTTP 500 while all
fourteen frontend invalid cases correctly returned HTTP 400. The dedicated
validation fix was then tested in `validation-v2/`: all fourteen frontend cases
and all four direct blank cases (empty, ASCII spaces, NBSP, NEL) return HTTP 400.
All nine complete rankings and all nine text embeddings/token arrays match;
the maximum cosine-score error is 9.594946687174755e-8. Three repeats are identical.

Numerical reproduction is distinct from relevance. The original model's
white-piano top result is an architectural drawing scene without a piano;
woman/child and mountain/water results are relevant, while religious-scene and
geometric-art results can be partial matches. No ranking/model/preprocessing
was tuned to remove these original limitations. `relevance-review.html` preserves
the actual Top-5 images/scores for manual assessment, and browser screenshots are
recorded separately by the main validation task.

Public model/cache/rendition provenance remains unresolved. Only 10 of 50 target
images have public vectors; this local completion does not establish complete
public iART equivalence. Existing indices created with the earlier image policy
are not rewritten automatically and require explicit reingestion/migration.

No helper pushes, merges, rebases or resets Git history, modifies official model
assets, changes Mahdi's implementation, or deletes historical findings.

Fresh production format regressions pass for all ten cases at Float32, with
exact source-byte hashes observed. The separate prior-seventeen regression also
passes all seventeen vectors and all five full rankings; maximum score error is
9.327360400712692e-8 and all original golden artifact hashes are unchanged.
