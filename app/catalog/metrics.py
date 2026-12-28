from collections import defaultdict
from threading import Lock


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


class MetricsRegistry:
    def __init__(self, app_version: str, environment: str) -> None:
        self._lock = Lock()
        self._app_version = app_version
        self._environment = environment
        self._request_counts: dict[tuple[str, str, str], int] = defaultdict(int)
        self._request_duration_sums: dict[tuple[str, str], float] = defaultdict(float)
        self._request_duration_counts: dict[tuple[str, str], int] = defaultdict(int)
        self._search_counts: dict[str, int] = {"hit": 0, "empty": 0}

    def observe_search(self, *, has_results: bool) -> None:
        outcome = "hit" if has_results else "empty"
        with self._lock:
            self._search_counts[outcome] += 1

    def observe_request(
        self,
        *,
        method: str,
        path: str,
        status_code: int,
        duration_seconds: float,
    ) -> None:
        key_count = (method, path, str(status_code))
        key_duration = (method, path)
        with self._lock:
            self._request_counts[key_count] += 1
            self._request_duration_sums[key_duration] += duration_seconds
            self._request_duration_counts[key_duration] += 1

    def render_prometheus(self) -> str:
        lines = [
            "# HELP catalog_app_info Static metadata about the Catalog application.",
            "# TYPE catalog_app_info gauge",
            (
                f'catalog_app_info{{version="{_escape_label(self._app_version)}",'
                f'environment="{_escape_label(self._environment)}"}} 1'
            ),
            "# HELP catalog_http_requests_total Total HTTP requests handled.",
            "# TYPE catalog_http_requests_total counter",
        ]
        with self._lock:
            for (method, path, status), count in sorted(self._request_counts.items()):
                lines.append(
                    f'catalog_http_requests_total{{method="{_escape_label(method)}",'
                    f'path="{_escape_label(path)}",status="{_escape_label(status)}"}} {count}'
                )
            lines.extend(
                [
                    (
                        "# HELP catalog_http_request_duration_seconds "
                        "HTTP request duration in seconds."
                    ),
                    "# TYPE catalog_http_request_duration_seconds summary",
                ]
            )
            for (method, path), total in sorted(self._request_duration_sums.items()):
                count = self._request_duration_counts[(method, path)]
                escaped_method = _escape_label(method)
                escaped_path = _escape_label(path)
                lines.append(
                    f'catalog_http_request_duration_seconds_sum{{method="{escaped_method}",'
                    f'path="{escaped_path}"}} {total:.6f}'
                )
                lines.append(
                    f'catalog_http_request_duration_seconds_count{{method="{escaped_method}",'
                    f'path="{escaped_path}"}} {count}'
                )
            lines.extend(
                [
                    (
                        "# HELP catalog_product_searches_total "
                        "Total public product searches by outcome."
                    ),
                    "# TYPE catalog_product_searches_total counter",
                ]
            )
            for outcome in ("hit", "empty"):
                lines.append(
                    f'catalog_product_searches_total{{outcome="{outcome}"}} '
                    f"{self._search_counts[outcome]}"
                )
        return "\n".join(lines) + "\n"
