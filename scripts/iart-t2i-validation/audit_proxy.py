# @author Vajihe Ansari
# @version 1.0.0
"""Transparent, evaluation-only trace of actual production CLIP requests.

Request bodies are forwarded unchanged. Decoded arrays/model-input hashes are
computed separately from the observed bytes using the unmodified pinned source;
they are not substituted into requests or described as RedisAI memory probes.
"""

import argparse
import base64
import datetime
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
from pathlib import Path
import sys
import threading
import urllib.error
import urllib.request
from urllib.parse import parse_qs
import uuid

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path("D:/vitrivr-iart/sources/indexer/iart-indexer-4e918250230594c7c09f26ab96cd664b7a392870")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def tensor(value):
    value = np.ascontiguousarray(value)
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "sha256": hashlib.sha256(value.tobytes()).hexdigest()}


# @author Vajihe Ansari
# @version 1.0.0
class Audit:
    def __init__(self, run, upstream):
        self.run, self.upstream = run, upstream.rstrip("/")
        self.root = run / "transport-audit"
        self.root.mkdir(exist_ok=True)
        self.lock = threading.Lock()
        specification = importlib.util.spec_from_file_location("pinned_source_verifier", ROOT / "services/iart-comparison/reference.py")
        verifier = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(verifier)
        verified = verifier.verify_checkout(SOURCE, Path("D:/vitrivr-iart/sources/indexer.zip"))
        sys.path.insert(0, str(SOURCE / "src"))
        from iart_indexer import utils
        from iart_indexer.plugins.image_text import clip_text
        self.utils, self.clip_text = utils, clip_text
        self.tokenizer = clip_text.SimpleTokenizer("D:/vitrivr-iart/models/clip_text/bpe_simple_vocab_16e6.txt.gz")
        with urllib.request.urlopen(self.upstream + "/health", timeout=30) as response:
            self.health = json.load(response)
        self.config = self.health["configuration"]["image"]
        self.manifest = read(run / "manifest.json")
        self.by_bytes = {}
        for image in self.manifest["images"]:
            if hashlib.sha256(Path(image["path"]).read_bytes()).hexdigest() != image["sha256"]:
                raise ValueError("Production input differs from immutable manifest")
            self.by_bytes.setdefault(image["sha256"], []).append(image["id"])
        save(self.root / "provenance.json", {"source_files_verified": verified,
             "upstream": self.upstream, "health": self.health,
             "method": "Exact observed HTTP body forwarding; trace arrays are independently reconstructed from those bytes with unmodified pinned imageio/Pillow/CLIP preprocessing and BPE tokenizer.",
             "not_a_redisai_memory_probe": True,
             "packages": {"imageio": __import__("importlib.metadata", fromlist=["version"]).version("imageio"),
                          "Pillow": __import__("importlib.metadata", fromlist=["version"]).version("Pillow"),
                          "numpy": np.__version__}})

    def observe(self, endpoint, body):
        record = {"endpoint": endpoint, "request_body_sha256": hashlib.sha256(body).hexdigest(),
                  "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "request_bytes": len(body)}
        form = parse_qs(body.decode("utf-8"), keep_blank_values=True)
        encoded = form.get("data", [None])[0]
        if not isinstance(encoded, str) or "," not in encoded:
            record["observation_error"] = "Missing content data URL"
            return record, None, None
        header, value = encoded.split(",", 1)
        payload = base64.b64decode(value, validate=True)
        record.update(data_url_header=header, payload_sha256=hashlib.sha256(payload).hexdigest(), payload_bytes=len(payload))
        if endpoint == "/extract/clip_image":
            decoded = self.utils.image_normalize(imageio.imread(io.BytesIO(payload)))
            model_input = self.utils.image_crop(self.utils.image_resize(decoded, max_dim=self.config["max_dim"], min_dim=self.config["min_dim"]), [224, 224])
            record.update(kind="image", matched_image_ids=self.by_bytes.get(record["payload_sha256"], []),
                          decoded_pixels=tensor(decoded), model_input=tensor(model_input))
            return record, payload, model_input
        text = payload.decode("utf-8")
        with self.lock:
            tokens = self.clip_text.tokenize(self.tokenizer, text)
        record.update(kind="text", text=text, token_ids=tokens.tolist(), model_input=tensor(tokens))
        return record, payload, tokens


# @author Vajihe Ansari
# @version 1.0.0
class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/health":
            return self.reply(404, b'{"error":"Not found"}')
        response = {**self.server.audit.health, "evaluation_audit": {"transparent": True, "output": str(self.server.audit.root)}}
        self.reply(200, json.dumps(response).encode("utf-8"))

    def do_POST(self):
        if self.path not in ("/extract/clip_image", "/extract/clip_text"):
            return self.reply(404, b'{"error":"Not found"}')
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= 64 * 1024 * 1024:
            return self.reply(413, b'{"error":"Invalid request size"}')
        body = self.rfile.read(length)
        target = self.server.audit.root / (datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f") + "_" + uuid.uuid4().hex[:8])
        target.mkdir()
        (target / "request.form").write_bytes(body)
        record = {}
        try:
            try:
                record, payload, model_input = self.server.audit.observe(self.path, body)
                if payload is not None:
                    (target / "payload.bin").write_bytes(payload)
                if model_input is not None:
                    np.save(target / "model-input.npy", model_input, allow_pickle=False)
            except Exception as error:
                # Observation failure must not change production request semantics.
                record = {"endpoint": self.path, "observation_error": f"{type(error).__name__}: {error}"}
            request = urllib.request.Request(self.server.audit.upstream + self.path, body,
                                            {"Content-Type": self.headers.get("Content-Type", "application/x-www-form-urlencoded")})
            try:
                response = urllib.request.urlopen(request, timeout=600)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                result = response.read()
                status, content_type = response.status, response.headers.get("Content-Type", "application/json")
            record.update(upstream_status=status, response_bytes=len(result), response_sha256=hashlib.sha256(result).hexdigest(),
                          completed_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
            (target / "response.raw").write_bytes(result)
            save(target / "event.json", record)
            self.reply(status, result, content_type)
        except Exception as error:
            record["forwarding_error"] = f"{type(error).__name__}: {error}"
            save(target / "event.json", record)
            self.reply(503, json.dumps({"error": record["forwarding_error"]}).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--upstream", default="http://127.0.0.1:5007")
    parser.add_argument("--port", type=int, default=5010)
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.drive.upper() != "D:":
        parser.error("Evaluation traces must stay on D:")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.audit = Audit(run, args.upstream)
    print(f"Transparent production transport audit: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
