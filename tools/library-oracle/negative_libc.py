from contextlib import redirect_stdout
from io import StringIO
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from probe_libc import check, digest, oracle, require

SOURCE = Path("core/libs/prx/libc/src/Strings.cpp")
PIN = "3e0d7ee1528b3bd542a45043e3362160ffa6c039fbde8b7a5fab1eee526f7fb1"
PREVIOUS = "0c716ff4e8d94cf5e3764631fb4a662d35408910e907028770760407a4f3ed51"


def previous(original):
    bodies = []
    for name in ("memcmp", "strcmp", "strncmp"):
        marker = f"int APS5_VABI {name}_nid_postfix(".encode()
        require(original.count(marker) == 1, name)
        start = original.index(marker)
        end = original.index(b"\n}", start) + 2
        body = original[start:end]
        before, sep, after = body.partition(b" == 0 ? 0 : ByteDifference(")
        require(sep and after.endswith(b";\n}"), name)
        old = before + b";\n}"
        bodies.append(old)
        original = original[:start] + old + original[end:]
    require(hashlib.sha256(b"\n".join(bodies) + b"\n").hexdigest() == PREVIOUS, "unexpected historical bodies")
    return original


def main():
    require(os.getenv("GITHUB_REPOSITORY") == "ciurlaro/AnyPS5" and os.getenv("GITHUB_REF") == "refs/heads/ci/library-oracle-controls", "fork control job only")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == os.environ["SOURCE_REVISION"], "wrong checkout")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", str(SOURCE)], check=True)
    build = Path("build").resolve()
    binary = oracle.default_replay(build)
    modules = build / "core/libs/libs/unpatched"
    module = modules / "libc.prx"
    require(list(modules.glob("*.prx")) == [module], "unexpected module")
    binary_hash = digest(binary)
    clean_hash = digest(module)
    original = SOURCE.read_bytes()
    altered = previous(original.replace(b"\r\n", b"\n"))
    if b"\r\n" in original:
        altered = altered.replace(b"\n", b"\r\n")
    with tempfile.TemporaryDirectory() as tmp:
        golden = oracle.fetch("libc", Path(tmp))
        ids = [line.split("\t")[0] for line in golden.read_text().splitlines() if line.startswith("libc_")]
        require(len(ids) == len(set(ids)) == 44, "unexpected measurements")
        try:
            for stage, data in (("clean", original), ("previous", altered), ("restored", original)):
                if stage != "clean":
                    SOURCE.write_bytes(data)
                    subprocess.run(["cmake", "--build", "build", "--parallel", "4", "--target", "libc"], check=True)
                require(digest(binary) == binary_hash and digest(golden) == PIN and SOURCE.read_bytes() == data, "identity changed")
                current = digest(module)
                if stage == "previous":
                    require(current != clean_hash, "same module")
                    old_hash = current
                if stage == "restored":
                    require(current != old_hash, "module not restored")
                print("history", stage, digest(SOURCE), current, binary_hash, flush=True)
                observed = StringIO()
                rejected = False
                try:
                    with redirect_stdout(observed):
                        check(binary, modules, golden, ids, "measured")
                except SystemExit as error:
                    if stage != "previous" or error.code != "unexpected summary":
                        raise
                    rejected = True
                finally:
                    print(observed.getvalue(), end="", flush=True)
                output = observed.getvalue().splitlines()
                if rejected:
                    changes = output[2:-1]
                    require(changes and all(row.startswith(("DIFF\tlibc_strcmp_", "DIFF\tlibc_strncmp_", "DIFF\tlibc_memcmp_")) for row in changes), "unexpected differences")
                    require(output[-1] == f"SUMMARY\tcompared 44\tmismatched {len(changes)}\tskipped 0", "incomplete run")
                print("comparison", "rejected" if rejected else "accepted", stage, flush=True)
        finally:
            SOURCE.write_bytes(original)
    print("END historical comparison only", os.name, flush=True)


if __name__ == "__main__":
    main()
