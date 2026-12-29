"""Time the same BM25 workload with fresh and shared corpus statistics."""

from time import perf_counter_ns
from statistics import median
import platform
from retrieval import suggest, build_index, search
from server import ARTICLES, SAMPLES

articles = [dict(title=t, body=b) for t, b in ARTICLES]
tickets = [dict(name=n, subject=s, body=b) for n, s, b in SAMPLES]
# Policy titles in seed order. None means the assistant should defer.
expected = [0, 1, 2, 3, None, 4, 5]


def naive():
    return [suggest(ticket, articles) for ticket in tickets]


def shared():
    index = build_index(articles)
    return [search(ticket, index) for ticket in tickets]


def evaluate(results):
    predictions = [
        articles.index(
            next(a for a in articles if a["title"] == r["sources"][0]["title"])
        )
        if r["draft"]
        else None
        for r in results
    ]
    return sum(p == e for p, e in zip(predictions, expected))


if __name__ == "__main__":
    print(platform.python_version(), platform.machine())
    assert naive() == shared()
    methods = [naive, shared]
    times = {m: [] for m in methods}
    for i in range(550):
        for method in methods:
            start = perf_counter_ns()
            result = method()
            elapsed = (perf_counter_ns() - start) / 1e6
            if i >= 50:
                times[method].append(elapsed)
        methods.reverse()
    for method, latencies in times.items():
        print(
            method.__name__,
            f"p50 {median(latencies):.4f} ms, p95 {sorted(latencies)[474]:.4f} ms, policy decisions {evaluate(method())}/{len(expected)}",
        )
