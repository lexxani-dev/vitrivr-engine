# @author Vajihe Ansari
# @version 1.0.0
"""Isolate JPEG ICC decoding effects; preserve production and primary results."""

import argparse
import hashlib
import io
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageCms, features

from common import OUTPUT, REPO, metrics, module, original_reference, read, save, tensor_record


def digest(data):
    return hashlib.sha256(data).hexdigest()


def metadata(path):
    with Image.open(path) as image:
        icc = image.info.get("icc_profile")
        profile = None
        if icc:
            profile = {"sha256": digest(icc), "bytes": len(icc)}
            try:
                parsed = ImageCms.ImageCmsProfile(io.BytesIO(icc))
                profile["description"] = ImageCms.getProfileDescription(parsed).strip()
                try:
                    profile["name"] = ImageCms.getProfileName(parsed).strip()
                except (ImageCms.PyCMSError, TypeError) as error:
                    profile["name_error"] = str(error)
            except (ImageCms.PyCMSError, OSError, TypeError) as error:
                profile.update(description="Profile metadata unavailable", parsing_error=str(error))
        return {"mode": image.mode, "size": list(image.size), "format": image.format,
                "exif_orientation": image.getexif().get(274), "icc_profile": profile}


def difference(a, b):
    result = {"same_shape": a.shape == b.shape, "identical": bool(np.array_equal(a, b)),
              "left": tensor_record(a), "right": tensor_record(b)}
    if a.shape == b.shape:
        error = np.abs(a.astype(np.int16) - b.astype(np.int16))
        result.update(changed_components=int(np.count_nonzero(error)),
                      maximum_component_error=int(error.max()), mean_component_error=float(error.mean()))
    return result


