#!/usr/bin/env python3
"""Check frozen adopted image bytes against final HTML browser evidence. No network."""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import unquote_to_bytes


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None


def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _data_bytes(url):
    header, payload = url.split("#", 1)[0].split(",", 1)
    if re.search(r";base64(?:;|$)", header, re.I):
        return base64.b64decode(re.sub(r"\s", "", payload), validate=True)
    return unquote_to_bytes(payload)


def _inside(path, root):
    value = path.resolve()
    if not value.is_relative_to(root):
        raise ValueError("path escapes projectRoot: " + str(path))
    return value


def verify(manifest_path, html_path, runtime_path=None):
    """Return a JSON-safe report; passed requires complete same-HTML browser evidence.

    Manifest source files are frozen before HTML substitution. Runtime observations
    are collected by collect-asset-usage.js; synthetic JSON only tests this logic.
    """
    report = {"schemaVersion": 1, "status": "static-only", "passed": False,
              "htmlSha256": None, "manifestSha256": None, "checks": [], "issues": [],
              "boundary": ["Static checks and synthetic runtime JSON are not browser execution.",
                           "Browser evidence is caller-supplied; it must come from the stated navigation and actual response bodies.",
                           "Byte adoption and basic display checks do not prove artistic fidelity, no overlap/clipping, user acceptance, or all interaction states.",
                           "Inline SVG and CSS-native shapes are outside this adopted-image manifest."]}

    def issue(code, message, asset_id=None, use_index=None, severity="error"):
        item = {"code": code, "message": message, "severity": severity}
        if asset_id is not None:
            item["assetId"] = asset_id
        if use_index is not None:
            item["useIndex"] = use_index
        report["issues"].append(item)

    def finish():
        failed = any(item["severity"] == "error" for item in report["issues"])
        all_passed = bool(report["checks"]) and all(item["status"] == "passed" for item in report["checks"])
        report["status"] = "failed" if failed else "passed" if runtime_path is not None and all_passed else "static-only"
        report["passed"] = report["status"] == "passed"
        return report

    try:
        manifest_file = Path(manifest_path).resolve()
        manifest_bytes = manifest_file.read_bytes()
        report["manifestSha256"] = _sha(manifest_bytes)
        manifest = json.loads(manifest_bytes)
        if not isinstance(manifest, dict) or type(manifest.get("schemaVersion")) is not int or manifest["schemaVersion"] != 1:
            raise ValueError("manifest schemaVersion must be 1")
        root_value = manifest.get("projectRoot", ".")
        if not isinstance(root_value, str) or not root_value or "://" in root_value:
            raise ValueError("projectRoot must be a local directory")
        root = (manifest_file.parent / root_value).resolve()
        if not root.is_dir():
            raise ValueError("projectRoot must exist")
        _inside(manifest_file, root)
        html_file = _inside(Path(html_path), root)
        report["htmlSha256"] = _sha(html_file.read_bytes())
        report["projectRoot"] = str(root)
        report["htmlPath"] = str(html_file)
        assets = manifest.get("assets")
        if not isinstance(assets, list) or not assets:
            raise ValueError("manifest assets must be a non-empty array")
        ids = set()
        for asset in assets:
            if not isinstance(asset, dict) or not isinstance(asset.get("id"), str) or not asset["id"].strip() or asset["id"] in ids:
                raise ValueError("each asset needs a unique non-empty id")
            ids.add(asset["id"])
            path = asset.get("path")
            if not isinstance(path, str) or not path or re.match(r"^[a-z][a-z0-9+.-]*:", path, re.I):
                raise ValueError("asset path must name a local file within projectRoot")
            if not _hash(asset.get("sha256")):
                raise ValueError("each asset needs a SHA-256 frozen before adoption")
            uses = asset.get("uses")
            if not isinstance(uses, list) or not uses:
                raise ValueError("each adopted asset needs at least one use")
            for use in uses:
                if not isinstance(use, dict) or not isinstance(use.get("selector"), str) or not use["selector"].strip():
                    raise ValueError("each use needs a non-empty selector")
                if use.get("property") not in ("src", "background-image"):
                    raise ValueError("use property must be src or background-image")
                if not _positive_int(use.get("expectedMatches", 1)):
                    raise ValueError("expectedMatches must be a positive integer")
                if "state" in use and (not isinstance(use["state"], str) or not use["state"].strip()):
                    raise ValueError("state must be a non-empty string when present")
                bi = use.get("backgroundIndex", 0)
                if not isinstance(bi, int) or isinstance(bi, bool) or bi < 0:
                    raise ValueError("backgroundIndex must be a non-negative integer")
            check = {"kind": "source", "assetId": asset["id"], "path": path,
                     "expectedSha256": asset["sha256"].lower(), "actualSha256": None, "status": "failed"}
            report["checks"].append(check)
            try:
                asset_path = _inside(root / path, root)
                check["actualSha256"] = _sha(asset_path.read_bytes())
                if check["actualSha256"] != check["expectedSha256"]:
                    issue("source-content-drift", "Adopted source bytes changed after manifest freeze.", asset["id"])
                else:
                    check["status"] = "passed"
            except (OSError, ValueError) as exc:
                issue("source-unreadable", str(exc), asset["id"])
    except (OSError, ValueError, TypeError) as exc:
        issue("invalid-project-input", str(exc))
        return finish()

    snapshots = []
    if runtime_path is None:
        issue("runtime-not-provided", "Only source bytes and final HTML hash were checked; browser use remains unverified.", severity="warning")
    else:
        try:
            runtime_file = _inside(Path(runtime_path), root)
            runtime = json.loads(runtime_file.read_bytes())
            if not isinstance(runtime, dict):
                raise ValueError("runtime must be an object")
            snapshots = runtime.get("snapshots", [runtime])
            if not isinstance(snapshots, list) or not snapshots or any(not isinstance(s, dict) for s in snapshots):
                raise ValueError("runtime snapshots must be a non-empty array of collector objects")
            for snapshot_index, snapshot in enumerate(snapshots):
                if type(snapshot.get("schemaVersion")) is not int or snapshot["schemaVersion"] != 1 or snapshot.get("evidenceKind") != "browser" or snapshot.get("collector") != "collect-asset-usage/1":
                    raise ValueError("runtime requires browser evidence from collect-asset-usage/1")
                if not isinstance(snapshot.get("observations"), list):
                    raise ValueError("runtime observations must be an array")
                if not isinstance(snapshot.get("documentUrl"), str) or not snapshot["documentUrl"]:
                    raise ValueError("runtime documentUrl is required")
                if snapshot.get("htmlSha256") != report["htmlSha256"]:
                    issue("runtime-html-mismatch", "Runtime evidence is not bound to these final HTML bytes (snapshot %d)." % snapshot_index)
                if snapshot.get("manifestSha256") != report["manifestSha256"]:
                    issue("runtime-manifest-mismatch", "Runtime evidence is not bound to this frozen manifest (snapshot %d)." % snapshot_index)
                if snapshot.get("htmlBindingVerified") is not True:
                    issue("html-response-unverified", "Final document body was not fingerprinted from this browser navigation.", severity="warning")
        except (OSError, ValueError, TypeError) as exc:
            issue("invalid-runtime-input", str(exc))
            return finish()

    for asset in assets:
        for use_index, use in enumerate(asset["uses"]):
            check = {"kind": "usage", "assetId": asset["id"], "useIndex": use_index,
                     "selector": use["selector"], "property": use["property"], "state": use.get("state"),
                     "expectedSha256": asset["sha256"].lower(), "status": "unverified", "targets": []}
            report["checks"].append(check)
            candidates = []
            for snapshot in snapshots:
                if use.get("state") is not None and snapshot.get("state") != use["state"]:
                    continue
                observations = [entry for entry in snapshot["observations"] if isinstance(entry, dict) and entry.get("assetId") == asset["id"] and entry.get("useIndex") == use_index]
                if len(observations) > 1:
                    issue("duplicate-usage-observation", "A snapshot contains duplicate observations for this use.", asset["id"], use_index)
                if observations:
                    candidates.append((snapshot, observations[-1]))
            if not candidates:
                check["status"] = "not-checked" if use.get("state") is not None else "unverified"
                issue("state-not-checked" if use.get("state") else "usage-not-collected", "No browser observation for this adopted location and state.", asset["id"], use_index, "warning")
                continue
            # Each state uses its final observation. Do not merge element evidence across snapshots.
            snapshot, observation = candidates[-1]
            if observation.get("selector") != use["selector"] or observation.get("property") != use["property"] or observation.get("state") != snapshot.get("state"):
                check["status"] = "failed"
                issue("usage-contract-mismatch", "Observed selector/property/state does not match the manifest.", asset["id"], use_index)
                continue
            if observation.get("collectionIssue"):
                issue("usage-collection-unverified", str(observation["collectionIssue"]), asset["id"], use_index, "warning")
                continue
            if not _positive_int(observation.get("matchCount")) or observation["matchCount"] != use.get("expectedMatches", 1):
                check["status"] = "failed"
                issue("selector-match-count", "Selector matched %r; expected %d." % (observation.get("matchCount"), use.get("expectedMatches", 1)), asset["id"], use_index)
                continue
            targets = observation.get("targets")
            if not isinstance(targets, list) or len(targets) != observation["matchCount"]:
                check["status"] = "failed"
                issue("incomplete-target-evidence", "Target evidence count differs from selector matchCount.", asset["id"], use_index)
                continue
            statuses = []
            for target_index, target in enumerate(targets):
                item = {"index": target_index, "status": "unverified"}
                check["targets"].append(item)
                if not isinstance(target, dict):
                    issue("target-unverified", "Invalid target evidence.", asset["id"], use_index, "warning")
                    statuses.append(item["status"])
                    continue
                resource = target.get("resource")
                item.update({"src": target.get("src"), "currentSrc": target.get("currentSrc"), "box": target.get("box"), "visible": target.get("visible"), "loaded": target.get("loaded"), "resource": resource})
                box = target.get("box")
                if target.get("collectionIssue"):
                    issue("target-unverified", str(target["collectionIssue"]), asset["id"], use_index, "warning")
                elif target.get("visible") is not True or not isinstance(box, dict) or any(not _finite(box.get(key)) for key in ("x", "y", "width", "height")) or box["width"] <= 0 or box["height"] <= 0:
                    issue("hidden-or-empty-target", "Adopted location has no verified visible display box.", asset["id"], use_index, "warning")
                elif target.get("loaded") is not True:
                    issue("resource-not-loaded", "Image loading was not verified in this browser snapshot.", asset["id"], use_index, "warning")
                elif not isinstance(resource, dict) or resource.get("evidenceSource") not in ("browser-response", "data-uri-bytes") or not _hash(resource.get("sha256")) or not _positive_int(resource.get("byteLength")):
                    issue("resource-bytes-unverified", "No actual loaded response or data URI byte fingerprint.", asset["id"], use_index, "warning")
                elif resource.get("responseLoaded") is not True:
                    issue("response-not-loaded", "The actual response body did not complete loading.", asset["id"], use_index, "warning")
                elif not isinstance(resource.get("url"), str) or not resource["url"]:
                    issue("resource-url-unverified", "The actual resource URL is missing.", asset["id"], use_index, "warning")
                elif resource["evidenceSource"] == "data-uri-bytes" and not resource["url"].lower().startswith("data:"):
                    issue("resource-bytes-unverified", "Data URI byte evidence requires a data: resource URL.", asset["id"], use_index, "warning")
                elif resource["url"].lower().startswith("data:") and resource["evidenceSource"] != "data-uri-bytes":
                    issue("resource-bytes-unverified", "A data URI must be decoded directly, not labelled as a network response.", asset["id"], use_index, "warning")
                elif use["property"] == "src" and (not target.get("currentSrc") or resource.get("url") != target["currentSrc"]):
                    issue("current-src-unverified", "The fingerprint must belong to currentSrc, including srcset selection.", asset["id"], use_index, "warning")
                elif use["property"] == "background-image" and (not isinstance(target.get("backgroundUrls"), list) or len(target["backgroundUrls"]) <= use.get("backgroundIndex", 0) or resource.get("url") != target["backgroundUrls"][use.get("backgroundIndex", 0)]):
                    issue("background-url-unverified", "The fingerprint must belong to the selected computed background URL.", asset["id"], use_index, "warning")
                elif resource["sha256"].lower() != asset["sha256"].lower():
                    item["status"] = "failed"
                    issue("adopted-bytes-mismatch", "Final HTML location still uses different image bytes.", asset["id"], use_index)
                elif snapshot.get("htmlBindingVerified") is not True:
                    issue("usage-html-unverified", "This use has no verified final-document response fingerprint.", asset["id"], use_index, "warning")
                else:
                    item["status"] = "passed"
                    if resource["evidenceSource"] == "data-uri-bytes":
                        try:
                            decoded = _data_bytes(resource["url"])
                            if _sha(decoded) != resource["sha256"].lower() or len(decoded) != resource["byteLength"]:
                                raise ValueError("Decoded data URI differs from reported body fingerprint.")
                        except (ValueError, TypeError) as exc:
                            item["status"] = "failed"
                            issue("data-uri-body-mismatch", str(exc), asset["id"], use_index)
                statuses.append(item["status"])
            check["status"] = "failed" if "failed" in statuses else "passed" if statuses and all(s == "passed" for s in statuses) else "unverified"
    return finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("html")
    parser.add_argument("--runtime")
    parser.add_argument("--output")
    args = parser.parse_args()
    report = verify(args.manifest, args.html, args.runtime)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0 if report["status"] == "passed" else 1 if report["status"] == "failed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
