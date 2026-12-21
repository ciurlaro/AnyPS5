import os
from pathlib import Path
import subprocess
import tempfile

from probe_libc import digest, oracle, require

SOURCE = Path("core/libs/prx/libc/src/Strings.cpp")
PIN = "3e0d7ee1528b3bd542a45043e3362160ffa6c039fbde8b7a5fab1eee526f7fb1"
VARIANTS = {
    "strcmp": ("std::strcmp(s1, s2) == 0 ? 0 : ByteDifference(s1, s2, std::numeric_limits<size_t>::max(), true)",
               "(std::strcmp(s1, s2) > 0) - (std::strcmp(s1, s2) < 0)"),
    "strchr": ("std::strchr(s, c)", "std::strrchr(s, c)"),
    "strtol": ("ParseInteger<long long>(str, endptr, base, std::strtoll)",
               "ParseInteger<long long>(str, nullptr, base, std::strtoll)"),
}


def mutate(original, name):
    marker = f"APS5_VABI {name}_nid_postfix(".encode()
    require(original.count(marker) == 1, name)
    start = original.index(marker)
    stop = original.index(b"\n}", start)
    old, new = (v.encode() for v in VARIANTS[name])
    body = original[start:stop]
    require(body.count(old) == 1, name)
    return original[:start] + body.replace(old, new) + original[stop:]


def expected(rows, name):
    lines = []
    for key, _, fn, spec, _, _, ret, _, *args in rows:
        if fn != name:
            continue
        if name == "strcmp":
            value = int(ret, 16) & 0xffffffff
            if value in (0, 1, 0xffffffff):
                continue
            sign = 0xffffffff if value >= 0x80000000 else 1
            detail = f"ret console={value:#x} anyps5={sign:#x}"
        elif name == "strchr":
            if key != "libc_strchr_found":
                continue
            detail = "retn console=ptr+2 anyps5=ptr+3"
        else:
            if not args:
                continue
            require(len(args) == 1 and args[0].startswith("a1=ptr+"), key)
            detail = f"a1 console={args[0][3:]} anyps5=untouched"
        lines.append(f"DIFF\t{key}\t{fn}({spec}) {detail}")
    require(len(lines) == {"strcmp": 3, "strchr": 1, "strtol": 10}[name], name)
    return lines + [f"SUMMARY\tcompared 44\tmismatched {len(lines)}\tskipped 0"]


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
    seen = {digest(module)}
    original = SOURCE.read_bytes()
    print("original", digest(SOURCE), digest(module), binary_hash, flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        golden = oracle.fetch("libc", Path(tmp))
        require(digest(golden) == PIN, "changed measurements")
        rows = [line.split("\t") for line in golden.read_text().splitlines() if line and not line.startswith("#")]
        ids = [row[0] for row in rows]
        require(len(ids) == len(set(ids)) == 44, "unexpected measurements")
        try:
            for name in VARIANTS:
                wanted = expected(rows, name)
                SOURCE.write_bytes(mutate(original, name))
                subprocess.run(["cmake", "--build", "build", "--parallel", "4", "--target", "libc"], check=True)
                module_hash = digest(module)
                require(module_hash not in seen and digest(binary) == binary_hash and digest(golden) == PIN, "unexpected build identity")
                seen.add(module_hash)
                print("control", name, digest(SOURCE), module_hash, binary_hash, PIN, flush=True)
                done = subprocess.run([binary, modules, golden], env=oracle.environment(modules), capture_output=True, timeout=30)
                output = oracle.text(done.stdout).splitlines()
                started = [line[4:] for line in oracle.text(done.stderr).splitlines() if line.startswith("RUN\t")]
                print("started", started)
                print("\n".join(output), flush=True)
                require(done.returncode == 0 and started == ids and output == wanted, (name, done.returncode, wanted))
        finally:
            SOURCE.write_bytes(original)
    print("PASS negative controls only", os.name, flush=True)


if __name__ == "__main__":
    main()
