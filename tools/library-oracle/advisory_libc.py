import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from probe_libc import digest, oracle, require


def main():
    require(os.getenv("GITHUB_REPOSITORY") == "ciurlaro/AnyPS5" and os.getenv("GITHUB_REF") == "refs/heads/ci/library-oracle-controls", "fork diagnostic only")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == os.environ["SOURCE_REVISION"], "wrong source")
    subprocess.run([sys.executable, "-B", "tools/library-oracle/test_library_oracle.py"], check=True)
    source = Path("core/libs/prx/libc/src/Strings.cpp")
    original = source.read_bytes()
    change = b"return std::strlen(s);"
    require(original.count(change) == 1, "unexpected strlen body")
    module = Path("build/core/libs/libs/unpatched/libc.prx")
    replay = oracle.default_replay(Path("build"))
    binary_hash = digest(replay)
    pristine = digest(module)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, LIBRARY_ORACLE_CACHE=tmp)
        try:
            for stage in ("clean", "throw"):
                if stage == "throw":
                    source.write_bytes(original.replace(change, b'throw std::runtime_error("");'))
                    subprocess.run(["cmake", "--build", "build", "--parallel", "4", "--target", "libc"], check=True)
                    require(digest(module) != pristine, "unchanged module")
                start = time.monotonic()
                done = subprocess.run([sys.executable, "-B", "tools/library-oracle/check_libc.py", "--build", "build"],
                                      env=env, capture_output=True, text=True, timeout=120)
                print("advisory", stage, done.returncode, round(time.monotonic() - start, 3), digest(module), digest(replay), flush=True)
                print(done.stdout.strip(), flush=True)
                require(not done.stderr, done.stderr)
                data = json.loads(done.stdout)
                fixture = Path(tmp) / "libc.golden.tsv"
                require(data["fixture"] == digest(fixture) == "3e0d7ee1528b3bd542a45043e3362160ffa6c039fbde8b7a5fab1eee526f7fb1", "fixture changed")
                require(data["module"] == digest(module) and data["replay"] == digest(replay) == binary_hash, "artifact mismatch")
                ids = [row.split("\t")[0] for row in fixture.read_text().splitlines() if row.startswith("libc_")]
                require(len(set(ids)) == len(ids) == 44 and [r["id"] for r in data["cases"]] == ids, "case IDs")
                require(done.returncode == int(stage == "throw"), "unexpected exit")
                for row in data["cases"]:
                    key = row["id"]
                    if stage == "throw" and key.startswith("libc_strlen_"):
                        require(row["outcome"] == "failed" and row["exit"] == 0 and "threw 'std::exception'" in row["stdout"][0], row)
                    else:
                        require(row == dict(id=key, exit=0, outcome="passed"), row)
        finally:
            source.write_bytes(original)
    print("END advisory diagnostic", os.name, flush=True)


if __name__ == "__main__":
    main()
