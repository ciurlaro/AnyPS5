import collections, hashlib, multiprocessing, os, sys, tempfile, time, traceback, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/library-oracle"))
import library_oracle as o
DATA = b"# console-oracle golden v1\n" + b"case\tx\n" * 1500
def worker(directory, start, stale, results):
    o.FAMILIES["libc"] = hashlib.sha256(DATA).hexdigest()
    outcomes = []
    for index in range(len(start)):
        start[index].wait()
        cache = Path(directory) / str(index)
        try:
            path = o.fetch("libc", cache, lambda url, timeout: io.BytesIO(DATA))
            for _ in range(5):
                outcomes.append("ok" if path.read_bytes() == DATA else "WRONG DATA")
        except BaseException:
            outcomes.append(traceback.format_exc().strip().splitlines()[-1].split(":")[0] + " @ " + [l.strip() for l in traceback.format_exc().splitlines() if "library_oracle.py" in l or "race.py" in l][-1][-60:])
    results.put(outcomes)
if __name__ == "__main__":
    bad = 0
    for stale in (False, True):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
            rounds = 150
            start = [multiprocessing.Barrier(8) for _ in range(rounds)]
            if stale:
                for index in range(rounds):
                    (Path(directory) / str(index)).mkdir()
                    (Path(directory) / str(index) / "libc-000000000000.golden.tsv").write_bytes(b"old")
            results = multiprocessing.Queue()
            jobs = [multiprocessing.Process(target=worker, args=(directory, start, stale, results)) for _ in range(8)]
            [j.start() for j in jobs]
            counts = collections.Counter(x for _ in jobs for x in results.get())
            [j.join() for j in jobs]
            left = sum(1 for p in Path(directory).rglob("*.part"))
            print("stale cache" if stale else "empty cache", dict(counts), "leftover", left, flush=True)
            bad += sum(v for k, v in counts.items() if k != "ok") + left
    sys.exit(bool(bad))
