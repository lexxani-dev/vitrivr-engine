/**
 * @author Vajihe Ansari
 * @version 1.0.0
 */
"use strict";

const $ = (id) => document.getElementById(id);
const SYSTEMS = ["public", "local_original", "vitrivr"];
const SYSTEM_NAMES = {public: "Public iART", local_original: "Local original iART", vitrivr: "vitrivr"};
const IDS = {public: "public", local_original: "local-original", vitrivr: "vitrivr"};
const state = {status: null, data: null, busy: false};

function node(tag, className, text) {
  const value = document.createElement(tag);
  if (className) value.className = className;
  if (text !== undefined) value.textContent = String(text);
  return value;
}

function list(side) { return Array.isArray(state.data?.[side]?.results) ? state.data[side].results : []; }
function identity(value) { return String(value?.public_id ?? ""); }
function scoreText(value) { return typeof value === "number" && Number.isFinite(value) ? String(value) : "Not exposed"; }
function metadataText(value) { return typeof value === "string" ? value : JSON.stringify(value ?? null, null, 2); }
function localImage(value) { return typeof value?.image_url === "string" && value.image_url.startsWith("/images/") ? value.image_url : ""; }
function externalUrl(value) {
  if (typeof value !== "string") return "";
  try { const url = new URL(value); return ["http:", "https:"].includes(url.protocol) ? url.href : ""; }
  catch { return ""; }
}

function link(text, href) {
  const safe = externalUrl(href);
  if (!safe) return null;
  const result = node("a", "", text);
  result.href = safe;
  result.target = "_blank";
  result.rel = "noopener noreferrer";
  return result;
}

function picture(value, className) {
  const container = node("div", className);
  const url = localImage(value);
  const placeholder = node("span", "image-placeholder", url ? "Local image unavailable" : "Image not downloaded into the authorized shared subset");
  if (!url) { container.append(placeholder); return container; }
  const image = node("img");
  image.src = url;
  image.alt = value.title || identity(value);
  image.loading = "lazy";
  image.addEventListener("error", () => { const target = image.parentElement || container; image.remove(); target.append(placeholder); });
  container.append(image);
  return container;
}

function scoreKind(side, value) {
  return side === "public" ? value.score_kind || "Public score semantics not established" : value.score_kind || "Cosine similarity";
}

function matching(side, imageId) { return list(side).find((value) => identity(value) === imageId); }

function card(value, side, index) {
  const article = node("article", "image-card");
  const button = node("button", "card-button");
  button.type = "button";
  button.setAttribute("aria-label", "Inspect " + (value.title || identity(value)) + " from " + SYSTEM_NAMES[side]);
  button.addEventListener("click", () => inspect(value, side));
  const image = picture(value, "card-image");
  image.append(node("span", "rank", value.rank !== null && value.rank !== undefined ? "#" + value.rank : "Position " + (index + 1)));
  const body = node("div", "card-body");
  body.append(node("h3", "card-title", value.title || "Untitled image"), node("p", "creator", value.creator ? "Indexed artist/person: " + value.creator : "Indexed artist/person not supplied"));
  body.append(node("p", "public-id", "iART ID: " + (identity(value) || "Not supplied")), node("p", "score", scoreText(value.score)), node("p", "score-label", scoreKind(side, value)));
  const badges = node("div", "card-bottom");
  if (side === "public") badges.append(node("span", "badge " + (value.in_shared_collection ? "equal" : "public-only"), value.in_shared_collection ? "In shared subset" : "Public-only result"));
  else {
    const other = matching(side === "vitrivr" ? "local_original" : "vitrivr", identity(value));
    const equal = other && other.rank === value.rank;
    badges.append(node("span", "badge " + (equal ? "equal" : "difference"), !other ? "Not returned by other local system" : equal ? "Same local rank" : "Other local rank #" + other.rank));
  }
  body.append(badges);
  button.append(image, body);
  article.append(button);
  return article;
}

function metric(value, label) {
  const result = node("div", "metric");
  result.append(node("strong", "", value), node("span", "", label));
  $("metrics").append(result);
}

