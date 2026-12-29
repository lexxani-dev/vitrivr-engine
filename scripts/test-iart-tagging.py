# @author Vajihe Ansari
# @version 1.0.0
"""Check original iART plugin output against vitrivr's persisted descriptors.

Run on Windows after starting the original iART bridge and PostgreSQL container.
The default manifest contains the eight art images used in the earlier tagging
development. --images accepts a JSON array of paths relative to example/demo-images.
All generated configurations, input transport PNGs and reports go to drive D:.
"""

import argparse
import base64
from collections import Counter, defaultdict
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "example" / "demo-images"
REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
CLASSIFIERS = (
    "IconclassCLIPClassifier",
    "IconclassLSTMClassifier",
    "KaggleResnetClassifier",
    "IMet2020ResnetClassifier",
    "ImageNetResnetClassifier",
)
THRESHOLDS = (0.001, 0.001, 0.4, 0.25, 0.5)
DEFAULT_IMAGES = (
    "architecture/architecture_01.jpg",
    "architecture/architecture_02.jpg",
    "architecture/architecture_03.jpg",
    "portraits/portraits_01.jpg",
    "landscapes/landscapes_01.jpg",
    "religious/religious_01.jpg",
    "still_life/still_life_01.jpg",
    "iart-demo-10/0008b9eed914318f95351ec4fb5c37d9.jpg",
)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def request_json(url, payload=None, timeout=30, form=False):
    if payload is None:
        request = urllib.request.Request(url)
    elif form:
        request = urllib.request.Request(url, urllib.parse.urlencode(payload).encode("utf-8"))
    else:
        request = urllib.request.Request(
            url,
            json.dumps(payload).encode("utf-8"),
            {"Content-Type": "application/json"},
        )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code} from {url}: {detail}") from error


def wait_for(check, process, timeout, description):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Engine exited while waiting for {description}")
        try:
            result = check()
            if result:
                return result
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(1)
    raise TimeoutError(f"Timed out waiting for {description}")


def postgres_json(sql, username, database):
    command = [
        "docker", "exec", "-e", "PGCLIENTENCODING=UTF8", "vitrivr-postgres",
        "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", username, "-d", database,
        "-tA", "-c", sql,
    ]
    result = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")
    return json.loads(result.stdout)


