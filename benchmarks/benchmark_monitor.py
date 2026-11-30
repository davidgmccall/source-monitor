"""Measure scan and throttle costs, memory retention and Linux descriptors."""
import gc
from pathlib import Path
from statistics import median, quantiles
import tempfile
import time
import tracemalloc

from source_monitor import SourceMonitor


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def scan_samples(monitor, clock, count):
    samples = []
    for _ in range(count):
        clock.now += 5
        start = time.perf_counter_ns()
        if monitor.poll():
            raise RuntimeError("Unexpected change in static fixture")
        samples.append((time.perf_counter_ns() - start) / 1e6)
    return samples


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for index in range(10):
            directory = root / "package" / str(index)
            ignored = directory / "node_modules"
            ignored.mkdir(parents=True)
            for number in range(50):
                (directory / f"module{number}.py").write_text("pass\n")
                (ignored / f"dependency{number}.js").write_text("// ignored\n")
        clock = Clock()
        monitor = SourceMonitor(root, directories={"package": ".py"}, clock=clock)
        monitor.poll()
        scan_samples(monitor, clock, 10)
        samples = scan_samples(monitor, clock, 100)
        start = time.perf_counter_ns()
        for _ in range(100_000):
            monitor.poll()
        throttle = (time.perf_counter_ns() - start) / 100_000 / 1000
        print(f"500 monitored / 500 ignored files: median {median(samples):.3f} ms, "
              f"p95 {quantiles(samples, n=20)[18]:.3f} ms, max {max(samples):.3f} ms")
        print(f"Throttled poll: {throttle:.3f} us/call (100,000 calls)")
        print(f"Estimated scan duty cycle at 5 s interval: {median(samples)/5000*100:.3f}%")
        fds = Path("/proc/self/fd")
        before_fds = len(list(fds.iterdir()))
        tracemalloc.start()
        try:
            gc.collect()
            initial, _ = tracemalloc.get_traced_memory()
            scan_samples(monitor, clock, 200)
            gc.collect()
            before, _ = tracemalloc.get_traced_memory()
            scan_samples(monitor, clock, 200)
            gc.collect()
            after, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        after_fds = len(list(fds.iterdir()))
        print(f"200 traced warm-up scans: retained allocations {initial:,} -> {before:,} bytes")
        print(f"200 sustained scans: retained Python allocations {before:,} -> {after:,} bytes "
              f"(delta {after-before:+,}), peak {peak:,} bytes")
        print(f"Open descriptors: {before_fds} -> {after_fds}")
        if after_fds != before_fds:
            raise RuntimeError("File-descriptor count changed")
        # Broad leak guard, not a cross-machine timing or RSS requirement.
        if after - before > 256 * 1024:
            raise RuntimeError("Retained allocation growth exceeded 256 KiB")
        print("PASS: Sustained scans passed descriptor and allocation growth guards")


if __name__ == "__main__":
    main()
