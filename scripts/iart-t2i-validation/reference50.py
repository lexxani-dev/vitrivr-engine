# @author Vajihe Ansari
# @version 1.0.0
"""New independent original reference collection; leaves existing servers intact."""

import argparse
from http.server import ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/iart-investigation"))
from common import original_reference, read, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--port", type=int, default=5011)
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.drive.upper() != "D:" or (run / "reference.json").exists():
        raise ValueError("Use a new D: run; preserve completed reference outputs")
    manifest = read(run / "manifest.json")
    if len(manifest["images"]) != 50:
        raise ValueError("Use the explicit fifty-image collection")
    reference = original_reference()
    for first in range(0, 50, 12):
        reference.index({**manifest, "images": manifest["images"][first:first+12]})
    result = {"complete": False, "indexer_revision": manifest["indexer_revision"],
              "runtime": reference.runtime, "assets": reference.assets,
              "images": reference.images, "queries": []}
    save(run / "reference.json", result)
    for sentence in manifest["queries"]:
        result["queries"].append(reference.search(sentence))
        save(run / "reference.json", result)
    result["complete"] = True
    save(run / "reference.json", result)
    # The original HTTP handler contains only bounded transport/validation; its
    # search method runs the unmodified original text plugin and cosine mapper.
    path = REPO / "services/iart-retrieval/reference.py"
    spec = importlib.util.spec_from_file_location("original_http_transport", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), module.Handler)
    server.reference = reference
    print(f"Independent original50 reference ready: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