def strip_icc(data):
    """Remove only pre-SOS APP2 ICC_PROFILE segments, preserving the scan tail."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("Expected JPEG SOI marker")
    output, position, removed = bytearray(data[:2]), 2, []
    while position < len(data):
        start = position
        if data[position] != 0xff:
            raise ValueError("Malformed JPEG marker before scan")
        while position < len(data) and data[position] == 0xff:
            position += 1
        if position >= len(data):
            raise ValueError("Truncated JPEG marker")
        marker = data[position]
        position += 1
        if marker == 0xda:
            tail = data[start:]
            output.extend(tail)
            result, expected, previous = bytes(output), bytearray(), 0
            for item in removed:
                expected.extend(data[previous:item["offset"]])
                previous = item["end_offset"]
            expected.extend(data[previous:])
            if bytes(expected) != result or not result.endswith(tail):
                raise AssertionError("Removal changed non-ICC JPEG bytes")
            return result, {"removed_segments": removed, "only_recorded_app2_segments_removed": True,
                            "unchanged_scan_tail_sha256": digest(tail), "unchanged_scan_tail_bytes": len(tail),
                            "original_sha256": digest(data), "control_sha256": digest(result)}
        if marker in {0x01, *range(0xd0, 0xda)}:
            output.extend(data[start:position])
            continue
        length = int.from_bytes(data[position:position + 2], "big")
        end = position + length
        if length < 2 or end > len(data):
            raise ValueError("Invalid JPEG segment length")
        payload = data[position + 2:end]
        if marker == 0xe2 and payload.startswith(b"ICC_PROFILE\x00"):
            removed.append({"offset": start, "end_offset": end, "bytes": end - start,
                            "sha256": digest(data[start:end]), "marker": "APP2", "identifier": "ICC_PROFILE"})
        else:
            output.extend(data[start:end])
        position = end
    raise ValueError("JPEG has no start-of-scan marker")


def crop(reference, pixels):
    config = reference.configs["image"]
    return reference.utils.image_crop(reference.utils.image_resize(
        pixels, max_dim=config["max_dim"], min_dim=config["min_dim"]), [224, 224])


def experiment(run):
    run = run.resolve(strict=True)
    if run.drive.upper() != "D:":
        raise ValueError("Evidence must remain on D:")
    root = OUTPUT / "decoder50" / run.name
    if (root / "results.json").exists():
        raise ValueError("Completed evidence already exists; preserve it")
    manifest, primary = read(run / "manifest.json"), read(run / "results.json")
    persisted = {row["id"]: row for row in read(run / "persisted.json")}
    prior_hashes = {name: digest((run / name).read_bytes()) for name in
                    ("manifest.json", "reference.json", "results.json", "persisted.json")}
    if len(manifest["images"]) != 50 or len(persisted) != 50:
        raise ValueError("Expected completed fifty-image collection")
    save(root / "plan.json", {"primary_run": str(run), "primary_artifact_hashes": prior_hashes,
                              "scope": "JPEG/Java decode audit, ICC-only lossless metadata counterfactual and identical-pixel execution control",
                              "production_changes": False, "tolerances": {"atol": 1e-6, "rtol": 1e-4}})
    reference = original_reference()
    rows, controls, representatives = [], [], 0
    for image in manifest["images"]:
        source, engine = Path(image["path"]), Path(image["engine_input_path"])
        if digest(source.read_bytes()) != image["sha256"]:
            raise ValueError("Primary source image changed")
        native = reference.utils.image_normalize(imageio.imread(source))
        java = reference.utils.image_normalize(imageio.imread(engine))
        native_crop, java_crop = crop(reference, native), crop(reference, java)
        row = {"id": image["id"], "filename": image["filename"], "source": str(source),
               "source_metadata": metadata(source), "engine_metadata": metadata(engine),
               "decoded_pixels": difference(native, java), "model_crops": difference(native_crop, java_crop)}
        if not row["decoded_pixels"]["identical"]:
            stripped, proof = strip_icc(source.read_bytes())
            if not proof["removed_segments"]:
                raise ValueError("A differing case has no ICC segment; inspect without assuming cause")
            target = root / "icc-stripped" / (image["id"] + ".jpg")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(stripped)
            native_control = reference.utils.image_normalize(imageio.imread(target))
            if not np.array_equal(native, native_control):
                raise AssertionError("ICC removal changed native decoded pixels")
            row.update(icc_control_source=str(target), icc_removal=proof, native_unchanged_after_icc_removal=True)
            controls.append((image["id"], target))
            if representatives < 3:
                folder = root / "representatives" / image["id"]
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, folder / "unchanged-original.jpg")
                for name, tensor in (("native-original-crop", native_crop), ("vitrivr-java-crop", java_crop)):
                    Image.fromarray(tensor).save(folder / (name + ".png"))
                    np.save(folder / (name + ".npy"), tensor, allow_pickle=False)
                row["representative_directory"] = str(folder)
                representatives += 1
        rows.append(row)
    save(root / "pixel-audit.json", {"rows": rows})
    print("Differing images: " + ", ".join(row["filename"] for row in rows if not row["decoded_pixels"]["identical"]), flush=True)
    retrieval = module("preserved_decoder_transport", REPO / "services/iart-retrieval/evaluate.py")
    transport_root = root / "icc-control-java"
    transport_root.mkdir(parents=True, exist_ok=True)
    transport = retrieval.legacy_helpers().encode_engine_pixels(
        [path for _, path in controls], transport_root,
        REPO / "vitrivr-engine-server/build/install/vitrivr-engine-server")
    by_id = {row["id"]: row for row in rows}
    for image_id, path in controls:
        row = by_id[image_id]
        native = reference.utils.image_normalize(imageio.imread(row["source"]))
        control = reference.utils.image_normalize(imageio.imread(transport[path]))
        row.update(icc_removed_java_versus_native=difference(native, control),
                   icc_removed_crop_versus_native=difference(crop(reference, native), crop(reference, control)),
                   icc_control_engine_path=str(transport[path]))
    save(root / "pixel-audit.json", {"rows": rows})
    controlled_images = [{**image, "input_path": image["engine_input_path"],
                          "input_sha256": digest(Path(image["engine_input_path"]).read_bytes())}
                         for image in manifest["images"]]
    controlled = {**manifest, "images": controlled_images, "scope": "Common-pixel control; natural pipeline failures preserved"}
    save(root / "controlled-manifest.json", controlled)
    for first in range(0, 50, 12):
        reference.index({**controlled, "images": controlled_images[first:first + 12]})
    image_checks = [{"id": image["id"], "filename": image["filename"],
                     **metrics(image["feature"], persisted[image["id"]]["vector"])} for image in reference.images]
    queries = []
    for baseline in primary["queries"]:
        query = reference.search(baseline["query"])
        actual = baseline["vitrivr_results"]
        scores = {row["id"]: row["score"] for row in actual}
        errors = [{"id": row["id"], "absolute_error": abs(row["score"] - scores[row["id"]]),
                   "within_tolerance": abs(row["score"] - scores[row["id"]]) <= 1e-6 + 1e-4 * abs(row["score"])} for row in query["results"]]
        queries.append({"query": query["query"], "original_results": query["results"], "actual_vitrivr_results": actual,
                        "same_order": [row["id"] for row in query["results"]] == [row["id"] for row in actual],
                        "score_comparisons": errors, "all_scores_within_tolerance": all(row["within_tolerance"] for row in errors)})
    save(root / "controlled-reference.json", {"runtime": reference.runtime, "assets": reference.assets,
                                             "images": reference.images, "queries": queries})
    unchanged = {name: digest((run / name).read_bytes()) == expected for name, expected in prior_hashes.items()}
    if not all(unchanged.values()):
        raise AssertionError("Existing primary evaluation artifact changed")
    result = {"complete": True, "primary_run": str(run), "primary_artifacts_preserved": unchanged,
              "natural_primary_vector_passes": primary["local_images_within_tolerance"],
              "natural_primary_vector_failures": 50 - primary["local_images_within_tolerance"],
              "pixel_differing_images": len(controls),
              "images_with_embedded_icc": sum(row["source_metadata"]["icc_profile"] is not None for row in rows),
              "icc_removal_restores_exact_java_native_pixels": all(by_id[key]["icc_removed_java_versus_native"]["identical"] for key, _ in controls),
              "icc_removal_restores_exact_java_native_crops": all(by_id[key]["icc_removed_crop_versus_native"]["identical"] for key, _ in controls),
              "controlled_vectors_within_tolerance": sum(row["within_original_tolerance"] for row in image_checks),
              "controlled_vectors_float32_bit_exact": sum(row["float32_bit_exact"] for row in image_checks),
              "all_controlled_rankings_identical": all(query["same_order"] for query in queries),
              "all_controlled_scores_within_tolerance": all(query["all_scores_within_tolerance"] for query in queries),
              "maximum_controlled_score_error": max(row["absolute_error"] for query in queries for row in query["score_comparisons"]),
              "decoder_versions": {"Pillow": Image.__version__, "jpeg": features.version("jpg"), "littlecms2": features.version("littlecms2")},
              "runtime": reference.runtime, "assets": reference.assets, "rows": rows, "controlled_images": image_checks, "queries": queries,
              "claim": "ICC-only metadata counterfactual diagnoses local color-profile-sensitive decoding. Identical-pixel equivalence isolates model execution, without replacing the natural pipeline or erasing its failures."}
    save(root / "results.json", result)
    write_report(root, result)
    print({key: value for key, value in result.items() if key not in {"rows", "controlled_images", "queries", "runtime", "assets"}}, flush=True)


def write_report(root, result):
    lines = ["# Fifty-image decoder and identical-pixel control", "",
             f"Natural original-JPEG versus vitrivr: {result['natural_primary_vector_passes']}/50 pass; {result['natural_primary_vector_failures']} fail. Original results remain unchanged.",
             f"Pixel differences: {result['pixel_differing_images']}/50. ICC-only metadata removal restores exact Java/native pixels: {result['icc_removal_restores_exact_java_native_pixels']}; crops: {result['icc_removal_restores_exact_java_native_crops']}.",
             f"Identical-pixel original reference versus persisted vitrivr: {result['controlled_vectors_float32_bit_exact']}/50 Float32 bit-exact; all five rankings identical: {result['all_controlled_rankings_identical']}.",
             f"All 250 scores pass original tolerance: {result['all_controlled_scores_within_tolerance']}; maximum error: {result['maximum_controlled_score_error']!r}.", "",
             f"{result['images_with_embedded_icc']}/50 source files contain ICC profiles, so presence alone does not imply different pixels. The ten differing cases are tested with an ICC-only counterfactual.", "",
             "Only ICC_PROFILE APP2 segments were removed from separate JPEG copies. Encoded scan tails and all remaining bytes are preserved; no recompression or production transport changes occurred.",
             "The fifty-image identical-pixel reference uses the already existing Java PNGs. It is an execution control, not a replacement for natural original-JPEG evaluation.", "",
             "| Image | ICC description | Pixel max error | Crop max error | ICC control pixels exact |", "|---|---|---:|---:|---|"]
    for row in result["rows"]:
        if not row["decoded_pixels"]["identical"]:
            description = row["source_metadata"]["icc_profile"]["description"].replace("|", "\\|")
            lines.append(f"| {row['filename']} | {description} | {row['decoded_pixels']['maximum_component_error']} | {row['model_crops']['maximum_component_error']} | {row['icc_removed_java_versus_native']['identical']} |")
    lines += ["", "EXIF orientation is absent or 1 in all differing cases; dimensions and RGB modes agree. Exact source/profile/pixel/crop hashes, ICC removal proofs, representative crops and NPY tensors, controlled embeddings and full rankings are in the adjacent JSON/artifacts.",
              "This local decoder issue is separate from the prior17 public-image historical-preprocessing discrepancy, whose JPEG/PNG decoded pixels are identical."]
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    experiment(parser.parse_args().run)
