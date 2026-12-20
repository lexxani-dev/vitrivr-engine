/**
 * @author Vajihe Ansari
 * @version 1.0.0
 */
"use strict";

const $ = (id) => document.getElementById(id);
const state = {data: null, query: "", classifier: "", selected: null, order: "emitted", filtered: {original: [], vitrivr: []}, mode: "tags", semantic: null, semanticQuery: "", semanticResult: null, semanticBusy: false};

function element(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content !== undefined) node.textContent = String(content);
  return node;
}

function imageUrl(image) { return "/images/" + encodeURIComponent(image.id); }
function originalAvailable(image) { return Array.isArray(image.original) && image.original.length > 0; }
function outputs(image, side) { return Array.isArray(image[side]) ? image[side] : []; }
function concepts(output) { return Array.isArray(output?.concepts) ? output.concepts : []; }
function scoreText(value) { return Number.isFinite(Number(value)) ? String(value) : "invalid score"; }
function metadataText(value, fallback = "Not supplied") {
  if (value === undefined || value === null || value === "") return fallback;
  return typeof value === "object" ? JSON.stringify(value, null, 2) : String(value);
}
function runtimeLabel(value, fallback) {
  if (!value || typeof value !== "object") return metadataText(value, fallback);
  if (value.kind === "redisai") return "RedisAI · module version " + metadataText(value.redisai_version, "not recorded") + (value.image_digest ? " · " + String(value.image_digest).slice(0, 19) + "…" : "") + " · independent original plugins";
  return metadataText(value.name || value.kind, fallback);
}
function tolerance() {
  const t = state.data?.run?.tolerances || {};
  return {atol: Number(t.atol ?? 0.000001), rtol: Number(t.rtol ?? 0.0001)};
}

function pairDuplicates(left, right) {
  const byScore = (a, b) => Number(a.score) - Number(b.score) || a.position - b.position;
  const first = left.slice().sort(byScore), second = right.slice().sort(byScore);
  if (first.length === second.length) return first.map((value, i) => [value, second[i]]);
  const swapped = first.length > second.length;
  const small = swapped ? second : first, large = swapped ? first : second;
  const costs = Array.from({length: small.length + 1}, () => Array(large.length + 1).fill(Infinity));
  const chosen = Array.from({length: small.length + 1}, () => Array(large.length + 1).fill(false));
  costs[0].fill(0);
  for (let i = 1; i <= small.length; i++) {
    for (let j = i; j <= large.length; j++) {
      const skip = costs[i][j - 1];
      const match = costs[i - 1][j - 1] + Math.abs(Number(small[i - 1].score) - Number(large[j - 1].score));
      chosen[i][j] = match < skip;
      costs[i][j] = chosen[i][j] ? match : skip;
    }
  }
  const pairs = [];
  let i = small.length, j = large.length;
  while (i && j) {
    if (chosen[i][j]) {
      pairs.push(swapped ? [large[j - 1], small[i - 1]] : [small[i - 1], large[j - 1]]);
      i -= 1;
    }
    j -= 1;
  }
  return pairs;
}

