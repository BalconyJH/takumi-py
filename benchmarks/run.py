#!/usr/bin/env python3
"""Benchmark takumi-py against a self-contained litehtml (Cairo/Pango) C++ binding and skia-python."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

# Allow running directly as `python benchmarks/run.py`.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engines import BenchEngine, ImageFormat, build_engines, image_dimensions
from fixtures import Scenario, load_scenarios


@dataclass(frozen=True, slots=True)
class LatencyResult:
    engine: str
    scenario: str
    cold_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    stdev_ms: float
    imgs_per_sec: float
    output_bytes: int
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class ConcurrencyResult:
    engine: str
    scenario: str
    concurrency: int
    count: int
    total_ms: float
    imgs_per_sec: float


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    index = min(
        len(sorted_values) - 1,
        max(0, round((pct / 100.0) * (len(sorted_values) - 1))),
    )
    return sorted_values[index]


def measure_latency(
    engine: BenchEngine,
    scenario: Scenario,
    *,
    image_format: ImageFormat,
    scale: int,
    warmup: int,
    iterations: int,
    save_dir: Path | None,
) -> LatencyResult:
    t0 = time.perf_counter_ns()
    cold_bytes = engine.render_cold(scenario, image_format, scale)
    cold_ms = (time.perf_counter_ns() - t0) / 1e6

    engine.prepare(scenario, image_format, scale)
    sample = cold_bytes
    for _ in range(warmup):
        sample = engine.render_once()

    expected = (scenario.width * scale, scenario.height * scale)
    width, height = image_dimensions(sample, image_format, expected)
    if (width, height) != expected:
        raise RuntimeError(
            f"{engine.name}/{scenario.name}: expected {expected}, got {(width, height)}"
        )
    if save_dir is not None and image_format != "raw":
        save_dir.mkdir(parents=True, exist_ok=True)
        out = save_dir / f"{scenario.name}_{engine.name}.{image_format}"
        out.write_bytes(sample)

    samples_ms: list[float] = []
    for _ in range(iterations):
        start = time.perf_counter_ns()
        sample = engine.render_once()
        samples_ms.append((time.perf_counter_ns() - start) / 1e6)

    samples_ms.sort()
    mean_ms = statistics.fmean(samples_ms)
    stdev_ms = statistics.stdev(samples_ms) if len(samples_ms) > 1 else 0.0
    return LatencyResult(
        engine=engine.name,
        scenario=scenario.name,
        cold_ms=cold_ms,
        p50_ms=percentile(samples_ms, 50),
        p95_ms=percentile(samples_ms, 95),
        p99_ms=percentile(samples_ms, 99),
        mean_ms=mean_ms,
        stdev_ms=stdev_ms,
        imgs_per_sec=1000.0 / mean_ms if mean_ms > 0 else 0.0,
        output_bytes=len(sample),
        width=width,
        height=height,
    )


def measure_concurrency(
    engine: BenchEngine,
    scenario: Scenario,
    *,
    image_format: ImageFormat,
    scale: int,
    concurrency: int,
    count: int,
) -> ConcurrencyResult:
    engine.prepare(scenario, image_format, scale)
    engine.render_once()
    start = time.perf_counter_ns()
    engine.render_batch(count, concurrency)
    total_ms = (time.perf_counter_ns() - start) / 1e6
    return ConcurrencyResult(
        engine=engine.name,
        scenario=scenario.name,
        concurrency=concurrency,
        count=count,
        total_ms=total_ms,
        imgs_per_sec=count * 1000.0 / total_ms if total_ms > 0 else 0.0,
    )


def _cpu_model() -> str:
    if sys.platform == "darwin":
        try:
            model = subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],  # noqa: S607
                text=True,
            ).strip()
            if model:
                return model
        except (OSError, subprocess.CalledProcessError):
            pass
    elif sys.platform.startswith("linux"):
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.is_file():
            for line in cpuinfo.read_text(
                encoding="utf-8", errors="ignore"
            ).splitlines():
                if line.lower().startswith("model name"):
                    _, _, value = line.partition(":")
                    if value.strip():
                        return value.strip()
    return platform.processor() or platform.machine()


def print_summary(
    engines: list[BenchEngine],
    latencies: list[LatencyResult],
    concurrencies: list[ConcurrencyResult],
    *,
    image_format: ImageFormat,
    scale: int,
    iterations: int,
) -> None:
    print(  # noqa: T201
        f"## Environment\n\n"
        f"- CPU: `{_cpu_model()}` ({os.cpu_count()} CPUs), "
        f"OS: `{platform.system()} {platform.machine()}`, Python `{platform.python_version()}`\n"
        f"- Format: `{image_format.upper()}`, Scale: `{scale}x`, Iterations: `{iterations}`\n"
        + "".join(f"- `{e.name}`: `{e.version}`\n" for e in engines)
    )

    by_scenario: dict[str, dict[str, LatencyResult]] = {}
    for row in latencies:
        by_scenario.setdefault(row.scenario, {})[row.engine] = row

    baseline_name = (
        "litehtml"
        if any(e.name == "litehtml" for e in engines)
        else ("skia" if any(e.name == "skia" for e in engines) else None)
    )
    ratio_header = f"vs {baseline_name}" if baseline_name else "Ratio"

    print("## Warm Latency (ms, lower is better)\n")  # noqa: T201
    print(  # noqa: T201
        f"| Scenario | Engine | Cold (ms) | P50 (ms) | P95 (ms) | Mean (ms) | "
        f"Throughput (img/s) | Size (KB) | {ratio_header} |"
    )
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")  # noqa: T201
    for scenario_name, rows in by_scenario.items():
        base_p50 = (
            rows[baseline_name].p50_ms
            if baseline_name is not None and baseline_name in rows
            else None
        )
        for row in rows.values():
            ratio = (
                f"{base_p50 / row.p50_ms:.2f}x"
                if base_p50 is not None and row.p50_ms > 0
                else "—"
            )
            print(  # noqa: T201
                f"| `{scenario_name}` | `{row.engine}` | {row.cold_ms:.2f} | "
                f"{row.p50_ms:.2f} | {row.p95_ms:.2f} | {row.mean_ms:.2f} | "
                f"{row.imgs_per_sec:.1f} | {row.output_bytes / 1024:.1f} | {ratio} |"
            )

    if concurrencies:
        print("\n## Concurrent Throughput (img/s, higher is better)\n")  # noqa: T201
        print("| Scenario | Concurrency | Engine | Total (ms) | Throughput (img/s) |")  # noqa: T201
        print("| --- | ---: | --- | ---: | ---: |")  # noqa: T201
        for crow in concurrencies:
            print(  # noqa: T201
                f"| `{crow.scenario}` | {crow.concurrency} | `{crow.engine}` | "
                f"{crow.total_ms:.1f} | {crow.imgs_per_sec:.1f} |"
            )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--engines",
        help="Comma-separated engines (takumi-html,takumi-doc,litehtml,skia)",
    )
    parser.add_argument(
        "--scenarios",
        help="Comma-separated scenarios (og_card,text_dense,dom_grid,image_grid,micro_badge)",
    )
    parser.add_argument(
        "--format",
        choices=("png", "jpeg", "raw"),
        default="png",
        help="Output image format (raw = uncompressed RGBA/ARGB32 bitmap)",
    )
    parser.add_argument(
        "--scale",
        type=int,
        choices=(1, 2),
        default=1,
        help="Device pixel ratio / DPI multiplier",
    )
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--iterations", type=int, default=40)
    parser.add_argument(
        "--concurrency",
        default="1,4",
        help="Comma-separated concurrency levels for og_card throughput test",
    )
    parser.add_argument(
        "--concurrency-count",
        type=int,
        default=32,
        help="Total renders per concurrency measurement",
    )
    parser.add_argument("--save-outputs", type=Path)
    parser.add_argument("--json-out", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    image_format: ImageFormat = args.format
    all_scenarios = load_scenarios()
    scenario_names = (
        [s.strip() for s in args.scenarios.split(",") if s.strip()]
        if args.scenarios
        else list(all_scenarios)
    )
    scenarios = [all_scenarios[name] for name in scenario_names]
    requested_engines = (
        [e.strip() for e in args.engines.split(",") if e.strip()]
        if args.engines
        else None
    )
    engines = build_engines(requested_engines)
    if not engines:
        raise SystemExit("No benchmark engines available in this environment.")

    latencies: list[LatencyResult] = []
    concurrencies: list[ConcurrencyResult] = []
    levels = [int(x) for x in args.concurrency.split(",") if x.strip()]

    try:
        for scenario in scenarios:
            latencies.extend(
                measure_latency(
                    engine,
                    scenario,
                    image_format=image_format,
                    scale=args.scale,
                    warmup=args.warmup,
                    iterations=args.iterations,
                    save_dir=args.save_outputs,
                )
                for engine in engines
            )

        if levels and scenarios:
            target = scenarios[0]
            for level in levels:
                concurrencies.extend(
                    measure_concurrency(
                        engine,
                        target,
                        image_format=image_format,
                        scale=args.scale,
                        concurrency=level,
                        count=args.concurrency_count,
                    )
                    for engine in engines
                )
    finally:
        for engine in engines:
            engine.close()

    print_summary(
        engines,
        latencies,
        concurrencies,
        image_format=image_format,
        scale=args.scale,
        iterations=args.iterations,
    )

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "cpu": _cpu_model(),
            "cpus": os.cpu_count(),
            "platform": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
            "format": image_format,
            "scale": args.scale,
            "iterations": args.iterations,
            "engines": {e.name: e.version for e in engines},
            "latencies": [asdict(r) for r in latencies],
            "concurrencies": [asdict(r) for r in concurrencies],
        }
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
