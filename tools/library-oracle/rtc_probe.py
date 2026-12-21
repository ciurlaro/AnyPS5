import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from probe_libc import digest, oracle, require


FUNCTIONS = {"sceRtcIsLeapYear", "sceRtcGetDaysInMonth", "sceRtcGetDayOfWeek"}
PIN = "fd525ed88202eb4634d5608b031e72592a7f1fde0da1b0ceba2df65090ebf67d"
CHANGES = {
    "century": (b"(year % 4 == 0 && year % 100 != 0) || year % 400 == 0", b"year % 4 == 0",
                {"rtc_leap_1900": 1, "rtc_dim_feb_1900": 29}),
    "year-error": (b"if (year < 1) return SCE_RTC_ERROR_INVALID_YEAR;", b"if (year < 1) return SCE_RTC_ERROR_INVALID_MONTH;",
                   {"rtc_leap_year0": 0x80b50009, "rtc_leap_negative": 0x80b50009, "rtc_dim_year0": 0x80b50009}),
    "weekday": (b"static_cast<unsigned>(day)) + 1) % 7", b"static_cast<unsigned>(day)) + 2) % 7",
                {"rtc_dow_leapday": 5, "rtc_dow_unix_epoch": 5, "rtc_dow_y2k": 0, "rtc_dow_year1": 2})
}


def calendar_rows(golden):
    require(digest(golden) == PIN, "wrong fixture")
    rows = [line.split("\t") for line in golden.read_text().splitlines() if line and not line.startswith("#")]
    selected = [r for r in rows if r[2] in FUNCTIONS]
    require(len(selected) == len({r[0] for r in selected}) == 22, "calendar set changed")
    require(all(r[1] == "libSceRtc.sprx" and r[4:6] == ["", "ok"] and r[7:] == ["-"] for r in selected), "unexpected schema")
    return selected


def records(lines, pattern):
    if lines and re.fullmatch(pattern, lines[0]):
        return lines[1:]
    return lines


CPU = r"\[src[/\\]HostCpu\.cpp:220 operator\(\)\] host CPU [^\t\r\n]+: has [^\t\r\n]+; lacks [^\t\r\n]+"
TIMER = r"\[time\] scheduler tick (raised to 0\.5 ms|unchanged) \(was \d+\.\d\d ms, now \d+\.\d\d ms, timed waits (coarse|fine), timers fire -?\d+ us late\)"


def measure(binary, stage, rows, label, wrong):
    start = time.monotonic()
    case = stage / "case.tsv"
    mismatches = []
    env = oracle.environment(stage)
    for row in rows:
        key, _, function, args, _, _, result, _ = row
        case.write_bytes(("\t".join(row) + "\n").encode())
        run = subprocess.run([binary, stage, case], cwd=stage, capture_output=True, env=env, timeout=20)
        stdout = oracle.text(run.stdout).splitlines()
        stderr = oracle.text(run.stderr).splitlines()
        expected = []
        if label == "absent":
            errors = []
            expected = [f"MISSING\t{key}\t{function}", "SUMMARY\tcompared 0\tmismatched 0\tskipped 1"]
        else:
            errors = ["RUN\t" + key]
            if key in wrong:
                mismatches.append(key)
                expected.append(f"DIFF\t{key}\t{function}({args}) ret console={int(result,16):#x} anyps5={wrong[key]:#x}")
            expected.append(f"SUMMARY\tcompared 1\tmismatched {int(key in wrong)}\tskipped 0")
        print(label, key, run.returncode, stdout, stderr, flush=True)
        diagnostics = records(stderr, TIMER) if os.name == "nt" else stderr
        require(run.returncode == 0 and records(stdout, CPU) == expected and diagnostics == errors, (label, key, "unexpected terminal record"))
    require(set(mismatches) == set(wrong), "missing control")
    print("VERIFIED", label, len(rows), mismatches, round(time.monotonic() - start, 3), flush=True)


def main():
    require(os.getenv("GITHUB_REPOSITORY") == "ciurlaro/AnyPS5" and os.getenv("GITHUB_REF") == "refs/heads/ci/library-oracle-controls", "fork only")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == os.environ["SOURCE_REVISION"], "wrong source")
    source = Path("core/libs/prx/libSceRtc/Export.cpp")
    original = source.read_bytes()
    build = Path("build").resolve()
    modules = build / "core/libs/libs/unpatched"
    module = modules / "libSceRtc.prx"
    binary = oracle.default_replay(build)
    replay = digest(binary)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        golden = oracle.fetch("rtc", stage)
        rows = calendar_rows(golden)
        print("fixture", PIN, "replay", replay, "source", digest(source), flush=True)
        for path in sorted(modules.iterdir()):
            if path.suffix in (".prx", ".dll") and path != module:
                shutil.copyfile(path, stage / path.name)
                print("dependency", path.name, digest(stage / path.name))
        require(not (stage / "app0").exists(), "unexpected title metadata")
        measure(binary, stage, rows, "absent", {})
        builds = set()
        try:
            for label in ["clean", *CHANGES]:
                wrong = {}
                if label != "clean":
                    before, after, wrong = CHANGES[label]
                    require(original.count(before) == (3 if label == "year-error" else 1), "source drift")
                    source.write_bytes(original.replace(before, after))
                    subprocess.run(["cmake", "--build", "build", "--parallel", "4", "--target", "libSceRtc"], check=True)
                staged = stage / module.name
                shutil.copyfile(module, staged)
                identity = digest(staged)
                require(identity == digest(module) and identity not in builds, "module identity")
                builds.add(identity)
                print("module", label, identity, flush=True)
                measure(binary, stage, rows, label, wrong)
                require(digest(staged) == identity and digest(binary) == replay and digest(golden) == PIN, "changed files")
        finally:
            source.write_bytes(original)
    print("RTC diagnostic complete", os.name)


if __name__ == "__main__":
    main()
