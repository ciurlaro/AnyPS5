import argparse, collections, hashlib, json, os, platform, subprocess, sys, time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("traced", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("families", nargs="+")
args = parser.parse_args()
source = args.source.resolve()
oracle_dir = source / "tools/library-oracle"
sys.path.insert(0, str(oracle_dir))
import library_oracle as oracle

build = source / "build"
modules = build / "core/libs/libs/unpatched"
binary = oracle.default_replay(build)
known = oracle.load_known(oracle_dir / "known.tsv")
skip = {k for k, v in known.items() if v[0] == "skip"}
cache = oracle.cache_directory(os.environ)
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rows(path):
    return [l.rstrip("\r").split("\t") for l in path.read_text(encoding="utf-8", errors="replace").split("\n") if l.strip() and not l.startswith("#")]


def eligible(table):
    good, out = [], {}
    for r in table:
        if len(r) < 8: out[r[0]] = "short"
        elif r[0] in skip or r[2] in skip: out[r[0]] = "known skip"
        elif r[5] != "ok": out[r[0]] = "status " + r[5]
        elif "none" in r[4].split(","): out[r[0]] = "none flag"
        else: good.append(r[0])
    return good, out


def drive(exe, golden):
    ran, came = [], {}
    pending = [None]
    def run(command, **kw):
        try:
            done = subprocess.run(command, **kw)
            err = oracle.text(done.stderr)
        except subprocess.TimeoutExpired as e:
            err = oracle.text(e.stderr); scan(err); raise
        scan(err)
        return done
    def scan(err):
        last = None
        for line in err.splitlines():
            f = line.split("\t")
            if f[0] == "FROM" and len(f) > 1: last = f[1].strip()
            elif f[0] == "RUN" and len(f) > 1:
                ran.append(f[1].strip()); came[f[1].strip()] = last
    findings, summary = oracle.replay(exe, modules, golden, skip, 60, run=run)
    return findings, summary, ran, came


def mutate(golden, table, mode, directory):
    out, changed = [], set()
    for r in table:
        r = list(r)
        flags = r[4].split(",") if len(r) > 4 else []
        if len(r) >= 8 and mode == "return":
            if any(f.startswith("retoff:") for f in flags): r[7] = "mutated"
            else: r[6] = hex(int(r[6], 16) ^ 1)
            changed.add(r[0])
        elif len(r) > 8 and mode == "buffer" and "ret" not in flags and "redact" not in flags:
            for i in range(8, len(r)):
                name, eq, value = r[i].partition("=")
                if eq and name[:1] == "a" and value != "volatile" and not value.startswith("redacted"):
                    r[i] = name + "=mutated"; changed.add(r[0])
        out.append("\t".join(r))
    path = directory / f"{golden.stem}.{mode}.tsv"
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return path, changed


report = {"system": platform.platform(), "source": os.environ.get("SOURCE_REVISION"), "attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
          "run": os.environ.get("GITHUB_RUN_ID"), "replay_sha256": digest(binary), "families": {}, "modules": {}}
args.output.mkdir(parents=True, exist_ok=True)
bad = []
for family in args.families:
    golden = oracle.fetch(family, cache)
    table = rows(golden)
    good, excluded = eligible(table)
    repeats = []
    for _ in range(3):
        begin = time.monotonic()
        done = subprocess.run([sys.executable, str(oracle_dir / "library_oracle.py"), family, "--build", str(build)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        repeats.append({"exit": done.returncode, "seconds": round(time.monotonic() - begin, 3), "output": done.stdout.splitlines(), "errors": done.stderr.splitlines()[-5:]})
    findings, summary, ran, came = drive(args.traced, golden)
    new, expected, stale = oracle.classify(known, findings, set(oracle.case_ids(golden)) - skip)
    unexecuted = [i for i in good if i not in ran]
    controls = {}
    for mode in ("return", "buffer"):
        path, changed = mutate(golden, table, mode, args.output)
        seen, *_ = drive(args.traced, path)
        want = [i for i in changed if i in ran]
        controls[mode] = {"changed": len(want), "missed": [i for i in want if i not in seen]}
    report["families"][family] = {"rows": len(table), "eligible": len(good), "executed": len(set(ran)), "excluded": excluded, "unexecuted": unexecuted,
                                  "summary": summary, "new": new, "expected": len(expected), "stale": stale, "modules": dict(collections.Counter(came.values())),
                                  "from": came, "repeats": repeats, "controls": controls, "golden_sha256": digest(golden)}
    f = report["families"][family]
    print(f"\n== {family}: rows {f['rows']} eligible {f['eligible']} executed {f['executed']} | {summary}")
    print("modules", f["modules"], "| exits", [r["exit"] for r in repeats], "seconds", [r["seconds"] for r in repeats])
    print("controls", controls, "| unexecuted", unexecuted)
    for x in new: print("NEW", *x[:3], sep="\t")
    for x in stale: print("STALE", *x, sep="\t")
    if len({(r["exit"], tuple(r["output"])) for r in repeats}) != 1: print("UNSTABLE"); bad.append(family)
for path in sorted(modules.glob("*.prx")): report["modules"][path.name] = digest(path)
(args.output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
print("\nmodules built", sorted(report["modules"]), "unstable", bad)
