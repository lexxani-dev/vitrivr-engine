# @author Vajihe Ansari
# @version 1.0.0
"""Small local sentence-search UI using the validated production fifty-image run."""

import argparse
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import math
import mimetypes
from pathlib import Path
import sys
import threading
from urllib.parse import unquote, urlsplit
import uuid

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
specification = importlib.util.spec_from_file_location("preserved_retrieval_helpers", ROOT / "services/iart-retrieval/evaluate.py")
retrieval = importlib.util.module_from_spec(specification)
specification.loader.exec_module(retrieval)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


# @author Vajihe Ansari
# @version 1.0.0
class Search:
    def __init__(self, run, base, schema, reference_url):
        self.run, self.base, self.schema, self.reference_url = run, base, schema, reference_url.rstrip("/")
        self.manifest = read(run / "manifest.json")
        if len(self.manifest["images"]) != 50:
            raise ValueError("This local demonstration requires the complete fifty-image collection")
        self.images = {image["id"]: image for image in self.manifest["images"]}
        self.paths = {}
        for key, image in self.images.items():
            path = Path(image["path"]).resolve(strict=True)
            if retrieval.digest(path) != image["sha256"]:
                raise ValueError("Original source image bytes changed")
            self.paths[key] = path
        persisted = retrieval.read_persisted(run)
        self.ids = {item["retrievableid"]: item["id"] for item in persisted}
        reference = retrieval.request_json(self.reference_url + "/health")
        config = read(run / "schema.json")["schemas"][schema]
        host = config["fields"]["iartclip"]["parameters"]["host"]
        bridge = retrieval.request_json(host.rstrip("/") + "/health")
        if reference["image_count"] != 50 or reference["assets"] != {name: item["sha256"] for name, item in bridge["assets"].items()}:
            raise ValueError("Reference and implementation model/collection identities differ")
        if reference["runtime"]["container_id"] == bridge["runtime"]["container_id"]:
            raise ValueError("Original reference must remain independent of implementation inference")
        self.provenance = {"reference": reference, "implementation": bridge,
                           "image_input": config["fields"]["iartclip"]["parameters"].get("imageInput")}
        self.lock = threading.Lock()

    def status(self):
        return {"available": True, "collection_count": 50, "embedding_dimension": 512,
                "query_examples": self.manifest["queries"], "schema": self.schema,
                "provenance": self.provenance, "scope": "Exact same fifty local image files; public deployment is not fully reproduced",
                "notes": ["Semantic embedding search embeds complete sentences; it does not match tags or metadata.",
                          "The same official archived CLIP pair is used by independent original iART and vitrivr.",
                          "Displayed cosine = 2 x existing vitrivr normalized score - 1; actual API order is retained.",
                          "Public embeddings are available for only 10/50 images; no full public equivalence is claimed.",
                          "Original models and historical preprocessing are unchanged. The original image bytes follow the field-scoped production source path."]}

    def result(self, image_id, score, rank, **extra):
        if image_id not in self.images or not isinstance(score, (float, int)) or not math.isfinite(score):
            raise ValueError("Invalid retrieval result")
        return {"id": image_id, "filename": self.images[image_id]["filename"], "rank": rank,
                "score": float(score), "image_url": "/semantic-images/" + image_id, **extra}

    def search(self, query, limit):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Enter a nonempty text query")
        if len(query.encode("utf-8")) > 65536:
            raise ValueError("Text query exceeds the 64 KiB transport limit")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 50:
            raise ValueError("Result limit must be an integer between 1 and 50")
        evidence = self.run / "frontend-requests" / (datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f") + "_" + uuid.uuid4().hex[:8])
        save(evidence / "request.json", {"query": query, "limit": limit})
        with self.lock:
            original = retrieval.request_json(self.reference_url + "/search", {"query": query, "limit": limit})
            raw = retrieval.request_json(self.base + f"/{self.schema}/query", retrieval.query_payload(query, limit))["retrievables"]
        save(evidence / "original-response.json", original)
        save(evidence / "vitrivr-response.json", raw)
        if len(original["results"]) != limit or len(raw) != limit:
            raise ValueError("Both systems must return the complete requested bounded result count")
        left = [self.result(item["id"], item["score"], index) for index, item in enumerate(original["results"], start=1)]
        right = [self.result(self.ids[item["id"]], 2 * item["score"] - 1, index, normalized_score=item["score"])
                 for index, item in enumerate(raw, start=1)]
        if len({item["id"] for item in left}) != limit or len({item["id"] for item in right}) != limit:
            raise ValueError("Retrieval response contains duplicate image IDs")
        scores = {item["id"]: item["score"] for item in right}
        same_set = {item["id"] for item in left} == set(scores)
        pairs = [(item["score"], scores[item["id"]]) for item in left if item["id"] in scores]
        result = {"query": query, "measure": "cosine_similarity", "collection_count": 50,
                  "original": left, "vitrivr": right, "evidence_directory": str(evidence),
                  "comparison": {"same_order": [item["id"] for item in left] == [item["id"] for item in right],
                                 "same_images": same_set, "max_score_delta": max(abs(a-b) for a, b in pairs),
                                 "tolerance_pass": same_set and all(abs(a-b) <= 1e-6 + 1e-4 * abs(a) for a, b in pairs),
                                 "atol": 1e-6, "rtol": 1e-4},
                  "notes": ["Original iART reference and vitrivr search exactly the same 50 local candidates.",
                            "Relevance and numerical equivalence are separate; incorrect original-model predictions are retained."]}
        save(evidence / "comparison.json", result)
        return result


PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>iART x vitrivr | Text-to-image validation</title><style>
body{font:15px/1.5 Segoe UI,Arial,sans-serif;margin:0;background:#f4f5f0;color:#1c3430}main{max-width:1450px;margin:auto;padding:30px}h1{font-size:34px;margin-bottom:8px}.muted{color:#60746c}form{background:white;border:1px solid #d5dfd6;padding:20px;border-radius:12px;margin:24px 0}label{display:block;font-weight:600;margin-bottom:8px}.searchrow{display:flex;gap:10px}input{flex:1;min-width:0;border:1px solid #bfcfc4;border-radius:6px;padding:13px;font:inherit}button,select{font:inherit;border-radius:6px;padding:11px 16px}button{background:#245b50;color:white;border:0;cursor:pointer}button:disabled{opacity:.6}.notice{background:#fff0d8;border:1px solid #e1d0ac;border-radius:8px;padding:12px 16px}.columns{display:grid;grid-template-columns:1fr 1fr;gap:24px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.card{padding:0;background:white;border:1px solid #dce3da;border-radius:9px;color:inherit;text-align:left;overflow:hidden}.card img{display:block;width:100%;height:220px;object-fit:contain;background:#e8ece4}.body{padding:14px}.body strong{display:block;overflow-wrap:anywhere}.score{font-family:Consolas,monospace}.tiny{font-size:11px;overflow-wrap:anywhere}.badge{background:#e5efe6;color:#275d43;padding:5px 8px;border-radius:4px;font-size:12px}.bad{background:#fbe6df;color:#963f32}a{color:#245b50}dialog{width:min(900px,90vw);border:1px solid #cddbcf;border-radius:12px;background:#fafbf6;color:inherit}dialog::backdrop{background:#203c36aa}dialog img{max-height:360px;max-width:100%;display:block;margin:auto}table{border-collapse:collapse;width:100%;margin-top:18px}td,th{padding:10px;border:1px solid #d4dfd3;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px}footer{margin:32px 0}#status{min-height:24px}.close{float:right}.error{color:#a14232}@media(max-width:800px){.columns{grid-template-columns:1fr}.searchrow{flex-wrap:wrap}.grid{grid-template-columns:1fr}}
</style></head><body><main><p class="muted">Original archived CLIP | Local validation</p><h1>Text-to-image search</h1><p>Compare complete-sentence semantic retrieval from independent original iART and the normal vitrivr production pipeline.</p><p class="notice">Both columns search the same 50 local images. The public iART deployment has a different collection and unresolved provenance; this page does not claim full public equivalence.</p><form id="form"><label for="query">Describe an image</label><div class="searchrow"><input id="query" type="search" required autocomplete="off" list="examples" placeholder="a man behind a white piano"><select id="limit" aria-label="Result count"><option>10</option><option>5</option><option selected>50</option></select><button id="search" type="submit">Search</button></div><datalist id="examples"></datalist><p class="muted">Semantic CLIP search embeds your sentence. It does not perform tag or metadata matching.</p><p id="status" role="status">Loading collection provenance...</p></form><details><summary>Models, production input path and collection provenance</summary><pre id="provenance"></pre></details><div class="columns"><section><h2>Original iART reference</h2><p class="muted">Independent original plugins and RedisAI execution</p><div class="grid" id="original"></div></section><section><h2>vitrivr</h2><p class="muted">Production ingestion | PostgreSQL vectors | Actual REST query</p><div class="grid" id="vitrivr"></div></section></div><footer><a href="http://127.0.0.1:5090">Preserved tagging / 12-image demo</a> | <a href="http://127.0.0.1:5091">Public iART comparison investigation</a></footer><dialog id="dialog"><button id="close" class="close" type="button">Close</button><h2 id="title"></h2><img id="large" alt=""><p id="identity" class="tiny"></p><table><thead><tr><th>System</th><th>Rank</th><th>Cosine</th></tr></thead><tbody id="rows"></tbody></table><p class="muted">Scores and ranks are preserved from each actual response.</p></dialog></main><script>
const $=id=>document.getElementById(id);let data=null,busy=false;function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);return n}function inspect(item){$('title').textContent=item.filename;$('large').src=item.image_url;$('large').alt=item.filename;$('identity').textContent='Image ID: '+item.id;$('rows').replaceChildren();for(const side of ['original','vitrivr']){const x=data[side].find(r=>r.id===item.id),tr=el('tr');for(const v of [side==='original'?'Original iART':'vitrivr',x?'#'+x.rank:'Not returned',x?String(x.score):' - '])tr.append(el('td',v));$('rows').append(tr)}$('dialog').showModal()}function render(){for(const side of ['original','vitrivr']){$(side).replaceChildren();for(const item of data[side]){const b=el('button');b.className='card';b.type='button';b.setAttribute('aria-label','Inspect '+item.filename+' from '+(side==='original'?'original iART':'vitrivr'));const img=el('img');img.src=item.image_url;img.alt=item.filename;img.loading='lazy';const body=el('div');body.className='body';body.append(el('strong','#'+item.rank+' | '+item.filename));const score=el('p','Cosine '+String(item.score));score.className='score';const id=el('p',item.id);id.className='tiny';body.append(score,id);b.append(img,body);b.onclick=()=>inspect(item);$(side).append(b)}}const c=data.comparison; $('status').className=c.same_order&&c.tolerance_pass?'badge':'badge bad';$('status').textContent=(c.same_order&&c.tolerance_pass?'Full returned orders and scores match. ':'Differences remain. ')+'Max cosine difference: '+c.max_score_delta;}
$('form').onsubmit=async e=>{e.preventDefault();const query=$('query').value.trim();if(busy)return;if(!query){$('status').className='error';$('status').textContent='Enter a nonempty query.'+(data?' Previous results remain for: '+data.query:'');return}busy=true;$('search').disabled=true;$('status').className='muted';$('status').textContent='Searching both actual systems...';try{const r=await fetch('/api/semantic/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query,limit:Number($('limit').value)})});const value=await r.json();if(!r.ok)throw Error(value.error||r.status);data=value;render()}catch(err){$('status').className='error';$('status').textContent=err.message+' Previous results are retained for their original query.'}finally{busy=false;$('search').disabled=false}};$('close').onclick=()=>$('dialog').close();(async()=>{try{const r=await fetch('/api/semantic/status');const value=await r.json();if(!r.ok||!value.available)throw Error(value.error||'Unavailable');$('provenance').textContent=JSON.stringify(value,null,2);for(const text of value.query_examples){const option=el('option');option.value=text;$('examples').append(option)}$('query').value=value.query_examples[0];$('status').textContent='50 images indexed. Enter a sentence and press Search.'}catch(e){$('status').className='error';$('status').textContent=e.message}})();
</script></body></html>'''


# @author Vajihe Ansari
# @version 1.0.0
class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, mime="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, value):
        return self.reply(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"))

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            return self.reply(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/semantic/status":
            return self.json(200, self.server.search.status())
        if path.startswith("/semantic-images/"):
            image = self.server.search.paths.get(unquote(path[len("/semantic-images/"):]))
            if image:
                return self.reply(200, image.read_bytes(), mimetypes.guess_type(image.name)[0] or "application/octet-stream")
        return self.json(404, {"error": "Not found in the fixed local collection"})

    def do_POST(self):
        if self.path != "/api/semantic/search":
            return self.json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024 * 1024:
                return self.json(413, {"error": "Invalid request size"})
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Request must be a JSON object")
            return self.json(200, self.server.search.search(payload.get("query"), payload.get("limit", 50)))
        except (ValueError, TypeError) as error:
            return self.json(400, {"error": str(error)})
        except Exception as error:
            return self.json(503, {"error": f"Semantic retrieval unavailable: {type(error).__name__}: {error}"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--reference-url", default="http://127.0.0.1:5011")
    parser.add_argument("--engine-base", help="Reuse an already running production evaluation API base")
    parser.add_argument("--port", type=int, default=5092)
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.drive.upper() != "D:":
        parser.error("Runtime/evaluation evidence must stay on D:")
    process = None
    if args.engine_base:
        base, schema = args.engine_base.rstrip("/"), read(run / "manifest.json")["schema"]
    else:
        process, base, schema = retrieval.start_engine(run)
    try:
        if process:
            retrieval.ensure_ingestion(run, process, base, schema)
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
        server.search = Search(run, base, schema, args.reference_url)
        print(f"Fifty-image production text-to-image demo: http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()
    finally:
        if process:
            retrieval.stop_engine(process, run)