function renderProvenance() {
  const data = state.data || {};
  const status = state.status || {};
  const capture = data.public || {};
  $("metrics").replaceChildren();
  metric(list("public").length, "Returned public candidates");
  metric(status.shared_collection_count ?? data.shared_collection_count ?? "—", "Shared local images");
  metric("3", "Result sources");
  const comparison = data.comparison?.local_equivalence || {};
  const assessed = typeof comparison.same_order === "boolean" && typeof comparison.tolerance_pass === "boolean";
  const equal = comparison.same_order && comparison.tolerance_pass;
  $("local-equivalence").textContent = !assessed ? "Local equivalence not assessed" : equal ? "Shared-subset results match" : "Shared-subset differences";
  $("local-equivalence").className = "badge " + (!assessed ? "unavailable" : equal ? "equal" : "difference");
  const summary = $("capture-summary");
  summary.replaceChildren();
  summary.append(node("p", "capture-line", "Public response captured: " + (capture.captured_at || status.captured_at || "Not recorded") + " · Capture ID: " + (capture.capture_id || status.capture_id || "Not recorded")));
  if (data.query) summary.append(node("p", "capture-line", "Query: “" + data.query + "”"));
  if (Number.isFinite(comparison.max_score_delta)) summary.append(node("p", "capture-line", "Maximum cosine difference between the two local systems: " + comparison.max_score_delta));
  const publicLink = link("Open public iART", capture.public_url || status.public_url);
  if (publicLink) summary.append(publicLink);
  $("provenance").textContent = metadataText({
    capture_id: capture.capture_id || status.capture_id,
    captured_at: capture.captured_at || status.captured_at,
    public_url: capture.public_url || status.public_url,
    settings: capture.settings || data.settings || status.settings,
    selection_rule: status.selection_rule || data.selection_rule,
    public_scope: capture.scope,
    public_model_equivalence: capture.model_equivalence || status.model_equivalence || "Not established by this display",
    local_original_scope: data.local_original?.scope,
    vitrivr_scope: data.vitrivr?.scope,
    shared_collection_count: status.shared_collection_count,
    local_equivalence: comparison,
    public_observation: data.comparison?.public_observation,
  });
  const notes = [status.notes, capture.notes, data.notes, data.comparison?.public_observation?.notes].flatMap((value) => Array.isArray(value) ? value : value ? [String(value)] : []);
  $("run-notes").textContent = [...new Set(notes)].join("\n");
  $("run-notes").hidden = !notes.length;
}

function render() {
  renderProvenance();
  for (const side of SYSTEMS) {
    const returned = list(side);
    const filtered = side === "public" && $("shared-only").checked;
    const records = filtered ? returned.filter((value) => value.in_shared_collection) : returned;
    $(IDS[side] + "-count").textContent = filtered ? records.length + " of " + returned.length : returned.length + " results";
    if (side === "public") $("public-scope").textContent = filtered ? "Showing " + records.length + " of " + returned.length + " returned candidates · original public ranks retained" : "All " + returned.length + " returned public candidates · no additional images downloaded";
    const region = $(IDS[side] + "-results");
    region.replaceChildren();
    if (state.data?.[side]?.error) region.append(node("div", "error", String(state.data[side].error)));
    if (!records.length) region.append(node("div", "empty", filtered && returned.length ? "No shared image is present in this public response. Uncheck the view filter to inspect its metadata." : state.data ? "No returned results for this source. No substitute ranking is displayed." : "Waiting for actual evaluation results."));
    records.forEach((value, index) => region.append(card(value, side, index)));
  }
}

