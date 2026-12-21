import hashlib
import json
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError
    return obj


def compare_libc_results(result, meta):
    if set(result) != {"fixture", "module", "replay", "cases"}:
        return False
    if result["fixture"] != "3e0d7ee1528b3bd542a45043e3362160ffa6c039fbde8b7a5fab1eee526f7fb1":
        return False
    for field in ("module", "replay"):
        if not re.fullmatch("[a-f0-9]{64}", meta[field]) or result[field] != meta[field]:
            return False
    rows = result["cases"]
    ids = [row["id"] for row in rows]
    if hashlib.sha256(json.dumps(ids).encode()).hexdigest() != "529474bb974d009df93230372cb316d1f09caae7f160eaea5d0f29447eba6039":
        return False
    return all(type(r["exit"]) is int and r == dict(id=r["id"], outcome="passed", exit=0) for r in rows)


def summarize_native_evidence(folder, platform):
    if folder.is_symlink() or {p.name for p in folder.iterdir()} != {"run.json", "audit.log", "audit.xml", "libc.json"}:
        return False
    data = {}
    for p in folder.iterdir():
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 262144:
            return False
        data[p.name] = p.read_text(encoding="utf-8")
    meta = json.loads(data["run.json"], object_pairs_hook=unique)
    expected = {k: os.environ[k] for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "PR_NUMBER", "PR_HEAD", "BASE_SHA", "PRODUCER_SHA")}
    expected.update(RUNNER_OS=platform, RUNNER_ARCH="X64", tree=os.environ["EXPECTED_TREE"])
    if set(meta) != set(expected) | {"module", "replay", "audit_exit", "libc_exit"}:
        return False
    if any(meta[k] != v for k, v in expected.items()):
        return False
    if any(type(meta[k]) is not int or meta[k] != 0 for k in ("audit_exit", "libc_exit")):
        return False
    xml = data["audit.xml"]
    if "<!" in xml:
        return False
    suite = ET.fromstring(xml)
    if suite.tag != "testsuite" or suite.get("tests") != "1" or any(suite.get(k, "0") != "0" for k in ("disabled", "skipped", "failures", "errors")):
        return False
    case, = suite.findall("testcase")
    if case.get("name") != "guest_import_audit" or case.get("status") != "run" or any(c.tag in ("failure", "error", "skipped") for c in case):
        return False
    lines = [s.strip() for s in data["audit.log"].splitlines() if "guest_import_audit" in s]
    if len(lines) != 2:
        return False
    start = re.fullmatch(r"Start +(\d+): guest_import_audit", lines[0])
    if not start or not re.fullmatch(r"1/1 Test +#" + start[1] + r": guest_import_audit [ .]+Passed +[0-9.]+ sec", lines[1]):
        return False
    return compare_libc_results(json.loads(data["libc.json"], object_pairs_hook=unique), meta)


def main():
    valid = os.environ.get("MATRIX_RESULT") == "success" and os.environ["GITHUB_RUN_ATTEMPT"] == "1"
    root = Path("evidence")
    platforms = ("Linux", "Windows")
    valid = valid and root.is_dir() and {p.name for p in root.iterdir()} == {"evidence-" + p for p in platforms}
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print("### Fork diagnostic only · no upstream PR credit", file=summary)
        for platform in platforms:
            try:
                ok = summarize_native_evidence(root / ("evidence-" + platform), platform)
            except (OSError, TypeError, ValueError, KeyError, RecursionError, ET.ParseError):
                ok = False
            print(platform, "— import audit and 44 libc records matched" if ok else "— incomplete or inconsistent evidence", file=summary)
            valid = valid and ok
        print("Pair matched" if valid else "Pair withheld", file=summary)
    return int(not valid)


if __name__ == "__main__":
    sys.exit(main())
