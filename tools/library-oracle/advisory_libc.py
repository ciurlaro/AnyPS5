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
    builds = set()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, LIBRARY_ORACLE_CACHE=tmp)
        try:
            for stage in ("clean", "wrong", "throw"):
                if stage != "clean":
                    body = b'return std::strlen(s) + 1;' if stage == "wrong" else b'throw std::runtime_error("");'
                    source.write_bytes(original.replace(change, body))
                    subprocess.run(["cmake", "--build", "build", "--parallel", "4", "--target", "libc"], check=True)
                require(digest(module) not in builds, "unchanged module")
                builds.add(digest(module))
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
                require(done.returncode == int(stage != "clean"), "unexpected exit")
                lengths = {"libc_strlen_hello": 5, "libc_strlen_empty": 0, "libc_strlen_escape": 5}
                require(set(lengths) == {k for k in ids if k.startswith("libc_strlen_")}, "unexpected strlen cases")
                for row in data["cases"]:
                    key = row["id"]
                    if stage == "clean" or key not in lengths:
                        require(row == dict(id=key, exit=0, outcome="passed"), row)
                        continue
                    require(row["outcome"] == "failed" and row["stderr"][0] == "RUN\t" + key, key)
                    if stage == "throw" and os.name == "nt":
                        errors = row["stderr"]
                        require(row["exit"] == 0xc0000409 and row["stdout"] == [], key)
                        require("terminate called after throwing an instance of 'std::runtime_error'" in errors, key)
                        require(any(line.startswith("FATAL: abort() (SIGABRT)") for line in errors), key)
                    else:
                        length = lengths[key]
                        suffix = f" ret console={length:#x} anyps5={length+1:#x}" if stage == "wrong" else " threw 'std::exception'"
                        require(row["exit"] == 0 and row["stderr"] == ["RUN\t" + key], row)
                        diff, summary = row["stdout"]
                        require(diff.startswith(f"DIFF\t{key}\tstrlen(") and diff.endswith(suffix), row)
                        require(summary == "SUMMARY\tcompared 1\tmismatched 1\tskipped 0", row)
        finally:
            source.write_bytes(original)
    print("END advisory diagnostic", os.name, flush=True)


if __name__ == "__main__":
    main()