function compareOutputs(original, integrated) {
  const left = concepts(original).map((value, position) => ({...value, position, status: "original-only"}));
  const right = concepts(integrated).map((value, position) => ({...value, position, status: "vitrivr-only"}));
  const buckets = new Map();
  for (const [side, values] of [["left", left], ["right", right]]) {
    for (const value of values) {
      const key = JSON.stringify([value.label, value.type]);
      if (!buckets.has(key)) buckets.set(key, {left: [], right: []});
      buckets.get(key)[side].push(value);
    }
  }
  const stats = {matched: 0, score: 0, order: 0, missing: 0, additional: 0, exact: 0, maxDelta: 0};
  const {atol, rtol} = tolerance();
  const pairs = [...buckets.values()].flatMap((group) => pairDuplicates(group.left, group.right));
  for (const [value, other] of pairs) {
    const delta = Math.abs(Number(value.score) - Number(other.score));
    const scoreDiff = !Number.isFinite(delta) || delta > atol + rtol * Math.abs(Number(value.score));
    const orderDiff = value.position !== other.position;
    Object.assign(value, {status: "matched", scoreDiff, orderDiff, delta, otherPosition: other.position});
    Object.assign(other, {status: "matched", scoreDiff, orderDiff, delta, otherPosition: value.position});
    stats.matched += 1;
    if (scoreDiff) stats.score += 1;
    if (orderDiff) stats.order += 1;
    if (Number.isFinite(delta) && Object.is(Math.fround(Number(value.score)), Math.fround(Number(other.score)))) stats.exact += 1;
    if (Number.isFinite(delta)) stats.maxDelta = Math.max(stats.maxDelta, delta);
  }
  stats.missing = left.filter((value) => value.status === "original-only").length;
  stats.additional = right.filter((value) => value.status === "vitrivr-only").length;
  stats.same = !stats.score && !stats.order && !stats.missing && !stats.additional;
  return {left, right, stats};
}

function imageComparison(image) {
  const stats = {matched: 0, score: 0, order: 0, missing: 0, additional: 0, exact: 0, maxDelta: 0, absent: 0};
  for (const name of state.data.classifiers) {
    const original = outputs(image, "original").find((value) => value.classifier === name);
    const integrated = outputs(image, "vitrivr").find((value) => value.classifier === name);
    if (!original || !integrated) stats.absent += 1;
    const comparison = compareOutputs(original, integrated).stats;
    for (const key of ["matched", "score", "order", "missing", "additional", "exact"]) stats[key] += comparison[key];
    stats.maxDelta = Math.max(stats.maxDelta, comparison.maxDelta);
  }
  stats.same = !stats.absent && !stats.score && !stats.order && !stats.missing && !stats.additional;
  return stats;
}

function searchText(image, side) {
  const selected = outputs(image, side).filter((value) => !state.classifier || value.classifier === state.classifier);
  return [image.filename, ...selected.flatMap((value) => [value.classifier, value.plugin, ...concepts(value).flatMap((c) => [c.label, c.type])])].join(" ").toLocaleLowerCase();
}

function matchingImages(side) {
  const tokens = state.query.toLocaleLowerCase().split(/\s+/u).filter(Boolean);
  return state.data.images.filter((image) => outputs(image, side).length && tokens.every((token) => searchText(image, side).includes(token)))
    .slice().sort((a, b) => a.filename.localeCompare(b.filename, "en") || String(a.id).localeCompare(String(b.id), "en"));
}

function compactLabel(label) {
  const text = String(label);
  // Iconclass labels retain their full value in the inspection dialog.
  const parts = text.split(";");
  const concise = parts.length > 1 ? parts[0].trim() + " · " + parts[parts.length - 1].trim() : text;
  return concise.length > 85 ? concise.slice(0, 82) + "…" : concise;
}

function card(image, side, index) {
  const wrapper = element("article", "image-card");
  const button = element("button", "card-button");
  button.type = "button";
  button.setAttribute("aria-label", "Inspect " + image.filename + " from " + (side === "original" ? "original iART" : "vitrivr"));
  button.addEventListener("click", () => openInspection(image));
  const picture = element("div", "card-image");
  const img = element("img");
  img.src = imageUrl(image);
  img.alt = image.filename;
  img.loading = "lazy";
  picture.append(img, element("span", "card-rank", "#" + (index + 1)));
  const body = element("div", "card-body");
  body.append(element("h3", "card-title", image.filename));
  const selected = outputs(image, side).filter((value) => !state.classifier || value.classifier === state.classifier);
  const all = selected.flatMap((value) => concepts(value).map((concept) => ({...concept, classifier: value.classifier})));
  let examples = all;
  if (state.query) {
    const tokens = state.query.toLocaleLowerCase().split(/\s+/u).filter(Boolean);
    const relevant = all.filter((c) => tokens.some((token) => (c.label + " " + c.type).toLocaleLowerCase().includes(token)));
    if (relevant.length) examples = relevant;
  }
  body.append(element("p", "card-tags", examples.slice(0, 2).map((c) => compactLabel(c.label)).join(" · ") || "No label passed the original thresholds."));
  const bottom = element("div", "card-bottom");
  const diff = imageComparison(image);
  const available = originalAvailable(image);
  bottom.append(element("span", "badge " + (!available ? "unavailable" : diff.same ? "equal" : "difference"), !available ? "Reference unavailable" : diff.same ? "Match within tolerance" : "Inspect differences"), element("span", "", all.length + " tags"));
  body.append(bottom);
  button.append(picture, body);
  wrapper.append(button);
  return wrapper;
}

