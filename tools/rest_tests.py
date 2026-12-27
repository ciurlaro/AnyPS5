import json
import os
import re
import subprocess
import sys
from pathlib import Path
import build_mingw_host_only_tests as host_only

build = Path("build").resolve()
root, targets = host_only.read_reply(build)
paths = {os.path.normpath(build / a["path"]): t["name"] for t in targets.values() if t.get("type") == "EXECUTABLE" for a in t.get("artifacts", [])}


def owners():
    tests = json.loads(subprocess.run(["ctest", "--test-dir", str(build), "--show-only=json-v1"], capture_output=True, text=True, check=True).stdout)["tests"]
    return [next((paths[os.path.normpath(token)] for argument in test.get("command", []) for token in re.split(r"[=;,]", argument)
                  if token.startswith("/") and os.path.normpath(token) in paths), None) for test in tests]


if sys.argv[1] == "targets":
    names = sorted({name for name in owners() if name})
    Path("rest.txt").write_text("\n".join(names) + "\n")
    print(len(names), "executables that the parts did not build")
else:
    names = set(Path("rest.txt").read_text().split())
    chosen = [i for i, name in enumerate(owners(), 1) if name in names]
    Path("shard.txt").write_text("0,0,0," + ",".join(map(str, chosen)) + "\n")
    print(len(chosen), "tests")
