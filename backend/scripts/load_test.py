"""
Load Balancing & Latency Benchmark Script for Memora Gateway.

Tests horizontal scaling behind Nginx (`upstream backend_cluster`) and reports:
- Throughput (RPS)
- Latency percentiles (avg, p50, p95, p99)
- HTTP status breakdown (including 429 rate limiting)
- Per-instance distribution via `X-Instance-ID` and `X-Upstream-Addr` headers.

Usage:
    python3 backend/scripts/load_test.py --url http://localhost/api/health -n 200 -c 20
"""

import argparse
import statistics
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional


def send_request(url: str, headers: dict[str, str], timeout: float) -> tuple[int, float, str, str]:
    """Execute a single HTTP GET request and capture status, latency, and instance headers."""
    req = urllib.request.Request(url, headers=headers, method="GET")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            elapsed_ms = (time.perf_counter() - t0) * 1000
            inst = resp.headers.get("X-Instance-ID", "unknown")
            upstream = resp.headers.get("X-Upstream-Addr", "direct")
            return resp.status, elapsed_ms, inst, upstream
    except urllib.error.HTTPError as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000
        inst = exc.headers.get("X-Instance-ID", "gateway") if exc.headers else "gateway"
        upstream = exc.headers.get("X-Upstream-Addr", "gateway") if exc.headers else "gateway"
        return exc.code, elapsed_ms, inst, upstream
    except Exception:
        elapsed_ms = (time.perf_counter() - t0) * 1000
        return 0, elapsed_ms, "error", "error"


def percentile(sorted_values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile from a sorted list."""
    if not sorted_values:
        return 0.0
    idx = (len(sorted_values) - 1) * (pct / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = idx - lo
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac


def run_benchmark(url: str, total_requests: int, concurrency: int, token: Optional[str], timeout: float) -> None:
    """Run concurrent HTTP requests and print structured benchmark results."""
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    statuses: Counter[int] = Counter()
    instances: Counter[str] = Counter()
    upstreams: Counter[str] = Counter()
    latencies: list[float] = []

    print(f"\nRunning load test: {total_requests} requests, concurrency={concurrency}")
    print(f"Target URL: {url}\n")

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(send_request, url, headers, timeout) for _ in range(total_requests)]
        for fut in as_completed(futures):
            code, latency_ms, inst, upstream = fut.result()
            statuses[code] += 1
            instances[inst] += 1
            upstreams[upstream] += 1
            latencies.append(latency_ms)

    total_time = max(time.perf_counter() - start, 1e-6)
    latencies.sort()

    print("=== Summary ===")
    print(f"Total time     : {total_time:.2f} s")
    print(f"Throughput     : {total_requests / total_time:.2f} req/s")
    print(f"Latency avg    : {statistics.mean(latencies):.2f} ms")
    print(f"Latency p50    : {percentile(latencies, 50):.2f} ms")
    print(f"Latency p95    : {percentile(latencies, 95):.2f} ms")
    print(f"Latency p99    : {percentile(latencies, 99):.2f} ms")

    print("\n=== HTTP Status Breakdown ===")
    for code, count in sorted(statuses.items()):
        print(f"  HTTP {code}: {count} ({count / total_requests * 100:.1f}%)")

    print("\n=== Backend Instance Distribution (X-Instance-ID) ===")
    for inst, count in instances.most_common():
        print(f"  {inst}: {count} ({count / total_requests * 100:.1f}%)")

    print("\n=== Nginx Upstream Addresses (X-Upstream-Addr) ===")
    for addr, count in upstreams.most_common():
        print(f"  {addr}: {count} ({count / total_requests * 100:.1f}%)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Memora Gateway Load Balancing & Latency Benchmark")
    parser.add_argument("--url", default="http://localhost/api/health", help="Target endpoint URL")
    parser.add_argument("-n", "--requests", type=int, default=200, help="Total number of requests")
    parser.add_argument("-c", "--concurrency", type=int, default=20, help="Concurrent worker threads")
    parser.add_argument("--token", default=None, help="Optional Bearer JWT token")
    parser.add_argument("--timeout", type=float, default=5.0, help="Per-request timeout in seconds")
    args = parser.parse_args()
    run_benchmark(args.url, args.requests, args.concurrency, args.token, args.timeout)


if __name__ == "__main__":
    main()