function renderResults() {
  state.filtered.original = matchingImages("original");
  state.filtered.vitrivr = matchingImages("vitrivr");
  for (const side of ["original", "vitrivr"]) {
    const images = state.filtered[side];
    const region = $(side + "-results");
    region.replaceChildren();
    $(side + "-count").textContent = images.length + " image" + (images.length === 1 ? "" : "s");
    if (!images.length) {
      const hasAny = state.data.images.some((image) => outputs(image, side).length);
      region.append(element("div", "empty-state", hasAny ? "No images match these search words in this system’s labels and metadata." : "Independent results are not available for this side. No predictions have been substituted."));
    }
    images.forEach((image, index) => region.append(card(image, side, index)));
  }
  $("clear-query").hidden = !state.query;
}

function addMetric(value, label) {
  const metric = element("div", "metric");
  metric.append(element("strong", "", value), element("span", "", label));
  $("run-summary").append(metric);
}

function displayMetadata() {
  const run = state.data.run || {};
  const compared = state.data.images.filter(originalAvailable);
  const matching = compared.filter((image) => imageComparison(image).same).length;
  $("run-summary").replaceChildren();
  addMetric(state.data.images.length, "Shared images");
  addMetric(state.data.classifiers.length, "Classifiers");
  $("run-summary").append(element("p", "summary-caption", compared.length ? matching + " / " + compared.length + " images match labels, scores within tolerance and emitted order. Exact scores and order changes can be inspected below." : "Awaiting an independent reference. Equivalence has not been established."));
  $("original-runtime").textContent = runtimeLabel(run.reference_runtime, "Original plugins · independent runtime");
  $("vitrivr-runtime").textContent = runtimeLabel(run.implementation_runtime, "iART integration · PostgreSQL descriptors");
  const notices = [];
  if (run.reference_status && !["ready", "complete", "completed", "ok", "available"].includes(String(run.reference_status).toLowerCase())) notices.push("Reference status: " + run.reference_status);
  if (!compared.length) notices.push("No independent original-runtime outputs are loaded. This screen does not substitute the implementation under test as its own reference.");
  if (run.notes) notices.push(Array.isArray(run.notes) ? run.notes.join("\n") : String(run.notes));
  $("run-notice").textContent = notices.join("\n");
  $("run-notice").hidden = !notices.length;
  const meta = {
    "Comparison": "Full labels + concept types; numeric scores; emitted position. Duplicate labels matched by minimum absolute score error; original positions remain visible.",
    "Floating-point tolerance": "|vitrivr − original| ≤ " + tolerance().atol + " + " + tolerance().rtol + " × |original|",
    "Search behavior": "Literal AND substring search; independent results per side; filename ascending; no semantic relevance scoring.",
    "Reference runtime": metadataText(run.reference_runtime),
    "vitrivr runtime": metadataText(run.implementation_runtime),
    "Source revision": run.indexer_revision || run.source_revision || "Not supplied",
    "Input contract": run.input_description || "Identical shared input images. Consult the run report for decoder and transport details.",
    "Model assets": run.asset_description || (Array.isArray(run.assets) ? run.assets.length + " original assets; identities verified by the comparison server. Full hashes in the report." : "Consult the run report for asset hashes."),
    "Run / schema": run.postgres_schema || run.schema || run.run_id || "See server report",
  };
  const dl = $("provenance-details");
  dl.replaceChildren();
  for (const [key, value] of Object.entries(meta)) {
    const description = element("dd", "", value);
    description.style.whiteSpace = "pre-wrap";
    dl.append(element("dt", "", key), description);
  }
}

