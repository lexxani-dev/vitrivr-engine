# @author Vajihe Ansari
# @version 1.0.0
"""Extend the existing local comparison with original-CLIP sentence retrieval."""

import argparse
import importlib.util
import json
import math
import mimetypes
from pathlib import Path
import sys
import threading
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True

import evaluate


ATOL, RTOL = 1e-6, 1e-4


def tagging_module():
    path = Path(__file__).parents[1] / "iart-comparison/serve.py"
    spec = importlib.util.spec_from_file_location("completed_iart_tagging_demo", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tagging = tagging_module()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def request(url, payload=None):
    # Same transport helper already used by the engine end-to-end harness.
    return evaluate.request_json(url, payload, timeout=600)


# @author Vajihe Ansari
# @version 1.0.0
class SemanticRetrieval:
    def __init__(self, run, base, schema, reference_url):
        self.run, self.base, self.schema = run, base, schema
        self.reference_url = reference_url.rstrip("/")
        self.manifest = read(run / "manifest.json")
        self.lock = threading.Lock()
        config = read(run / "schema.json")["schemas"][schema]
        files = tagging.postgres(
            f"SELECT COALESCE(json_agg(x),'[]') FROM (SELECT retrievableid::text,path FROM {schema}.descriptor_file) x",
            config, "vitrivr-postgres",
        )
        database = {Path(item["path"]).resolve(): item["retrievableid"] for item in files}
        self.images, self.ids, self.paths = {}, {}, {}
        for image in self.manifest["images"]:
            path = Path(image["path"]).resolve(strict=True)
            if tagging.sha256(path) != image["sha256"] or path not in database:
                raise ValueError("Semantic image collection changed or is not indexed")
            image_id = str(image["id"])
            self.images[image_id] = image
            self.ids[database[path]] = image_id
            self.paths[image_id] = path
        self.original = request(self.reference_url + "/health")
        self.embedding = request(config["fields"]["iartclip"]["parameters"]["host"].rstrip("/") + "/health")
        if self.original["indexer_revision"] != tagging.REVISION or self.embedding["indexer_revision"] != tagging.REVISION:
            raise ValueError("Both semantic paths must use the pinned original indexer revision")
        assets = {name: value["sha256"] for name, value in self.embedding["assets"].items()}
        if self.original["assets"] != assets or self.original["image_count"] != len(self.images):
            raise ValueError("Semantic reference uses different original assets or collection")
        if self.original["runtime"]["redis_run_id"] == self.embedding["runtime"]["redis_run_id"]:
            raise ValueError("Use separate original-reference and implementation RedisAI servers")
        reference = read(run / "reference.json")
        if not reference.get("complete"):
            raise ValueError("Independent semantic reference run is incomplete")
        for image in reference["images"]:
            common = self.images[image["id"]]
            if image["source_sha256"] != common["sha256"] or image["input_sha256"] != common["input_sha256"]:
                raise ValueError("Original and vitrivr inference inputs differ")

    def status(self):
        return {
            "available": True, "indexer_revision": tagging.REVISION,
            "collection_count": len(self.images), "embedding_dimension": 512,
            "model_identity": {
                "name": self.embedding["model_identity"], "assets": self.original["assets"],
                "reference": self.original["runtime"], "implementation": self.embedding["runtime"],
            },
            "query_examples": self.manifest["queries"],
            "notes": [
                "Semantic mode embeds complete sentences and searches compatible original iART image vectors using cosine similarity.",
                "The original reference and vitrivr use the same bounded collection and separate RedisAI servers. Classifier tags are not queried.",
                "Vitrivr reuses its existing CLIP analyser, FloatVectorDescriptor(512), PostgreSQL cosine search and REST query pipeline.",
                "Displayed cosine = 2 × existing vitrivr normalized score − 1; result ordering is unchanged.",
                *self.manifest.get("notes", []),
                "Original models/preprocessing/tokenization remain unchanged. Licensing permissions remain unresolved; no push.",
            ],
        }

    def result(self, image_id, score, rank, **extra):
        if image_id not in self.images or not math.isfinite(score):
            raise ValueError("Invalid semantic result")
        return {"id": image_id, "filename": self.images[image_id]["filename"],
                "image_url": "/semantic-images/" + image_id, "score": score, "rank": rank, **extra}

    def search(self, query, limit):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Enter a nonempty natural-language sentence")
        if len(query.encode("utf-8")) > 65536:
            raise ValueError("Query exceeds the local transport limit")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= len(self.images):
            raise ValueError("limit must be within the shared collection size")
        with self.lock:
            original = request(self.reference_url + "/search", {"query": query, "limit": limit})
            raw = evaluate.query_engine(self.base, self.schema, query, limit)
        left = [self.result(item["id"], float(item["score"]), index)
                for index, item in enumerate(original["results"], start=1)]
        right = [self.result(self.ids[item["id"]], 2.0 * float(item["score"]) - 1.0, index,
                             normalized_score=float(item["score"])) for index, item in enumerate(raw, start=1)]
        by_id = {item["id"]: item["score"] for item in right}
        shared = [(item["score"], by_id[item["id"]]) for item in left if item["id"] in by_id]
        same_set = {item["id"] for item in left} == set(by_id)
        return {
            "query": query, "measure": "cosine_similarity", "collection_count": len(self.images),
            "original": left, "vitrivr": right,
            "comparison": {
                "same_order": [item["id"] for item in left] == [item["id"] for item in right],
                "same_images": same_set,
                "max_score_delta": max((abs(a - b) for a, b in shared), default=0.0),
                "tolerance_pass": same_set and all(abs(a - b) <= ATOL + RTOL * abs(a) for a, b in shared),
                "atol": ATOL, "rtol": RTOL,
            },
            "notes": ["This is embedding retrieval, not tag/metadata matching.",
                      "The original 77-token context/truncation behavior is preserved."],
        }


# @author Vajihe Ansari
# @version 1.0.0
class Handler(tagging.Handler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/semantic/status":
            return self.send_json(200, self.server.semantic.status())
        if path.startswith("/semantic-images/"):
            image = self.server.semantic.paths.get(unquote(path.removeprefix("/semantic-images/")))
            if image:
                return self.send_bytes(200, image.read_bytes(), mimetypes.guess_type(image.name)[0] or "application/octet-stream")
            return self.send_json(404, {"error": "Image is not in the bounded semantic collection"})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/semantic/search":
            return self.send_json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024 * 1024:
                return self.send_json(413, {"error": "Invalid request size"})
            payload = json.loads(self.rfile.read(length))
            result = self.server.semantic.search(payload.get("query"), payload.get("limit", len(self.server.semantic.images)))
            self.send_json(200, result)
        except (ValueError, TypeError) as error:
            self.send_json(400, {"error": str(error)})
        except Exception as error:
            self.send_json(503, {"error": f"Semantic retrieval unavailable: {error}"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--port", type=int, default=5090)
    parser.add_argument("--reference-url", default="http://127.0.0.1:5008")
    parser.add_argument("--tag-run", type=Path, default=Path("D:/vitrivr-iart/tests/20261112_194233_406408"))
    parser.add_argument("--tag-reference", type=Path, default=Path("D:/vitrivr-iart/comparison/reference.json"))
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.drive.upper() != "D:":
        parser.error("Generated runtime state must stay on drive D:")
    process, base, schema = evaluate.start_engine(run)
    try:
        semantic = SemanticRetrieval(run, base, schema, args.reference_url)
        data, images = tagging.load_dataset(args.tag_run, args.tag_reference,
                                            Path("D:/vitrivr-iart/sha256-inventory.json"), "vitrivr-postgres")
        data["run"]["semantic_retrieval_available"] = True
        data["run"]["notes"] = [note for note in data["run"]["notes"] if not note.startswith("Semantic retrieval requires")]
        data["run"]["notes"].append("Tag mode searches labels; the separate Semantic CLIP mode embeds complete sentences.")
        server = tagging.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
        server.semantic, server.data, server.image_paths = semantic, data, images
        print(f"Semantic iART / vitrivr demo: http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        evaluate.stop_engine(process, run)


if __name__ == "__main__":
    main()
