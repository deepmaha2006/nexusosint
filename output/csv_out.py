from __future__ import annotations

import csv
from pathlib import Path
from datetime import datetime

from core.models import UsernameResult, Status


def save_username_csv(result: UsernameResult, path: str) -> str:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["site_name", "url", "status", "category", "response_time_s", "http_code"])
        for r in result.found + result.not_found + result.unknown + result.errors:
            writer.writerow([
                r.site_name, r.url, r.status.value,
                r.category, f"{r.response_time:.3f}", r.http_code,
            ])
    return path


def auto_filename(target: str, scan_type: str, output_dir: str = ".") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c for c in target if c.isalnum() or c in "._-")[:40]
    return str(Path(output_dir) / f"{scan_type}_{safe}_{ts}.csv")