function outputMetadata(output, system) {
  const box = element("div");
  box.append(element("strong", "", system + " · " + (output ? concepts(output).length + " tags" : "missing classifier response")));
  if (output) box.append(element("span", "", (output.plugin || "plugin not recorded") + " · version " + (output.version ?? "not recorded")));
  return box;
}

function conceptList(values, available) {
  const list = element("ol", "concept-list");
  if (!values.length) list.append(element("li", "concept-empty", available ? "No concept passed the original classifier’s threshold." : "Classifier response unavailable; equivalence cannot be assessed."));
  let ordered = values.slice();
  if (state.order === "score") ordered.sort((a, b) => Number(b.score) - Number(a.score) || a.position - b.position);
  for (const value of ordered) {
    const row = element("li", "concept-row" + (value.status !== "matched" ? " " + value.status : "") + (value.scoreDiff ? " score-diff" : "") + (value.orderDiff ? " order-diff" : ""));
    row.append(element("p", "concept-label", value.label));
    const info = element("div", "concept-info");
    info.append(element("span", "", "Position " + (value.position + 1)), element("span", "", value.type || "untyped"));
    if (value.status === "original-only") info.append(element("span", "diff-chip missing", "Original only"));
    if (value.status === "vitrivr-only") info.append(element("span", "diff-chip additional", "vitrivr only"));
    if (value.orderDiff) info.append(element("span", "diff-chip order", "Other position " + (value.otherPosition + 1)));
    if (value.scoreDiff) info.append(element("span", "diff-chip", "Δ " + value.delta.toExponential(4)));
    const score = element("span", "concept-score", scoreText(value.score));
    score.title = "Recorded confidence; no rounding applied to the displayed value";
    info.append(score);
    row.append(info);
    list.append(row);
  }
  return list;
}

function renderInspection() {
  const image = state.selected;
  if (!image) return;
  const container = $("classifier-details");
  container.replaceChildren();
  for (const name of state.data.classifiers) {
    const original = outputs(image, "original").find((value) => value.classifier === name);
    const integrated = outputs(image, "vitrivr").find((value) => value.classifier === name);
    const {left, right, stats} = compareOutputs(original, integrated);
    const details = element("details", "classifier-panel");
    details.open = true;
    const summary = element("summary");
    summary.append(element("span", "classifier-name", name));
    const complete = Boolean(original && integrated);
    const text = !complete ? "Missing classifier response" : stats.same ? "Same labels and order · scores within tolerance" : [stats.missing + " original only", stats.additional + " vitrivr only", stats.score + " score differences", stats.order + " order differences"].join(" · ");
    summary.append(element("span", "classifier-summary", text), element("span", "badge " + (!complete ? "unavailable" : stats.same ? "equal" : "difference"), !complete ? "Incomplete" : stats.same ? "Match" : "Difference"));
    const meta = element("div", "classifier-meta");
    meta.append(outputMetadata(original, "Original iART"), outputMetadata(integrated, "vitrivr"));
    const columns = element("div", "concept-columns");
    columns.append(conceptList(left, Boolean(original)), conceptList(right, Boolean(integrated)));
    details.append(summary, meta, columns);
    container.append(details);
  }
}