function inspect(value, sourceSide) {
  const imageId = identity(value);
  const records = Object.fromEntries(SYSTEMS.map((side) => [side, matching(side, imageId)]));
  const available = [value, ...Object.values(records)].find((item) => localImage(item));
  $("inspection-picture").replaceChildren(...Array.from(picture(available || value, "inspection-picture-inner").childNodes));
  $("inspection-id").textContent = "Public iART image ID · " + (imageId || "Not supplied");
  $("dialog-title").textContent = value.title || Object.values(records).find((item) => item?.title)?.title || "Untitled image";
  $("inspection-creator").textContent = value.creator ? "Indexed artist/person: " + value.creator : "Indexed artist/person not supplied";
  $("inspection-query").textContent = "Query: “" + state.data.query + "”";
  $("inspection-badges").replaceChildren(node("span", "badge difference", "Public and local collection scopes differ"));
  const shared = records.local_original || records.vitrivr;
  $("inspection-badges").append(node("span", "badge " + (shared ? "equal" : "public-only"), shared ? "Included in the shared local collection" : "Not part of this local subset"));
  const links = $("inspection-links");
  links.replaceChildren();
  const metadata = {...records.vitrivr, ...records.local_original, ...records.public, ...value};
  for (const [label, url] of [["Image source", metadata.source_url], ["Provider record", metadata.provider_url], ["Public iART", state.data.public.public_url || state.status?.public_url]]) {
    const item = link(label, url); if (item) links.append(item);
  }
  $("inspection-rights").textContent = "Rights / license: " + metadataText(metadata.license || metadata.rights || metadata.metadata?.license || "Not stated in this record; consult the provider and access audit.");
  const rows = $("score-rows");
  rows.replaceChildren();
  for (const side of SYSTEMS) {
    const item = records[side];
    const row = node("tr");
    row.append(node("th", "", SYSTEM_NAMES[side]), node("td", "", side === "public" ? "Public service returned candidates" : "Identical shared subset"),
      node("td", "", item?.rank !== null && item?.rank !== undefined ? "#" + item.rank : "Not in this response"),
      node("td", "score-value", item ? scoreText(item.score) : "—"), node("td", "", item ? scoreKind(side, item) : "—"));
    rows.append(row);
  }
  $("image-metadata").textContent = metadataText({public_id: imageId, selected_source: SYSTEM_NAMES[sourceSide], records});
  $("image-dialog").showModal();
  $("image-dialog").scrollTop = 0;
}

function acceptData(value) {
  if (!value || typeof value.query !== "string" || SYSTEMS.some((side) => !value[side] || !Array.isArray(value[side].results))) throw new Error("Invalid three-way comparison response");
  for (const side of SYSTEMS) {
    for (const record of value[side].results) {
      if (!identity(record)) throw new Error("Result is missing the public image ID");
      if (side !== "public" && (record.score === null || record.score === undefined)) throw new Error("Local result is missing its cosine score");
      if (record.score !== null && record.score !== undefined && (typeof record.score !== "number" || !Number.isFinite(record.score))) throw new Error("Result contains an invalid score");
    }
  }
  state.data = value;
  render();
}

async function search(event) {
  event.preventDefault();
  const query = $("query").value.trim();
  if (!query || state.busy) return;
  state.busy = true;
  $("search-button").disabled = true;
  $("search-button").textContent = "Searching…";
  $("search-status").className = "search-status";
  $("search-status").textContent = "Capturing public results and querying the two local systems…";
  try {
    const response = await fetch("/api/public/search", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({query, limit: state.status?.shared_collection_count || 24})});
    const value = await response.json();
    if (!response.ok) throw new Error(value.error || "Comparison returned HTTP " + response.status);
    acceptData(value);
    $("search-status").textContent = "Results captured for “" + value.query + "”. Each source retains its returned order and collection scope.";
  } catch (error) {
    $("search-status").className = "search-status error";
    $("search-status").textContent = "Search failed: " + error.message + ". Previously captured results below have not been relabeled as this query.";
  } finally {
    state.busy = false;
    $("search-button").disabled = false;
    $("search-button").textContent = "Compare search";
  }
}

async function load() {
  try {
    const statusResponse = await fetch("/api/public/status", {cache: "no-store"});
    if (!statusResponse.ok) throw new Error("Evaluation status returned HTTP " + statusResponse.status);
    state.status = await statusResponse.json();
    if (state.status.available === false) throw new Error(state.status.error || "Public comparison is unavailable");
    const response = await fetch("/api/public/data", {cache: "no-store"});
    if (!response.ok) throw new Error("Evaluation data returned HTTP " + response.status);
    acceptData(await response.json());
    $("query").value = state.data.query || state.status.query || "";
    $("search-status").textContent = "Showing the captured public response and the two shared-subset result sets. Public and local ranks are not full-collection equivalents.";
  } catch (error) {
    $("load-error").hidden = false;
    $("load-error").textContent = "Actual comparison data could not be loaded: " + error.message + ". No sample or substitute predictions are shown.";
    $("search-button").disabled = true;
  }
}

$("search-form").addEventListener("submit", search);
$("shared-only").addEventListener("change", render);
$("close-dialog").addEventListener("click", () => $("image-dialog").close());
$("image-dialog").addEventListener("click", (event) => {
  if (event.target !== $("image-dialog")) return;
  const box = $("image-dialog").getBoundingClientRect();
  if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) $("image-dialog").close();
});
load();
