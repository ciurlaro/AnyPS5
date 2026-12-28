import json
import subprocess
import sys
import zlib
from pathlib import Path

part, count = int(sys.argv[1]), int(sys.argv[2])
tests = json.loads(subprocess.run(["ctest", "--test-dir", "build", "--show-only=json-v1"], capture_output=True, text=True, encoding="utf-8", check=True).stdout)["tests"]
missing = [t["name"] for t in tests if not t.get("command")]
chosen = [i for i, t in enumerate(tests, 1) if zlib.crc32((t["command"][0] if t.get("command") else t["name"]).encode() + t["name"].encode()[:12]) % count == part]
Path("part.txt").write_text("0,0,0," + ",".join(map(str, chosen)) + "\n")
print(f"{len(tests)} tests, {len(chosen)} here, {len(missing)} without a program", missing[:20])