function openInspection(image) {
  state.selected = image;
  $("dialog-title").textContent = image.filename;
  $("inspection-image").src = imageUrl(image);
  $("inspection-image").alt = image.filename;
  $("full-image-link").href = imageUrl(image);
  const originalPosition = state.filtered.original.findIndex((value) => value.id === image.id);
  const vitrivrPosition = state.filtered.vitrivr.findIndex((value) => value.id === image.id);
  $("inspection-position").textContent = "Current search result position · Original: " + (originalPosition < 0 ? "not retrieved" : "#" + (originalPosition + 1)) + " · vitrivr: " + (vitrivrPosition < 0 ? "not retrieved" : "#" + (vitrivrPosition + 1));
  const diff = imageComparison(image);
  const badges = $("inspection-badges");
  badges.replaceChildren();
  if (!originalAvailable(image)) {
    $("inspection-summary").textContent = "Independent reference outputs are unavailable for this image. No equivalence claim is made.";
    badges.append(element("span", "badge unavailable", "Independent reference unavailable"));
  } else {
    $("inspection-summary").textContent = diff.matched + " matched labels · " + diff.exact + " Float32 scores bit-equal · maximum absolute score delta " + diff.maxDelta.toExponential(5) + ".";
    badges.append(element("span", "badge " + (diff.same ? "equal" : "difference"), diff.same ? "Same labels and order; scores within tolerance" : "Output differences found"));
    if (diff.score) badges.append(element("span", "badge difference", diff.score + " scores outside tolerance"));
    if (diff.order) badges.append(element("span", "badge difference", diff.order + " emitted-position differences"));
    if (diff.missing) badges.append(element("span", "badge difference", diff.missing + " original-only labels"));
    if (diff.additional) badges.append(element("span", "badge difference", diff.additional + " vitrivr-only labels"));
    if (diff.absent) badges.append(element("span", "badge unavailable", diff.absent + " incomplete classifier comparisons"));
  }
  renderInspection();
  $("image-dialog").showModal();
  $("image-dialog").scrollTop = 0;
}

function setMode(mode) {
  if (mode === "semantic" && !state.semantic?.available) return;
  state.mode = mode;
  const semantic = mode === "semantic";
  $("tag-mode").classList.toggle("active", !semantic);
  $("semantic-mode").classList.toggle("active", semantic);
  $("tag-mode").setAttribute("aria-pressed", String(!semantic));
  $("semantic-mode").setAttribute("aria-pressed", String(semantic));
  $("classifier").closest("label").hidden = semantic;
  $("semantic-submit").hidden = !semantic;
  $("semantic-status").hidden = !semantic;
  $("clear-query").disabled = semantic && state.semanticBusy;
  $("query").value = semantic ? state.semanticQuery : state.query;
  $("query").placeholder = semantic ? "Describe an image in a complete sentence…" : "Search tags, e.g. abstract, battle, landscape…";
  $("search-label").textContent = semantic ? "Describe an image for semantic search" : "Search labels and metadata in both systems";
  if (semantic) $("query").setAttribute("list", "semantic-examples");
  else $("query").removeAttribute("list");
  $("intro-copy").textContent = semantic
    ? "Search with a complete sentence using the original iART CLIP image and text encoders. Compare cosine-ranked results against vitrivr."
    : "Inspect original iART predictions beside the descriptors persisted by vitrivr. Compare labels, scores and emitted order across all five classifiers.";
  $("search-explanation").textContent = semantic
    ? "Semantic text-to-image retrieval: the full sentence is embedded and compared with compatible image embeddings by cosine similarity. Higher scores rank first. Press Search or Enter; this mode does not match tags or filenames."
    : "Literal, case-insensitive search over labels and metadata. All search words must match. Each side searches its own outputs. Images are ordered by filename; classifier scores are not merged into a retrieval score.";
  $("provenance-copy").textContent = semantic
    ? "Semantic mode compares full-sentence text embeddings with compatible original CLIP image embeddings. Classifier labels and metadata do not determine this ranking. The reference and vitrivr must use the identical image collection and encoder assets."
    : "Matching predictions demonstrate reproduction of the original models, including incorrect predictions. Tag search is a lexical inspection tool, not semantic text-to-image retrieval. Semantic ranking requires matching original CLIP image and text encoders on both sides.";
  $("collection-footer").textContent = semantic ? state.semantic.collection_count + " shared retrieval images · No model tuning" : "Eight-image tagging validation · No model tuning";
  if (semantic) { displaySemanticMetadata(); renderSemanticResults(); }
  else if (state.data) { displayMetadata(); renderResults(); }
}

