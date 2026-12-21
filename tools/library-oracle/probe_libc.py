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


def check(binary, modules, fixture, expected, kind=None):
    ids = oracle.case_ids(fixture)
    attempts = []

    def run(command, **kwargs):
        require(not attempts, "Unexpected replay retry")
        result = subprocess.run(command, **kwargs)
        attempts.append(result.returncode)
        return result

    findings, matches, summary = oracle.replay(binary, modules, fixture, set(), 20, run, case_count=len(ids))
    print(summary, sorted(findings), flush=True)
    if findings.keys() != expected:
        print(oracle.required_modules(binary, modules), list(findings.items())[:2])
    require(attempts == [0] and findings.keys() == expected and matches == ids - expected, "Unexpected case set")
    require(all(value[0] == kind for value in findings.values()), "Unexpected finding type")


def main():
    build = Path("build").resolve()
    binary = oracle.default_replay(build)
    modules = build / "core/libs/libs/unpatched"
    module = modules / "libc.prx"
    require(list(modules.glob("*.prx")) == [module], "Expected the isolated libc build")
    print("module", module, digest(module), "replay", binary, digest(binary))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        golden = oracle.fetch("libc", root)
        functions = {"strlen", "strcmp", "strncmp", "memcmp", "strchr"}
        rows = [line for line in golden.read_text(encoding="utf-8").splitlines()
                if line and not line.startswith("#") and line.split("\t")[2] in functions]
        fixture = root / "probe.tsv"
        fixture.write_bytes(("\n".join(rows) + "\n").encode())
        require(len(rows) == 19 and digest(fixture) == "3ab2f09f53c9689a9122d4066ce59dbbc10f15dd8652dd092b3f70f8ab631841", "Unexpected fixture")
        ids = oracle.case_ids(fixture)
        print("fixture", digest(fixture), sorted(ids))
        empty = root / "empty"
        empty.mkdir()
        check(binary, empty, fixture, ids, "missing")
        check(binary, modules, fixture, set())
        fields = rows[0].split("\t")
        fields[6] = hex(int(fields[6], 16) + 1)
        rows[0] = "\t".join(fields)
        control = root / "control.tsv"
        control.write_bytes(("\n".join(rows) + "\n").encode())
        check(binary, modules, control, {fields[0]}, "diff")
        print("PASS", os.name, "19 matches, 0 skips, 0 retries, both controls passed")


if __name__ == "__main__":
    main()
