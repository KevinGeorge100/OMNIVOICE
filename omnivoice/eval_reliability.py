"""Repeated-trial reliability for tool-using voice agents.

``pass^k`` (Yao et al., tau-bench) is the probability that an agent succeeds on
*all* of k independent attempts at the same task.  A single pass rate hides
inconsistency; pass^k exposes it.  Given ``n`` recorded attempts of which ``c``
succeeded, the unbiased estimator is ``C(c, k) / C(n, k)``.

Only attempts that really happened may be passed in.  A deterministic harness
(every attempt identical) gives pass^k = 1 trivially and says nothing about
reliability; use this on stochastic runs such as live-provider loopback.
"""

from math import comb


def pass_hat_k(n: int, c: int, k: int) -> float:
    """Unbiased estimate of P(all k attempts succeed) from n attempts, c successes."""
    if not (isinstance(n, int) and isinstance(c, int) and isinstance(k, int)):
        raise TypeError("n, c and k must be integers")
    if n <= 0 or k <= 0 or k > n or not 0 <= c <= n:
        raise ValueError("need 1 <= k <= n and 0 <= c <= n")
    return comb(c, k) / comb(n, k)


def reliability_curve(n: int, c: int) -> dict[int, float]:
    """pass^k for k = 1..n."""
    return {k: round(pass_hat_k(n, c, k), 6) for k in range(1, n + 1)}


def per_task_pass_hat_k(results: dict[str, list[bool]], k: int) -> float:
    """Mean pass^k across tasks; each task needs at least k attempts."""
    if not results:
        raise ValueError("no tasks")
    values = []
    for task, outcomes in results.items():
        if len(outcomes) < k:
            raise ValueError(f"task {task!r} has {len(outcomes)} attempts, fewer than k={k}")
        values.append(pass_hat_k(len(outcomes), sum(bool(x) for x in outcomes), k))
    return sum(values) / len(values)
