from __future__ import annotations

import dataclasses
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from core.models import UsernameResult, EmailResult, PhoneResult, DomainResult, PersonResult


def _default(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def save_json(data: Any, path: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, default=_default, indent=2, ensure_ascii=False)
    return path


def auto_filename(target: str, scan_type: str, output_dir: str = ".") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c for c in target if c.isalnum() or c in "._-")[:40]
    return str(Path(output_dir) / f"{scan_type}_{safe}_{ts}.json")
