from pathlib import Path
import os
import time
import build_changed_guest_tests as b
root, targets = b.host_only.read_reply(Path(os.path.realpath("build")))
start = time.monotonic()
b.library_oracle_patterns(root, targets, ["docs/dev/CI.md"])
print(f"one lookup: {time.monotonic() - start:.2f} s")
replay = next(t for t in targets.values() if t.get("name") == "library_oracle_replay")
reached = b.host_only.target_reached_sources(replay, targets, root, include_product_libraries=True)
print("sources reached:", len(reached))
yes, no = [], []
for directory in sorted((root / "core/libs/prx").iterdir()):
    prefix = directory.relative_to(root).as_posix() + "/"
    hits = sum(p.startswith(prefix) for p in reached)
    (yes if hits else no).append(f"{directory.name} {hits}")
print("selects:", ", ".join(yes))
print("does not select:", len(no), "directories")
print("outside core/libs/prx:", ", ".join(sorted({"/".join(p.split("/")[:3]) for p in reached if not p.startswith("core/libs/prx/")})))
for path in ("tools/library-oracle/known.tsv", "core/libs/prx/libSceRtc/Export.cpp", "core/libs/prx/libScePad/Export.cpp", "core/libs/tests/Guest.cpp"):
    print(path, bool(b.library_oracle_patterns(root, targets, [path])))
