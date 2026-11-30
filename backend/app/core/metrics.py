import threading
from typing import Any, Dict, Optional, Tuple


class PrometheusMetricsRegistry:
    """
    BL-4.6b In-memory Prometheus metrics registry.
    Tracks HTTP request durations (histogram/summary), total request counts,
    429 rate limit exceeded counters, and connection pool gauges.
    """

    def __init__(self):
        self._lock = threading.Lock()
        # Key: (method, path, status) -> count
        self._requests_total: Dict[Tuple[str, str, int], int] = {}
        # Key: (method, path, status) -> total seconds
        self._duration_seconds_sum: Dict[Tuple[str, str, int], float] = {}
        # Key: limiter_name -> count of 429 rejections
        self._rate_limits_total: Dict[str, int] = {}

    def record_request(
        self, method: str, path: str, status_code: int, duration_seconds: float
    ) -> None:
        key = (method.upper(), path, int(status_code))
        with self._lock:
            self._requests_total[key] = self._requests_total.get(key, 0) + 1
            self._duration_seconds_sum[key] = (
                self._duration_seconds_sum.get(key, 0.0) + duration_seconds
            )

    def record_rate_limit(self, limiter: str = "generic") -> None:
        with self._lock:
            self._rate_limits_total[limiter] = (
                self._rate_limits_total.get(limiter, 0) + 1
            )

    def generate_metrics_text(self, db_engine: Optional[Any] = None) -> str:
        """Serialize registered metrics to Prometheus plain-text format (v0.0.4)."""
        lines = []

        # 1. Total HTTP requests
        lines.append("# HELP http_requests_total Total number of HTTP requests processed.")
        lines.append("# TYPE http_requests_total counter")
        with self._lock:
            if not self._requests_total:
                lines.append('http_requests_total{method="GET",path="/",status="200"} 0')
            for (m, p, s), count in sorted(self._requests_total.items()):
                lines.append(f'http_requests_total{{method="{m}",path="{p}",status="{s}"}} {count}')

        # 2. Latency summary / histogram
        lines.append("")
        lines.append("# HELP http_request_duration_seconds Total time spent processing HTTP requests.")
        lines.append("# TYPE http_request_duration_seconds summary")
        with self._lock:
            for (m, p, s), duration_sum in sorted(self._duration_seconds_sum.items()):
                count = self._requests_total.get((m, p, s), 0)
                lines.append(f'http_request_duration_seconds_sum{{method="{m}",path="{p}",status="{s}"}} {duration_sum:.6f}')
                lines.append(f'http_request_duration_seconds_count{{method="{m}",path="{p}",status="{s}"}} {count}')

        # 3. Rate limit rejections
        lines.append("")
        lines.append("# HELP http_rate_limit_exceeded_total Total number of requests rejected with 429 Too Many Requests.")
        lines.append("# TYPE http_rate_limit_exceeded_total counter")
        with self._lock:
            if not self._rate_limits_total:
                lines.append('http_rate_limit_exceeded_total{limiter="generic"} 0')
            for limiter, count in sorted(self._rate_limits_total.items()):
                lines.append(f'http_rate_limit_exceeded_total{{limiter="{limiter}"}} {count}')

        # 4. Database Connection Pool Gauges
        lines.append("")
        lines.append("# HELP db_pool_size Configured base database connection pool size.")
        lines.append("# TYPE db_pool_size gauge")
        pool_size = 0
        checked_in = 0
        checked_out = 0
        overflow = 0

        if db_engine is not None and hasattr(db_engine, "pool"):
            pool = db_engine.pool
            pool_size = getattr(pool, "size", lambda: 0)() if callable(getattr(pool, "size", None)) else getattr(pool, "size", 0)
            checked_in = getattr(pool, "checkedin", lambda: 0)() if callable(getattr(pool, "checkedin", None)) else getattr(pool, "checkedin", 0)
            checked_out = getattr(pool, "checkedout", lambda: 0)() if callable(getattr(pool, "checkedout", None)) else getattr(pool, "checkedout", 0)
            overflow = getattr(pool, "overflow", lambda: 0)() if callable(getattr(pool, "overflow", None)) else getattr(pool, "overflow", 0)

        lines.append(f"db_pool_size {pool_size}")
        lines.append("")
        lines.append("# HELP db_pool_checked_in_connections Idle connections available in database pool.")
        lines.append("# TYPE db_pool_checked_in_connections gauge")
        lines.append(f"db_pool_checked_in_connections {checked_in}")
        lines.append("")
        lines.append("# HELP db_pool_checked_out_connections Connections currently leased from database pool.")
        lines.append("# TYPE db_pool_checked_out_connections gauge")
        lines.append(f"db_pool_checked_out_connections {checked_out}")
        lines.append("")
        lines.append("# HELP db_pool_overflow Connections created beyond base pool size.")
        lines.append("# TYPE db_pool_overflow gauge")
        lines.append(f"db_pool_overflow {overflow}")
        lines.append("")

        return "\n".join(lines)


metrics_registry = PrometheusMetricsRegistry()
