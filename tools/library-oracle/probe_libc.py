import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path("tools/library-oracle").resolve()))
import library_oracle as oracle


def require(condition, detail):
    if not condition:
        raise SystemExit(detail)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(binary, modules, fixture, ids, mode):
    print(mode, digest(fixture), flush=True)
    try:
        done = subprocess.run([binary, modules, fixture], env=oracle.environment(modules), capture_output=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        print(oracle.text(error.stderr)[-500:])
        raise
    stdout = oracle.text(done.stdout).splitlines()
    stderr = oracle.text(done.stderr).splitlines()
    started = [line[4:] for line in stderr if line.startswith("RUN\t")]
    print("started", started)
    print("\n".join(stdout), flush=True)
    require(done.returncode == 0, (done.returncode, stderr[-5:]))
    count = len(ids)
    if mode == "absent":
        require(not started and stdout[-1:] == [f"SUMMARY\tcompared 0\tmismatched 0\tskipped {count}"], "invalid absence control")
        require([line.split("\t")[:2] for line in stdout[:-1]] == [["MISSING", key] for key in ids], "unexpected resolution")
        return
    require(started == ids, "incomplete or reordered replay")
    differences = count if mode == "altered" else 0
    require(stdout[-1:] == [f"SUMMARY\tcompared {count}\tmismatched {differences}\tskipped 0"], "unexpected summary")
    require([line.split("\t")[:2] for line in stdout[:-1]] == [["DIFF", key] for key in ids[:differences]], "unexpected result records")


def main():
    build = Path("build").resolve()
    binary = oracle.default_replay(build)
    modules = build / "core/libs/libs/unpatched"
    module = modules / "libc.prx"
    require(list(modules.glob("*.prx")) == [module], "Expected the isolated libc build")
    print("module", module, digest(module), "replay", binary, digest(binary))
    status = oracle.required_modules(binary, modules)
    print("load", status, flush=True)
    require(status and status.get("libc.prx") == "", "libc unavailable")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        golden = oracle.fetch("libc", root)
        rows = [line.split("\t") for line in golden.read_text().splitlines() if line and not line.startswith("#")]
        ids = [row[0] for row in rows]
        require(len(ids) == len(set(ids)) == 44, "unexpected measurements")
        require(digest(golden) == "3e0d7ee1528b3bd542a45043e3362160ffa6c039fbde8b7a5fab1eee526f7fb1", "unexpected pin")
        empty = root / "empty"
        empty.mkdir()
        check(binary, empty, golden, ids, "absent")
        check(binary, modules, golden, ids, "measured")
        for row in rows:
            if "retoff:" in row[4]:
                row[7] = "ptr+0" if row[7] == "null" else "null"
            else:
                row[6] = hex(int(row[6], 16) ^ 1)
        control = root / "control.tsv"
        control.write_bytes("".join("\t".join(row) + "\n" for row in rows).encode())
        check(binary, modules, control, ids, "altered")
        print("PASS", os.name, "44 measured, 0 skips, 0 retries, 44 altered expectations detected")


if __name__ == "__main__":
    main()