function displaySemanticMetadata() {
  const status = state.semantic;
  $("run-summary").replaceChildren();
  addMetric(status.collection_count, "Shared retrieval images");
  addMetric(status.embedding_dimension, "Embedding dimensions");
  $("run-summary").append(element("p", "summary-caption", "Original iART CLIP encoder pair · cosine similarity · complete sentences"));
  $("original-runtime").textContent = "Original iART CLIP · independent reference";
  $("vitrivr-runtime").textContent = "vitrivr · compatible CLIP descriptors · cosine search";
  const notes = Array.isArray(status.notes) ? status.notes : status.notes ? [String(status.notes)] : [];
  $("run-notice").textContent = notes.join("\n");
  $("run-notice").hidden = !notes.length;
  const metadata = {
    "Search behavior": "Full-sentence semantic query; cosine similarity descending. No tag or filename matching.",
    "Collection": status.collection_count + " identical input images on both sides",
    "Original encoder pair": metadataText(status.model_identity),
    "Embedding dimensions": status.embedding_dimension,
    "Source revision": status.indexer_revision,
  };
  const dl = $("provenance-details");
  dl.replaceChildren();
  for (const [key, value] of Object.entries(metadata)) {
    const description = element("dd", "metadata-value", value);
    dl.append(element("dt", "", key), description);
  }
}

function semanticImageUrl(result) {
  return typeof result.image_url === "string" && result.image_url.startsWith("/semantic-images/") ? result.image_url : "";
}

function semanticCard(result, side, index) {
  const wrapper = element("article", "image-card");
  const button = element("button", "card-button");
  button.type = "button";
  button.setAttribute("aria-label", "Inspect semantic result " + result.filename + " from " + (side === "original" ? "original iART" : "vitrivr"));
  button.addEventListener("click", () => openSemanticInspection(result));
  const picture = element("div", "card-image");
  const img = element("img");
  img.src = semanticImageUrl(result);
  img.alt = result.filename;
  img.loading = "lazy";
  picture.append(img, element("span", "card-rank", "#" + (result.rank ?? index + 1)));
  const body = element("div", "card-body");
  body.append(element("h3", "card-title", result.filename));
  body.append(element("p", "card-tags", "Cosine similarity"), element("p", "semantic-card-score", scoreText(result.score)));
  const other = state.semanticResult[side === "original" ? "vitrivr" : "original"].find((item) => String(item.id) === String(result.id));
  const bottom = element("div", "card-bottom");
  const sameRank = other && other.rank === result.rank;
  bottom.append(element("span", "badge " + (sameRank ? "equal" : "difference"), !other ? "Not returned on other side" : sameRank ? "Same result rank" : "Other rank #" + other.rank));
  body.append(bottom);
  button.append(picture, body);
  wrapper.append(button);
  return wrapper;
}

