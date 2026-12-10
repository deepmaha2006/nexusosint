"""
NexusOSINT Vercel API
Serverless functions for Vercel deployment (top-100 site scan, REST endpoints)
"""
from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

# Vercel puts project root at /var/task
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="NexusOSINT API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Top 100 priority sites for Vercel (limited timeout)
TOP_PRIORITY_CATEGORIES = {"social", "tech", "gaming", "music", "video", "professional"}
VERCEL_MAX_SITES = 100
VERCEL_TIMEOUT = 7
VERCEL_CONCURRENT = 60


def _load_top_sites() -> dict:
    """Load only top-priority sites for Vercel."""
    try:
        data_path = Path(__file__).parent.parent / "data" / "sites.json"
        with open(data_path, "r", encoding="utf-8") as f:
            all_sites = json.load(f)

        priority = {k: v for k, v in all_sites.items()
                    if v.get("category") in TOP_PRIORITY_CATEGORIES}
        rest = {k: v for k, v in all_sites.items()
                if v.get("category") not in TOP_PRIORITY_CATEGORIES}

        combined = {**priority, **rest}
        return dict(list(combined.items())[:VERCEL_MAX_SITES])
    except Exception:
        return {}


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0", "mode": "vercel"}


@app.get("/api/sites")
async def list_sites():
    sites = _load_top_sites()
    return {"total": len(sites), "sites": list(sites.keys())}


@app.get("/api/username")
async def scan_username(
    q: str,
    nsfw: str = "0",
    categories: Optional[str] = None,
):
    username = q.strip()
    if not username or len(username) > 50:
        return JSONResponse({"error": "Invalid username"}, status_code=400)

    # Strip non-alphanumeric (security: prevent injection via URL)
    import re
    if not re.match(r'^[a-zA-Z0-9._\-]{1,50}$', username):
        return JSONResponse({"error": "Username contains invalid characters"}, status_code=400)

    include_nsfw = nsfw == "1"
    cat_filter = {c.strip() for c in categories.split(",")} if categories else None

    sites = _load_top_sites()
    if cat_filter:
        sites = {k: v for k, v in sites.items() if v.get("category") in cat_filter}
    if not include_nsfw:
        sites = {k: v for k, v in sites.items() if not v.get("isNSFW")}

    async def stream_results():
        try:
            from core.scanner import AsyncScanner
            from core.models import Status

            total = len(sites)
            yield f"data: {json.dumps({'type': 'start', 'total': total, 'username': username})}\n\n"

            found_count = 0
            scanned = 0
            start_time = time.monotonic()
            queue: asyncio.Queue = asyncio.Queue()

            scanner = AsyncScanner(
                max_concurrent=VERCEL_CONCURRENT,
                timeout=VERCEL_TIMEOUT,
            )

            async def check_one(site_name: str, site_data: dict):
                nonlocal found_count, scanned
                url_template = site_data.get("url", "")
                url = url_template.replace("{username}", username)
                url_probe_template = site_data.get("urlProbe") or ""
                url_probe = url_probe_template.replace("{username}", username) if url_probe_template else None

                result = await scanner.check_site(
                    site_name=site_name,
                    url=url,
                    url_probe=url_probe,
                    error_type=site_data.get("errorType", "status_code"),
                    error_code=site_data.get("errorCode", 404),
                    error_msg=site_data.get("errorMsg"),
                    category=site_data.get("category", "unknown"),
                    is_nsfw=site_data.get("isNSFW", False),
                    regex_check=site_data.get("regexCheck"),
                )
                scanned += 1
                if result.status == Status.FOUND:
                    found_count += 1
                await queue.put(result)

            async def run_scan():
                async with scanner:
                    await asyncio.gather(*[
                        check_one(name, data)
                        for name, data in sites.items()
                    ])
                await queue.put(None)  # sentinel

            asyncio.create_task(run_scan())

            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=VERCEL_TIMEOUT + 2)
                except asyncio.TimeoutError:
                    break
                if item is None:
                    break

                msg = {
                    "type": "result",
                    "site": item.site_name,
                    "url": item.url,
                    "status": item.status.value,
                    "category": item.category,
                    "time": round(item.response_time, 3),
                    "scanned": scanned,
                    "total": total,
                }
                yield f"data: {json.dumps(msg)}\n\n"

            elapsed = time.monotonic() - start_time
            yield f"data: {json.dumps({'type': 'done', 'found': found_count, 'total': total, 'time': round(elapsed, 2)})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        stream_results(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.post("/api/email")
async def scan_email_endpoint(request: Request):
    try:
        body = await request.json()
        email = body.get("email", "").strip()
        hibp_key = body.get("hibp_key") or None

        if not email:
            return JSONResponse({"error": "Email required"}, status_code=400)

        from core.scanner import AsyncScanner
        from modules.email_scan import scan_email

        scanner = AsyncScanner(max_concurrent=20, timeout=10)
        async with scanner:
            result = await scan_email(email, scanner, hibp_api_key=hibp_key)

        return JSONResponse({"result": dataclasses.asdict(result)})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/api/phone")
async def scan_phone_endpoint(request: Request):
    try:
        body = await request.json()
        number = body.get("number", "").strip()
        country = body.get("country", "US").upper()

        if not number:
            return JSONResponse({"error": "Phone number required"}, status_code=400)

        from core.scanner import AsyncScanner
        from modules.phone import scan_phone

        scanner = AsyncScanner(max_concurrent=5, timeout=10)
        async with scanner:
            result = await scan_phone(number, scanner, country_hint=country)

        return JSONResponse({"result": dataclasses.asdict(result)})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/api/domain")
async def scan_domain_endpoint(request: Request):
    try:
        body = await request.json()
        target = body.get("target", "").strip()

        if not target:
            return JSONResponse({"error": "Domain required"}, status_code=400)

        from core.scanner import AsyncScanner
        from modules.domain import scan_domain

        scanner = AsyncScanner(max_concurrent=10, timeout=15)
        async with scanner:
            result = await scan_domain(target, scanner)

        return JSONResponse({"result": dataclasses.asdict(result)})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/api/person")
async def scan_person_endpoint(request: Request):
    try:
        body = await request.json()
        name = body.get("name", "").strip()
        location = body.get("location", "")
        company = body.get("company", "")

        if not name:
            return JSONResponse({"error": "Name required"}, status_code=400)

        from core.scanner import AsyncScanner
        from modules.person import scan_person

        scanner = AsyncScanner(max_concurrent=10, timeout=10)
        async with scanner:
            result = await scan_person(name, location=location, company=company, scanner=scanner)

        return JSONResponse({"result": dataclasses.asdict(result)})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)
