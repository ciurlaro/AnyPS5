import argparse
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

WORK = Path("/work")
TREE = WORK / "anyps5"
RESULTS = WORK / "results"
LINKER = "-B/opt/wild/bin"
CONFIGURE = ["-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=ON",
             "-DCMAKE_C_COMPILER=gcc", "-DCMAKE_CXX_COMPILER=g++",
             "-DCMAKE_C_COMPILER_LAUNCHER=ccache", "-DCMAKE_CXX_COMPILER_LAUNCHER=ccache",
             "-DANYPS5_ENABLE_SPIRV_TOOLS=ON", *(f"-DCMAKE_{kind}_LINKER_FLAGS={LINKER}" for kind in ("EXE", "SHARED", "MODULE"))]
TEST_ENVIRONMENT = {"ANYPS5_REQUIRE_VULKAN": "1", "GALLIUM_OVERRIDE_CPU_CAPS": "avx"}
LISTED = re.compile(r"^\s+(\d+) - (\S+) \(([^)]*)\)")
PASSED, FAILED, NOT_TESTED = 0, 1, 2


class Stop(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def failures(log):
    found = {}
    listing = False
    for line in log.splitlines():
        if line.startswith("The following tests FAILED:"):
            listing = True
        elif listing and (match := LISTED.match(line)):
            found[match[2]] = (int(match[1]), match[3])
        elif listing:
            listing = False
    return found


def counts(junit):
    cases = list(ET.parse(junit).getroot().iter("testcase"))
    return len(cases), sum(case.find("skipped") is not None for case in cases)


class Job:
    def __init__(self, options):
        self.options = options
        self.summary = {"commit": options.commit, "result": "not tested", "reason": None, "seconds": {}, "tests": 0, "skipped": 0,
                        "failed": {}, "passed_when_run_alone": []}
        cpus = os.cpu_count()
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2**20
        self.cpus = cpus
        self.environment = {**os.environ, "CI": "true", "CMAKE_BUILD_PARALLEL_LEVEL": str(cpus),
                            "CCACHE_DIR": "/ccache", "CCACHE_MAXSIZE": "30G", "CCACHE_COMPILERCHECK": "content",
                            "CCACHE_TEMPDIR": str(WORK / "ccache-tmp"), "CCACHE_PREFIX": str(TREE / "tools" / "compile_slot.sh"),
                            "ANYPS5_COMPILE_SLOT_DIR": str(WORK / "slots"), "ANYPS5_COMPILE_SLOTS": str(max(1, (memory - 2048) // 1024)),
                            "MESA_SHADER_CACHE_DIR": str(WORK / "mesa-cache"), "GITHUB_ENV": os.devnull}
        if not options.save_cache:
            self.environment.update(CCACHE_READONLY="1", CCACHE_NOSTATS="1")

    def run(self, name, *command, environment=None, attempts=1, cwd=TREE):
        log = RESULTS / f"{name}.log"
        print(f"{name} ...", flush=True)
        start = time.monotonic()
        for attempt in range(1, attempts + 1):
            with log.open("wb") as file:
                status = subprocess.run(command, cwd=cwd, env={**self.environment, **(environment or {})}, stdout=file, stderr=subprocess.STDOUT).returncode
            if status == 0 or attempt == attempts:
                break
            time.sleep(15 * attempt)
        self.summary["seconds"][name] = round(time.monotonic() - start)
        print(f"{name}: {'ok' if status == 0 else f'exit {status}'} after {self.summary['seconds'][name]} s", flush=True)
        return status

    def need(self, name, *command, status=FAILED, **settings):
        if self.run(name, *command, **settings) == 0:
            return
        lines = (RESULTS / f"{name}.log").read_text(encoding="utf-8", errors="replace").splitlines()
        errors = [line for line in lines if re.search(r"\berror:|^FAILED:|CMake Error|undefined (reference|symbol)", line)]
        print("\n".join(errors[:40] or lines[-40:]))
        raise Stop(status, name)

    def prepare(self):
        for folder in ("ccache-tmp", "slots", "mesa-cache"):
            (WORK / folder).mkdir()
        self.need("clone", "git", "clone", "--quiet", "--shared", "--no-checkout", "/repo.git", str(TREE), status=NOT_TESTED, cwd=WORK)
        self.need("checkout", "git", "checkout", "--quiet", "--detach", self.options.commit, status=NOT_TESTED)
        self.need("submodules", "git", "-c", "submodule.alternateLocation=superproject", "-c", "submodule.alternateErrorStrategy=info",
                  "submodule", "update", "--init", "--recursive", "--depth", "1", "--jobs", "8", status=NOT_TESTED, attempts=4)
        self.need("lavapipe", "bash", "tools/ci_lavapipe.sh", status=NOT_TESTED)

    def build(self):
        self.need("configure", "cmake", "-S", ".", "-B", "build", *CONFIGURE, attempts=2)
        self.need("registration", "python3", "tools/check_test_registration.py", "build")
        self.need("build", "cmake", "--build", "build", "--", "-k", "0", "-l", str(self.cpus))
        self.need("libs", "cmake", "--build", "build", "--target", "libs", "--", "-k", "0", "-l", str(self.cpus))

    def ctest(self, name, parallel, *arguments):
        log, junit = RESULTS / f"{name}-ctest.log", RESULTS / f"{name}.xml"
        status = self.run(name, "python3", "tools/select_tests.py", "ctest", "build", *arguments, "--output-on-failure",
                          "--timeout", "120", "--output-log", str(log), "--output-junit", str(junit),
                          environment={**TEST_ENVIRONMENT, "CTEST_PARALLEL_LEVEL": str(parallel)})
        if not junit.exists():
            raise Stop(FAILED, f"{name}: ctest wrote no report")
        found = failures(log.read_text(encoding="utf-8", errors="replace"))
        if status and not found:
            raise Stop(FAILED, f"{name}: ctest exited {status} without naming a failed test")
        return found

    def test(self):
        found = self.ctest("tests", self.options.parallel or self.cpus, "--test-load", str(self.cpus))
        self.summary["tests"], self.summary["skipped"] = counts(RESULTS / "tests.xml")
        timeouts = {name: number for name, (number, why) in found.items() if why == "Timeout"}
        reports = ["tests"]
        if timeouts:
            again = self.ctest("timeouts-alone", 1, "-I", "0,0,0," + ",".join(map(str, sorted(timeouts.values()))))
            self.summary["passed_when_run_alone"] = sorted(set(timeouts) - set(again))
            found = {name: why for name, why in found.items() if name not in timeouts} | again
            reports.append("timeouts-alone")
        self.summary["failed"] = {name: why for name, (_, why) in sorted(found.items())}
        for report in reports:
            if self.run(f"skips-{report}", "python3", "tools/check_skips.py", str(RESULTS / f"{report}.xml")):
                print((RESULTS / f"skips-{report}.log").read_text(encoding="utf-8", errors="replace"))
                raise Stop(FAILED, "unexpected skips" if not found else "failed tests and unexpected skips")
        if found:
            raise Stop(FAILED, "failed tests")

    def report(self):
        summary = self.summary
        (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print()
        for name, why in summary["failed"].items():
            print(f"FAILED {name} ({why})")
        for name in summary["passed_when_run_alone"]:
            print(f"timed out, then passed alone: {name}")
        print(f"{summary['result']}: {summary['commit']}" + (f" ({summary['reason']})" if summary["reason"] else "")
              + f", {summary['tests']} tests, {summary['skipped']} skipped, {sum(summary['seconds'].values()) // 60} min", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("commit")
    parser.add_argument("--parallel", type=int)
    parser.add_argument("--save-cache", action="store_true")
    RESULTS.mkdir()
    job = Job(parser.parse_args())
    status = PASSED
    try:
        job.prepare()
        job.build()
        job.test()
        job.summary["result"] = "passed"
    except Stop as stop:
        status = stop.status
        job.summary.update(result="failed" if status == FAILED else "not tested", reason=str(stop))
    job.report()
    return status


if __name__ == "__main__":
    sys.exit(main())
