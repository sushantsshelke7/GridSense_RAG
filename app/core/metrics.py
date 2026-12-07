import threading
from collections import defaultdict

_lock = threading.Lock()
_count = defaultdict(int)
_latency_sum = defaultdict(float)


def record(path: str, status: int, seconds: float) -> None:
    with _lock:
        _count[(path, status)] += 1
        _latency_sum[path] += seconds


def render(index_version: str, llm: str) -> str:
    lines = ["# TYPE knowledge_requests_total counter"]
    with _lock:
        for (path, status), n in sorted(_count.items()):
            lines.append(f'knowledge_requests_total{{path="{path}",status="{status}"}} {n}')
        lines.append("# TYPE knowledge_request_seconds_sum counter")
        for path, s in sorted(_latency_sum.items()):
            lines.append(f'knowledge_request_seconds_sum{{path="{path}"}} {s:.4f}')
    lines.append(f'knowledge_info{{index_version="{index_version}",llm="{llm}"}} 1')
    return "\n".join(lines) + "\n"