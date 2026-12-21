import os
from pathlib import Path
import subprocess
import tempfile

from probe_libc import digest, oracle, require
from rtc_probe import CPU, TIMER, records

PIN = "1900aee36800180e27610188a77fa5d3d73379be46905135d51263f4de0ee1a4"
IDS = "create wait_empty add_user trigger_user wait_one trigger_unknown delete_user delete_user_twice wait_zero_events delete create_null_name"
SOURCE = Path("core/libs/prx/libkernel/Equeue/Equeue.cpp")
TEST = Path("core/libs/tests/GuestEqueueEvents.cpp")
CHANGES = {
    "count": ("if (num < 1) {\n        return fail(SCE_KERNEL_ERROR_EINVAL);", "if (num < 1) {\n        return SCE_KERNEL_ERROR_EINVAL;"),
    "empty": ("if (result == 0) {\n        return SCE_KERNEL_ERROR_ETIMEDOUT;", """if (result == 0) {
        const KernelEvent blank{};
        static_assert(sizeof(blank) == 32);
        GuestCopyOut_nid_no_patch(ev, &blank, sizeof(blank));
        return SCE_KERNEL_ERROR_ETIMEDOUT;"""),
    "success": ("const bool copied = GuestCopyOut_nid_no_patch(ev, target,", """if (target[0].filter == EVFILT_USER) {
            target[0].ident = 0;
            std::fprintf(stderr, "CONTROL user id cleared\\n");
        }
        const bool copied = GuestCopyOut_nid_no_patch(ev, target,"""),
}


def groups(golden):
    require(digest(golden) == PIN, "fixture changed")
    rows = [line.split("\t") for line in golden.read_text().splitlines() if line.startswith("kx_eq_")]
    require([r[0] for r in rows] == ["kx_eq_" + name for name in IDS.split()], "case set")
    require(all(r[1] == "libkernel.sprx" and r[5] == "ok" for r in rows), "case status")
    require(all(r[3].startswith("use:kx_eq_create.0.0.8") for r in rows[1:10]), "handle order")
    for i in [1, 8]:
        require(rows[i][4] == "" and rows[i][8:] == ["a1=" + "ab"*64, "a3=00000000", "a4=00000000"], "wait fields")
    require(rows[4][4] == "ret" and rows[4][8:] == ["a1=volatile", "a3=volatile", "a4=volatile"], "successful wait")
    return rows[:10], rows[10:]


def measure(binary, directory, case, rows, label):
    case.write_bytes("".join("\t".join(r) + "\n" for r in rows).encode())
    run = subprocess.run([binary, directory, case], cwd=directory, env=oracle.environment(directory), capture_output=True, timeout=20)
    out = records(oracle.text(run.stdout).splitlines(), CPU)
    err = oracle.text(run.stderr).splitlines()
    if os.name == "nt":
        err = records(err, TIMER)
    print("REPLAY", label, run.returncode, out, err, flush=True)
    expected, trace = [], []
    missing = label == "absent"
    for key, _, name, spec, *_ in rows:
        if missing:
            expected.append(f"MISSING\t{key}\t{name}")
            continue
        trace.append("RUN\t" + key)
        if label == "success" and key == "kx_eq_wait_one":
            trace.append("CONTROL user id cleared")
        diff = ""
        if label == "count" and key == "kx_eq_wait_zero_events":
            diff = "a3 console=00000000 anyps5=abababab"
        if label == "empty" and key == "kx_eq_wait_empty":
            diff = "a1 console=" + "ab"*64 + " anyps5=" + "00"*32 + "ab"*32
        if diff:
            expected.append(f"DIFF\t{key}\t{name}({spec}) {diff}")
    skipped = len(rows) if missing else 0
    expected.append(f"SUMMARY\tcompared {len(rows)-skipped}\tmismatched {len(expected)-skipped}\tskipped {skipped}")
    require(run.returncode == 0 and out == expected and err == trace, "unexpected replay " + label)


def direct(label, modules):
    result = subprocess.run(["ctest", "--test-dir", "build", "-R", "^guest_equeue_events$", "--no-tests=error", "--output-on-failure"],
                            capture_output=True, env=oracle.environment(modules), timeout=40)
    output = oracle.text(result.stdout) + oracle.text(result.stderr)
    print("DIRECT", label, result.returncode, output, flush=True)
    line = {"count": 540, "success": 553}.get(label)
    require(output.count("1/1 Test #") == 1 and ": guest_equeue_events " in output, "test not executed")
    if line:
        require(result.returncode == 8 and output.splitlines().count(f"QUEUE CHECK {line}") == 1, "wrong assertion " + label)
    else:
        require(result.returncode == 0 and "100% tests passed, 0 tests failed out of 1" in output, "failed " + label)


def main():
    require(os.getenv("GITHUB_REPOSITORY") == "ciurlaro/AnyPS5" and os.getenv("GITHUB_REF") == "refs/heads/ci/library-oracle-controls", "fork only")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == os.environ["SOURCE_REVISION"], "wrong source")
    build = Path("build").resolve()
    modules = build / "core/libs/libs/unpatched"
    module = modules / "libkernel.prx"
    binary = oracle.default_replay(build)
    replay = digest(binary)
    original, test = SOURCE.read_bytes(), TEST.read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        golden = oracle.fetch("kernelx", stage)
        batches = groups(golden)
        print("fixture", PIN, "replay", replay, "source", digest(SOURCE), "test", digest(TEST), flush=True)
        case = stage / "queue.tsv"
        measure(binary, stage, case, batches[0], "absent")
        identities = set()
        try:
            for label in ["clean", *CHANGES]:
                if label != "clean":
                    old, new = CHANGES[label]
                    contents = original.decode().replace("\r\n", "\n")
                    require(contents.count(old) == 1, "source drift")
                    SOURCE.write_bytes(contents.replace(old, new).encode())
                    subprocess.run(["cmake", "--build", "build", "--parallel", "4", "--target", "guest_equeue_event_tests"], check=True)
                identity = digest(module)
                require(identity not in identities, "module unchanged")
                identities.add(identity)
                print("MODULE", label, identity, flush=True)
                for rows in batches:
                    measure(binary, modules, case, rows, label)
                direct(label, modules)
                require(digest(module) == identity and digest(binary) == replay and digest(golden) == PIN, "changed artifact")
                if label == "clean":
                    before = b"static void Require(bool value) { if (!value) std::abort(); }"
                    after = b'static void Require(bool value, int line = __builtin_LINE()) { if (!value) { std::fprintf(stderr, "QUEUE CHECK %d\\n", line); std::fflush(stderr); std::abort(); } }'
                    require(test.count(before) == 1, "assertion helper")
                    instrumented = test.replace(b"\r\n", b"\n").replace(before, after)
                    instrumented = instrumented.replace(b"#include <thread>\n\n", b"#include <thread>\n#include <cstdio>\n")
                    require(b"#include <cstdio>" in instrumented and instrumented.count(b"\n") == test.count(b"\n"), "line numbers")
                    TEST.write_bytes(instrumented)
        finally:
            SOURCE.write_bytes(original)
            TEST.write_bytes(test)
    print("QUEUE complete", os.name)


if __name__ == "__main__":
    main()
