from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Optional

from core.models import SiteResult, Status, UsernameResult
from core.scanner import AsyncScanner

SITES_JSON = Path(__file__).parent.parent / "data" / "sites.json"


def load_sites() -> dict:
    with open(SITES_JSON, encoding="utf-8") as f:
        return json.load(f)


def filter_sites(
    sites: dict,
    categories: Optional[list[str]] = None,
    nsfw: bool = False,
    tags: Optional[list[str]] = None,
) -> dict:
    result = {}
    for name, data in sites.items():
        if not nsfw and data.get("isNSFW", False):
            continue
        if categories and data.get("category", "") not in categories:
            continue
        if tags:
            site_tags = set(data.get("tags", []))
            if not site_tags.intersection(tags):
                continue
        result[name] = data
    return result


def build_scan_tasks(username: str, sites: dict) -> list[dict]:
    tasks = []
    for site_name, data in sites.items():
        url = data["url"].replace("{username}", username)
        url_probe = data.get("urlProbe")
        if url_probe:
            url_probe = url_probe.replace("{username}", username)

        tasks.append(
            {
                "site_name": site_name,
                "url": url,
                "url_probe": url_probe,
                "error_type": data.get("errorType", "status_code"),
                "error_code": data.get("errorCode"),
                "error_msg": data.get("errorMsg"),
                "category": data.get("category", "unknown"),
                "is_nsfw": data.get("isNSFW", False),
                "regex_check": data.get("regexCheck"),
            }
        )
    return tasks


def validate_username(username: str) -> tuple[bool, str]:
    if not username:
        return False, "Username cannot be empty"
    if len(username) > 64:
        return False, "Username too long (max 64 characters)"
    if not re.match(r"^[a-zA-Z0-9._\-]+$", username):
        return False, "Username contains invalid characters"
    return True, ""


async def scan_username(
    username: str,
    scanner: AsyncScanner,
    categories: Optional[list[str]] = None,
    nsfw: bool = False,
    show_progress: bool = True,
    found_callback=None,
) -> UsernameResult:
    all_sites = load_sites()
    sites = filter_sites(all_sites, categories=categories, nsfw=nsfw)
    tasks = build_scan_tasks(username, sites)

    start = time.monotonic()

    results = await scanner.scan_sites(
        tasks,
        progress_callback=found_callback,
        show_progress=show_progress,
    )

    elapsed = time.monotonic() - start

    found = [r for r in results if r.status == Status.FOUND]
    not_found = [r for r in results if r.status == Status.NOT_FOUND]
    unknown = [r for r in results if r.status in (Status.UNKNOWN, Status.RATE_LIMITED)]
    errors = [r for r in results if r.status == Status.ERROR]

    found.sort(key=lambda r: r.category)

    return UsernameResult(
        username=username,
        found=found,
        not_found=not_found,
        unknown=unknown,
        errors=errors,
        scan_time=elapsed,
        total_sites=len(tasks),
    )