function renderSemanticResults() {
  const result = state.semanticResult;
  for (const side of ["original", "vitrivr"]) {
    const region = $(side + "-results");
    region.replaceChildren();
    const items = result?.[side] || [];
    $(side + "-count").textContent = result ? items.length + " images" : "—";
    if (!items.length) region.append(element("div", "empty-state", state.semanticBusy ? "Computing semantic retrieval…" : result ? "No images were returned by this system." : "Enter a complete sentence and press Search to retrieve images."));
    items.forEach((item, index) => region.append(semanticCard(item, side, index)));
  }
  $("clear-query").hidden = !state.semanticQuery;
  if (result) {
    const compared = result.comparison || {};
    const summary = ["Results for “" + result.query + "”", compared.same_order === true ? "Both systems return the same result order." : compared.same_order === false ? "Result ordering differs between the systems." : "Inspect the result ordering on each side."];
    if (Number.isFinite(compared.max_score_delta)) summary.push("Maximum cosine score difference: " + scoreText(compared.max_score_delta) + ".");
    if (compared.tolerance_pass === true) summary.push("Scores pass the comparison tolerance.");
    else if (compared.tolerance_pass === false) summary.push("Some scores exceed the comparison tolerance.");
    $("semantic-status").textContent = summary.join(" ");
  } else if (!state.semanticBusy) $("semantic-status").textContent = "Choose an example sentence or write your own. Search uses image/text embeddings, not classifier tags.";
}

async function searchSemantic() {
  const query = state.semanticQuery.trim();
  if (state.semanticBusy || !state.semantic?.available) return;
  if (!query) { $("semantic-status").textContent = "Enter a complete sentence before searching."; return; }
  state.semanticBusy = true;
  state.semanticResult = null;
  $("semantic-submit").disabled = true;
  $("clear-query").disabled = true;
  $("semantic-submit").textContent = "Searching…";
  $("semantic-status").textContent = "Computing the query embedding and cosine retrieval in both systems…";
  renderSemanticResults();
  try {
    const response = await fetch("/api/semantic/search", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({query, limit: state.semantic.collection_count})});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Semantic retrieval returned HTTP " + response.status);
    if (result.measure !== "cosine_similarity" || !Array.isArray(result.original) || !Array.isArray(result.vitrivr)) throw new Error("Invalid semantic retrieval response");
    if ([...result.original, ...result.vitrivr].some((item) => !Number.isFinite(item.score) || !semanticImageUrl(item) || typeof item.filename !== "string")) throw new Error("The semantic response contains an invalid score or image record");
    state.semanticResult = result;
    if (state.mode === "semantic") renderSemanticResults();
  } catch (error) {
    state.semanticBusy = false;
    if (state.mode === "semantic") {
      renderSemanticResults();
      $("semantic-status").textContent = "Semantic retrieval failed: " + error.message + ". No tag-search fallback or substituted result is shown.";
    }
  } finally {
    state.semanticBusy = false;
    $("semantic-submit").disabled = false;
    $("clear-query").disabled = false;
    $("semantic-submit").textContent = "Search";
  }
}

function openSemanticInspection(result) {
  $("semantic-dialog-title").textContent = result.filename;
  $("semantic-inspection-image").src = semanticImageUrl(result);
  $("semantic-inspection-image").alt = result.filename;
  $("semantic-full-image").href = semanticImageUrl(result);
  $("semantic-inspection-query").textContent = "Query: “" + state.semanticResult.query + "”";
  const rows = $("semantic-score-rows");
  rows.replaceChildren();
  const matching = {};
  for (const side of ["original", "vitrivr"]) {
    const value = state.semanticResult[side].find((item) => String(item.id) === String(result.id));
    matching[side] = value;
    const row = element("tr");
    row.append(element("th", "", side === "original" ? "Original iART" : "vitrivr"), element("td", "", value ? "#" + value.rank : "Not returned"), element("td", "semantic-numeric", value ? scoreText(value.score) : "—"));
    rows.append(row);
  }
  const badges = $("semantic-inspection-badges");
  badges.replaceChildren();
  if (matching.original && matching.vitrivr) {
    const sameRank = matching.original.rank === matching.vitrivr.rank;
    badges.append(element("span", "badge " + (sameRank ? "equal" : "difference"), sameRank ? "Same result rank" : "Result rank differs"));
    badges.append(element("span", "badge unavailable", "Absolute cosine difference " + scoreText(Math.abs(matching.original.score - matching.vitrivr.score))));
  }
  const normalized = matching.vitrivr?.normalized_score;
  $("semantic-score-note").textContent = "Cosine similarity is shown directly; larger values rank first. " + (Number.isFinite(normalized) ? "The engine's separate normalized score is " + scoreText(normalized) + ". " : "") + "This view does not alter the result scores or run classifier tagging.";
  $("semantic-dialog").showModal();
  $("semantic-dialog").scrollTop = 0;
}

