#!/usr/bin/env python3
"""
NexusOSINT Web Server
Run: python server.py
Then open http://localhost:8080
"""
from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional, AsyncGenerator

sys.path.insert(0, str(Path(__file__).parent))

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False
    print("Install FastAPI: pip install fastapi uvicorn")
    sys.exit(1)

from core.scanner import AsyncScanner
from core.models import Status

app = FastAPI(
    title="NexusOSINT API",
    description="Open-Source Intelligence Platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)


@app.get("/", response_class=HTMLResponse)
async def index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return HTMLResponse(index_file.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>NexusOSINT</h1><p>static/index.html not found</p>")


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.websocket("/ws/username")
async def ws_username(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        username = data.get("username", "").strip()
        categories = data.get("categories") or None
        nsfw = data.get("nsfw", False)
        timeout = min(int(data.get("timeout", 10)), 30)
        concurrent = min(int(data.get("concurrent", 50)), 100)

        if not username:
            await websocket.send_json({"type": "error", "message": "Username required"})
            return

        await websocket.send_json({"type": "start", "username": username, "message": f"Scanning {username}..."})

        from modules.username import scan_username, validate_username, load_sites, filter_sites, build_scan_tasks

        valid, msg = validate_username(username)
        if not valid:
            await websocket.send_json({"type": "error", "message": msg})
            return

        cat_list = [c.strip() for c in categories.split(",")] if categories else None
        all_sites = load_sites()
        sites = filter_sites(all_sites, categories=cat_list, nsfw=nsfw)
        tasks = build_scan_tasks(username, sites)

        total = len(tasks)
        await websocket.send_json({"type": "total", "total": total})

        found_count = 0
        scanned = 0
        start_time = time.monotonic()

        scanner = AsyncScanner(max_concurrent=concurrent, timeout=timeout)

        async with scanner:
            async def check_and_send(task: dict):
                nonlocal found_count, scanned
                result = await scanner.check_site(**task)
                scanned += 1

                msg = {
                    "type": "result",
                    "site": result.site_name,
                    "url": result.url,
                    "status": result.status.value,
                    "category": result.category,
                    "time": round(result.response_time, 3),
                    "scanned": scanned,
                    "total": total,
                }

                if result.status == Status.FOUND:
                    found_count += 1
                    msg["found_count"] = found_count

                try:
                    await websocket.send_json(msg)
                except Exception:
                    pass

                return result

            await asyncio.gather(*[check_and_send(t) for t in tasks])

        elapsed = time.monotonic() - start_time
        await websocket.send_json({
            "type": "done",
            "username": username,
            "found": found_count,
            "total": total,
            "time": round(elapsed, 2),
        })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


@app.websocket("/ws/email")
async def ws_email(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        email = data.get("email", "").strip()
        hibp_key = data.get("hibp_key", "") or None

        if not email:
            await websocket.send_json({"type": "error", "message": "Email required"})
            return

        await websocket.send_json({"type": "start", "message": f"Investigating {email}..."})

        from modules.email_scan import scan_email
        scanner = AsyncScanner(max_concurrent=20, timeout=10)
        async with scanner:
            result = await scan_email(email, scanner, hibp_api_key=hibp_key)

        await websocket.send_json({
            "type": "done",
            "result": dataclasses.asdict(result),
        })
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


@app.websocket("/ws/phone")
async def ws_phone(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        number = data.get("number", "").strip()
        country = data.get("country", "US").upper()

        if not number:
            await websocket.send_json({"type": "error", "message": "Phone number required"})
            return

        await websocket.send_json({"type": "start", "message": f"Looking up {number}..."})

        from modules.phone import scan_phone
        scanner = AsyncScanner(max_concurrent=5, timeout=10)
        async with scanner:
            result = await scan_phone(number, scanner, country_hint=country)

        await websocket.send_json({
            "type": "done",
            "result": dataclasses.asdict(result),
        })
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


@app.websocket("/ws/domain")
async def ws_domain(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        target = data.get("target", "").strip()

        if not target:
            await websocket.send_json({"type": "error", "message": "Domain required"})
            return

        await websocket.send_json({"type": "start", "message": f"Investigating {target}..."})

        from modules.domain import scan_domain
        scanner = AsyncScanner(max_concurrent=10, timeout=15)
        async with scanner:
            result = await scan_domain(target, scanner)

        await websocket.send_json({
            "type": "done",
            "result": dataclasses.asdict(result),
        })
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


@app.websocket("/ws/person")
async def ws_person(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        name = data.get("name", "").strip()
        location = data.get("location", "")
        company = data.get("company", "")

        if not name:
            await websocket.send_json({"type": "error", "message": "Name required"})
            return

        await websocket.send_json({"type": "start", "message": f"Searching for {name}..."})

        from modules.person import scan_person
        scanner = AsyncScanner(max_concurrent=10, timeout=10)
        async with scanner:
            result = await scan_person(name, location=location, company=company, scanner=scanner)

        await websocket.send_json({
            "type": "done",
            "result": dataclasses.asdict(result),
        })
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    host = os.environ.get("HOST", "0.0.0.0")
    print(f"\n  NexusOSINT Web Server")
    print(f"  → http://localhost:{port}\n")
    uvicorn.run(
        "server:app",
        host=host,
        port=port,
        reload=False,
        log_level="warning",
    )
