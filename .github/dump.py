import os, sys
from pathlib import Path
sys.path.insert(0, "tools/library-oracle")
import library_oracle as o
build = Path("build")
modules = build / "core" / "libs" / "libs" / "unpatched"
known = o.load_known(o.HERE / "known.tsv")
skip = {c for c, (k, _) in known.items() if k == "skip"}
for family in sorted(o.FAMILIES):
    found, summary = o.replay(o.default_replay(build), modules, o.fetch(family, o.cache_directory(os.environ)), skip, 60)
    print(family, summary, sep="\t")
    for case, (kind, detail) in sorted(found.items()):
        print(case, kind, detail, sep="\t")
