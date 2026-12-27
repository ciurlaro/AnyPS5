from pathlib import Path
import os
import build_changed_guest_tests as b
root, targets = b.host_only.read_reply(Path(os.path.realpath("build")))
yes, no = [], []
for directory in sorted((root / "core/libs/prx").iterdir()):
    files = [p.relative_to(root).as_posix() for p in directory.rglob("*.cpp")]
    if files:
        hits = sum(bool(b.library_oracle_patterns(root, targets, [f])) for f in files)
        (yes if hits else no).append(f"{directory.name} {hits}/{len(files)}")
print("selects:", ", ".join(yes))
print("does not:", len(no), "libraries, among them", ", ".join(no[:12]))
for path in ("tools/library-oracle/known.tsv", "tools/library-oracle/replay.cpp", "docs/dev/CI.md", "core/libs/tests/Guest.cpp"):
    print(path, bool(b.library_oracle_patterns(root, targets, [path])))