def stop_engine(process, output):
    if process.poll() is not None:
        return
    try:
        process.stdin.write("stop\n")
        process.stdin.flush()
        process.wait(timeout=20)
    except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
        if process.poll() is None:
            # The process handle is still live. Stop only this test's process tree.
            result = subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True, encoding="utf-8", errors="replace", check=False,
            )
            (output / "engine-stop.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            process.wait(timeout=20)


def encode_engine_pixels(images, output, distribution):
    """Use the same ImageIO decode and lossless PNG transport as ImageContent.

    Directly sending JPEG bytes to Python would compare different JPEG decoders.
    This helper reproduces the normal engine transport without invoking either
    the extractor or its HTTP client, so the later bridge call is independent.
    """
    java_home = os.environ.get("JAVA_HOME")
    java = str(Path(java_home) / "bin" / "java.exe") if java_home else shutil.which("java")
    if not java or not Path(java).is_file():
        raise RuntimeError("A Java runtime is required for the ImageIO transport comparison")
    helper = output / "EncodeIartTestImages.java"
    helper.write_text(
        "import java.nio.file.Files;\n"
        "import java.nio.file.Path;\n"
        "import javax.imageio.ImageIO;\n"
        "public class EncodeIartTestImages {\n"
        "  public static void main(String[] args) throws Exception {\n"
        "    for (int i = 0; i < args.length; i += 2) {\n"
        "      try (var input = Files.newInputStream(Path.of(args[i]));\n"
        "           var output = Files.newOutputStream(Path.of(args[i + 1]))) {\n"
        "        var image = ImageIO.read(input);\n"
        "        if (image == null || !ImageIO.write(image, \"png\", output)) {\n"
        "          throw new IllegalStateException(\"ImageIO failed for \" + args[i]);\n"
        "        }\n"
        "      }\n"
        "    }\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    inputs = output / "transport-png"
    inputs.mkdir()
    command = [java, "-Xms64m", "-Xmx768m", "--class-path", str(distribution / "lib" / "*"), str(helper)]
    encoded = {}
    for index, image in enumerate(images):
        destination = inputs / f"{index + 1:02d}.png"
        command.extend([str(image), str(destination)])
        encoded[image] = destination
    subprocess.run(command, cwd=ROOT, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return encoded


def compare_classifier(filename, classifier, direct, stored, metadata, logged_count):
    context = f"{filename} / {classifier}"
    assert direct["classifier"] == classifier, f"Classifier mismatch for {context}"
    assert direct["indexer_revision"] == REVISION, f"Revision mismatch for {context}"
    assert direct["plugin"] == metadata["plugin"], f"Plugin mismatch for {context}"
    assert str(direct["version"]) == str(metadata["version"]), f"Version mismatch for {context}"
    concepts = direct["concepts"]
    assert direct["count"] == len(concepts), f"Invalid direct count for {context}"
    assert logged_count == len(concepts), f"Engine response count mismatch for {context}"
    assert len(stored) == len(concepts), f"Persisted count mismatch for {context}"
    for position, (expected, actual) in enumerate(zip(concepts, stored)):
        location = f"{context}, position {position}"
        assert actual["position"] == position, f"Position mismatch for {location}"
        assert actual["label"] == expected["label"], f"Label/order mismatch for {location}"
        assert actual["concept_type"] == expected["type"], f"Concept type mismatch for {location}"
        assert actual["classifier"] == classifier, f"Classifier provenance mismatch for {location}"
        assert actual["plugin"] == direct["plugin"], f"Plugin provenance mismatch for {location}"
        assert actual["version"] == str(direct["version"]), f"Version provenance mismatch for {location}"
        assert actual["source_revision"] == REVISION, f"Revision provenance mismatch for {location}"
        assert math.isfinite(expected["score"]), f"Non-finite original score for {location}"
        assert math.isfinite(actual["confidence"]), f"Non-finite stored score for {location}"
        # PostgreSQL REAL and the descriptor use Float32. Compare their exact bits.
        assert struct.pack("<f", actual["confidence"]) == struct.pack("<f", expected["score"]), (
            f"Float32 score mismatch for {location}: {actual['confidence']} versus {expected['score']}"
        )


def markdown(value):
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", "<br>")


def write_report(output, result):
    lines = [
        "# Original iART tagging end-to-end parity test", "",
        f"Passed {len(result['images']) * len(CLASSIFIERS)} image/classifier comparisons.",
        f"Source revision is `{REVISION}`. PostgreSQL schema is `{result['schema']}`.",
        "Original plugin labels, emitted order, types, provenance, and Float32 scores match the persisted descriptors.",
        "The direct comparison uses the same Java ImageIO pixels and PNG transport as the engine.",
        "The test applies no additional thresholds, Top-K truncation, or reranking.",
        "Raw bridge results and database rows are saved beside this report.", "",
        "| Image | Original classifier | Count | Highest score |",
        "|---|---|---:|---:|",
    ]
    for image in result["images"]:
        for classifier, original in image["classifiers"].items():
            highest = max((concept["score"] for concept in original["concepts"]), default=None)
            lines.append(f"| {markdown(image['filename'])} | {classifier} | {original['count']} | {highest} |")
    for image in result["images"]:
        lines.extend(["", "## " + markdown(image["filename"]), ""])
        for classifier, original in image["classifiers"].items():
            lines.extend([
                "### " + classifier, "",
                f"Plugin `{original['plugin']}`, version `{original['version']}`.", "",
                "| Original position | Original label | Type | Score |",
                "|---:|---|---|---:|",
            ])
            for position, concept in enumerate(original["concepts"]):
                lines.append(
                    f"| {position} | {markdown(concept['label'])} | {markdown(concept['type'])} | {concept['score']} |"
                )
            if not original["concepts"]:
                lines.append("| — | No concept passed the original classifier's threshold | — | — |")
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(arguments, output):
    if os.name != "nt":
        raise RuntimeError("This test runner requires Windows and the installed engine .bat launcher")
    names = json.loads(arguments.images.read_text(encoding="utf-8-sig")) if arguments.images else DEFAULT_IMAGES
    assert isinstance(names, (list, tuple)) and names, "Image manifest must be a nonempty JSON array"
    images = [(DATASET / name).resolve(strict=True) for name in names]
    assert all(image.is_file() and image.is_relative_to(DATASET.resolve()) for image in images)
    assert len(set(images)) == len(images), "Image manifest has duplicate paths"
    if not arguments.skip_build:
        with (output / "build.log").open("w", encoding="utf-8") as build_log:
            subprocess.run(
                ["cmd.exe", "/d", "/c", str(ROOT / "gradlew.bat"), ":vitrivr-engine-server:installDist"],
                cwd=ROOT, stdout=build_log, stderr=subprocess.STDOUT, check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
    distribution = ROOT / "vitrivr-engine-server/build/install/vitrivr-engine-server"
    launcher = distribution / "bin/vitrivr-engine-server.bat"
    assert launcher.is_file(), "Install the engine distribution first"
    configuration = ROOT / "example-configs/iart"
    schema = json.loads((configuration / "schema.json").read_text(encoding="utf-8-sig"))
    definition = next(iter(schema["schemas"].values()))
    service = definition["fields"]["iarttags"]["parameters"]["host"].rstrip("/")
    health = request_json(service + "/health")
    assert health["status"] == "ok" and health["indexer_revision"] == REVISION
    classifiers = request_json(service + "/classifiers")
    assert classifiers["indexer_revision"] == REVISION
    metadata = {item["classifier"]: item for item in classifiers["classifiers"]}
    assert set(metadata) == set(CLASSIFIERS), "The bridge must expose all five original classifiers"
    for name, threshold in zip(CLASSIFIERS, THRESHOLDS):
        assert metadata[name]["threshold"] == threshold, f"Original threshold changed for {name}"
    assert metadata["IconclassCLIPClassifier"]["k"] == 25
    write_json(output / "bridge-health.json", health)
    write_json(output / "classifiers.json", classifiers)
    stamp = output.name.replace("-", "_")
    schema_name = "iart_test_" + stamp
    assert re.fullmatch(r"[a-z0-9_]+", schema_name)
    schema["schemas"] = {schema_name: definition}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    schema["api"] = {**schema.get("api", {}), "port": port}
    ingestion = json.loads((configuration / "ingestion.json").read_text(encoding="utf-8-sig"))
    ingestion["schema"] = schema_name
    ingestion["operators"]["enumerator"]["parameters"].update(
        path=str(DATASET),
        regex="(?:" + "|".join(re.escape(str(image)) for image in images) + ")",
        limit=str(len(images)),
    )
    write_json(output / "schema.json", schema)
    write_json(output / "ingestion.json", ingestion)
    write_json(output / "manifest.json", {
        "indexer_revision": REVISION,
        "images": [{"path": str(image), "sha256": hashlib.sha256(image.read_bytes()).hexdigest()} for image in images],
        "classifier_order": CLASSIFIERS,
        "service": service,
    })
    base = f"http://127.0.0.1:{port}/api"
    engine_log = output / "engine.log"
    environment = {**os.environ, "JAVA_OPTS": "-Xms256m -Xmx1536m"}
    with engine_log.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            ["cmd.exe", "/d", "/c", str(launcher), str(output / "schema.json")],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
            text=True, env=environment, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            wait_for(lambda: schema_name in request_json(base + "/schema/list")["schemas"], process, 180, "engine readiness")
            process.stdin.write(schema_name + " init\n")
            process.stdin.flush()
            wait_for(
                lambda: "Successfully initialized schema" in engine_log.read_text(encoding="utf-8", errors="replace"),
                process, 180, "schema initialization",
            )
            job = request_json(base + f"/{schema_name}/index", {"pipelineName": "image"}, form=True)
            print(f"Indexing {len(images)} images with all five original classifiers. Job {job['jobId']}", flush=True)

            def completed():
                text = engine_log.read_text(encoding="utf-8", errors="replace")
                assert "Error during batched extraction" not in text, f"Extraction failed. Inspect {engine_log}"
                status = request_json(base + f"/{schema_name}/index/{job['jobId']}")
                return status if status["executionStatus"] != "RUNNING" else None

            status = wait_for(completed, process, 7200, "image ingestion")
            assert status["executionStatus"] == "COMPLETED", status
            text = engine_log.read_text(encoding="utf-8", errors="replace")
            assert "Error during batched extraction" not in text, "The completed job had an extraction error"
            connection = definition["connection"]["parameters"]
            username, database = connection["username"], connection["database"]
            file_sql = f"SELECT COALESCE(json_agg(x),'[]') FROM (SELECT retrievableid::text,path FROM {schema_name}.descriptor_file ORDER BY path) x"
            files = postgres_json(file_sql, username, database)
            assert len(files) == len(images), f"Expected {len(images)} file records, received {len(files)}"
            assert {Path(item["path"]).resolve() for item in files} == set(images), "Wrong image selection persisted"
            sql = (
                "SELECT COALESCE(json_agg(x),'[]') FROM (SELECT f.path,t.* FROM "
                f"{schema_name}.descriptor_iarttags t JOIN {schema_name}.descriptor_file f USING(retrievableid) "
                "ORDER BY f.path,t.classifier,t.position) x"
            )
            persisted = postgres_json(sql, username, database)
            count = postgres_json(f"SELECT COUNT(*) FROM {schema_name}.descriptor_iarttags", username, database)
            assert count == len(persisted), "Persisted descriptors exist without a corresponding test file"
            write_json(output / "persisted.json", persisted)
        finally:
            stop_engine(process, output)
    logged = re.findall(r"Original iART (\w+) returned (\d+) concepts for ([\w-]+)", text)
    calls = Counter((rid, classifier) for classifier, count, rid in logged)
    counts = {(rid, classifier): int(count) for classifier, count, rid in logged}
    expected_calls = {(item["retrievableid"], classifier) for item in files for classifier in CLASSIFIERS}
    assert set(calls) == expected_calls and all(count == 1 for count in calls.values()), "Missing or repeated classifier call in engine log"
    by_file = {Path(item["path"]).resolve(): item for item in files}
    stored = defaultdict(list)
    for row in persisted:
        stored[(str(row["retrievableid"]), row["classifier"])].append(row)
    transport = encode_engine_pixels(images, output, distribution)
    originals = output / "original-results"
    originals.mkdir()
    result = {"schema": schema_name, "job": status, "indexer_revision": REVISION, "images": []}
    for index, image in enumerate(images, start=1):
        rid = by_file[image]["retrievableid"]
        data_url = "data:image/png;base64," + base64.b64encode(transport[image].read_bytes()).decode("ascii")
        outputs = {}
        for classifier in CLASSIFIERS:
            direct = request_json(service + "/classify", {"classifier": classifier, "image": data_url}, timeout=600)
            write_json(originals / f"{index:02d}-{classifier}.json", direct)
            compare_classifier(image.name, classifier, direct, stored[(rid, classifier)], metadata[classifier], counts[(rid, classifier)])
            outputs[classifier] = direct
            print(f"PASS {image.name} / {classifier}: {direct['count']} persisted concepts", flush=True)
        result["images"].append({"filename": image.name, "path": str(image), "retrievableid": rid, "classifiers": outputs})
    write_json(output / "results.json", result)
    write_report(output, result)
    print(f"All comparisons passed. Report {output / 'report.md'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-build", action="store_true", help="Use the current installed engine distribution")
    parser.add_argument("--images", type=Path, help="JSON array of image paths relative to example/demo-images")
    arguments = parser.parse_args()
    output = Path("D:/vitrivr-iart/tests") / datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output.mkdir(parents=True)
    print(f"Test artifacts {output}", flush=True)
    try:
        run(arguments, output)
    except Exception as error:
        write_json(output / "failure.json", {"error": type(error).__name__, "message": str(error)})
        raise


if __name__ == "__main__":
    main()
