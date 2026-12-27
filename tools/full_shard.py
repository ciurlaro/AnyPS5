import json
import os
import re
import subprocess
import sys
import zlib
from pathlib import Path
import build_mingw_host_only_tests as host_only


def tests_of(build):
    return json.loads(subprocess.run(["ctest", "--test-dir", str(build), "--show-only=json-v1"], capture_output=True, text=True, check=True).stdout)["tests"]


def values(test, name):
    value = next((p["value"] for p in test.get("properties", []) if p["name"] == name), [])
    return value if isinstance(value, list) else [value]


def plan(build, shard, count):
    root, targets = host_only.read_reply(build)
    executables = {t["name"]: t for t in targets.values() if t.get("type") == "EXECUTABLE"}
    paths = {os.path.normpath(build / a["path"]): name for name, t in executables.items() for a in t.get("artifacts", [])}
    tests = tests_of(build)
    owners = []
    for test in tests:
        found = []
        for argument in test.get("command", []):
            for token in re.split(r"[=;,]", argument):
                name = paths.get(os.path.normpath(token)) if token.startswith("/") else None
                if name and name not in found:
                    found.append(name)
        owners.append(found)
    direct = {found[0] for found in owners if found}
    chosen = [i for i, (test, found) in enumerate(zip(tests, owners)) if zlib.crc32((found[0] if found else test["name"]).encode()) % count == shard]
    required = {fixture for i in chosen for fixture in values(tests[i], "FIXTURES_REQUIRED")}
    extra = [i for i, test in enumerate(tests) if required & {*values(test, "FIXTURES_SETUP"), *values(test, "FIXTURES_CLEANUP")}]
    needed = {name for i in {*chosen, *extra} for name in owners[i]} | (set(executables) - direct)
    needed |= {t["name"] for t in targets.values() if t.get("type") in ("SHARED_LIBRARY", "MODULE_LIBRARY")}
    return tests, chosen, sorted(needed)


def main():
    build, shard, count = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3])
    tests, chosen, needed = plan(build, shard, count)
    print(f"tests {len(tests)}, this shard {len(chosen)}, targets {len(needed)}", flush=True)
    Path("shard.txt").write_text("0,0,0," + ",".join(str(i + 1) for i in chosen) + "\n")
    Path("targets.txt").write_text("\n".join(needed) + "\n")


if __name__ == "__main__":
    main()