async function loadSemanticStatus() {
  const button = $("semantic-mode");
  try {
    const response = await fetch("/api/semantic/status", {cache: "no-store"});
    if (!response.ok) throw new Error("Compatible semantic service unavailable");
    const status = await response.json();
    if (!status.available || !Number.isInteger(status.collection_count) || status.collection_count <= 0 || !Number.isInteger(status.embedding_dimension)) throw new Error("Compatible semantic service unavailable");
    state.semantic = status;
    button.disabled = false;
    button.classList.remove("disabled");
    button.textContent = "Semantic CLIP search";
    button.title = "Search complete sentences using the compatible original CLIP encoder pair.";
    for (const query of status.query_examples || []) {
      const option = element("option");
      option.value = String(query);
      $("semantic-examples").append(option);
    }
  } catch (_) {
    button.disabled = true;
    button.textContent = "Semantic retrieval: unavailable";
    button.title = "This tagging-only server does not expose the compatible semantic retrieval service. Tag search remains available.";
  }
}

async function load() {
  try {
    const response = await fetch("/api/data", {cache: "no-store"});
    if (!response.ok) throw new Error("Comparison endpoint returned HTTP " + response.status);
    const data = await response.json();
    if (!Array.isArray(data.images) || !Array.isArray(data.classifiers)) throw new Error("Invalid comparison data: images and classifiers arrays are required.");
    state.data = data;
    data.classifiers.forEach((name) => { const option = element("option", "", name); option.value = name; $("classifier").append(option); });
    displayMetadata();
    renderResults();
    loadSemanticStatus();
  } catch (error) {
    $("load-error").textContent = "The local comparison data could not be loaded. " + error.message + ". Check the comparison server and its report; no sample predictions are displayed.";
    $("load-error").hidden = false;
    $("run-summary").textContent = "Comparison unavailable";
    $("original-count").textContent = "Unavailable";
    $("vitrivr-count").textContent = "Unavailable";
  }
}

$("search-form").addEventListener("submit", (event) => { event.preventDefault(); if (state.mode === "semantic") searchSemantic(); });
$("query").addEventListener("input", (event) => {
  if (state.mode === "semantic") { state.semanticQuery = event.target.value.trim(); $("clear-query").hidden = !state.semanticQuery; }
  else { state.query = event.target.value.trim(); if (state.data) renderResults(); }
});
$("classifier").addEventListener("change", (event) => { state.classifier = event.target.value; if (state.data) renderResults(); });
$("clear-query").addEventListener("click", () => {
  $("query").value = "";
  if (state.mode === "semantic") { state.semanticQuery = ""; state.semanticResult = null; renderSemanticResults(); }
  else { state.query = ""; if (state.data) renderResults(); }
  $("query").focus();
});
$("tag-mode").addEventListener("click", () => setMode("tags"));
$("semantic-mode").addEventListener("click", () => setMode("semantic"));
$("close-dialog").addEventListener("click", () => $("image-dialog").close());
$("image-dialog").addEventListener("click", (event) => { if (event.target === $("image-dialog")) { const box = $("image-dialog").getBoundingClientRect(); if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) $("image-dialog").close(); } });
$("display-order").addEventListener("change", (event) => { state.order = event.target.value; renderInspection(); });
$("close-semantic-dialog").addEventListener("click", () => $("semantic-dialog").close());
$("semantic-dialog").addEventListener("click", (event) => { if (event.target === $("semantic-dialog")) { const box = $("semantic-dialog").getBoundingClientRect(); if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) $("semantic-dialog").close(); } });
load();
