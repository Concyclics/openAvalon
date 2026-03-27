from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from time import perf_counter


class PerformanceRecorder:
    def __init__(self) -> None:
        self._samples: dict[str, list[float]] = defaultdict(list)

    @contextmanager
    def measure(self, label: str):
        started = perf_counter()
        try:
            yield
        finally:
            self._samples[label].append(round((perf_counter() - started) * 1000, 3))

    def record(self, label: str, duration_ms: float) -> None:
        self._samples[label].append(round(duration_ms, 3))

    def snapshot(self) -> dict[str, list[float]]:
        return {label: values[:] for label, values in self._samples.items()}

    def reset(self) -> None:
        self._samples.clear()


perf_recorder = PerformanceRecorder()
