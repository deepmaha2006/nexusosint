from __future__ import annotations

import json
import dataclasses
from datetime import datetime
from pathlib import Path
from typing import Any

from core.models import UsernameResult, Status


def _to_dict(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    return obj


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NexusOSINT Report - {username}</title>
<style>
  :root {{
    --bg: #0d1117; --bg2: #161b22; --border: #30363d;
    --text: #c9d1d9; --dim: #8b949e; --cyan: #58a6ff;
    --green: #3fb950; --red: #f85149; --yellow: #d29922;
    --purple: #bc8cff; --orange: #d18616;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: 'Segoe UI', system-ui, sans-serif; padding: 24px; }}
  h1 {{ color: var(--cyan); font-size: 1.8rem; margin-bottom: 4px; }}
  .meta {{ color: var(--dim); font-size: 0.85rem; margin-bottom: 24px; }}
  .stats {{ display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }}
  .stat-card {{ background: var(--bg2); border: 1px solid var(--border); border-radius: 8px; padding: 16px 24px; text-align: center; min-width: 100px; }}
  .stat-card .num {{ font-size: 2rem; font-weight: 700; }}
  .stat-card .label {{ color: var(--dim); font-size: 0.8rem; margin-top: 4px; }}
  .found .num {{ color: var(--green); }}
  .notfound .num {{ color: var(--red); }}
  .unknown .num {{ color: var(--yellow); }}
  .total .num {{ color: var(--cyan); }}
  .filters {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; }}
  .filter-btn {{ background: var(--bg2); border: 1px solid var(--border); color: var(--text); padding: 4px 12px; border-radius: 20px; cursor: pointer; font-size: 0.8rem; transition: all 0.2s; }}
  .filter-btn:hover, .filter-btn.active {{ background: var(--cyan); color: #000; border-color: var(--cyan); }}
  .search-box {{ background: var(--bg2); border: 1px solid var(--border); color: var(--text); padding: 8px 14px; border-radius: 6px; width: 100%; max-width: 400px; margin-bottom: 16px; font-size: 0.9rem; }}
  .search-box:focus {{ outline: none; border-color: var(--cyan); }}
  table {{ width: 100%; border-collapse: collapse; background: var(--bg2); border-radius: 8px; overflow: hidden; border: 1px solid var(--border); }}
  th {{ background: #21262d; padding: 10px 14px; text-align: left; color: var(--dim); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; }}
  td {{ padding: 10px 14px; border-top: 1px solid var(--border); font-size: 0.875rem; }}
  tr:hover {{ background: rgba(255,255,255,0.03); }}
  .status-found {{ color: var(--green); }}
  .status-notfound {{ color: var(--red); }}
  .status-unknown {{ color: var(--yellow); }}
  .cat-badge {{ font-size: 0.7rem; padding: 2px 8px; border-radius: 10px; background: rgba(88,166,255,0.1); color: var(--cyan); border: 1px solid rgba(88,166,255,0.2); }}
  a {{ color: var(--cyan); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .hidden {{ display: none; }}
  .section-title {{ font-size: 1.1rem; color: var(--cyan); margin: 24px 0 12px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
</style>
</head>
<body>
<h1>🔍 NexusOSINT Report</h1>
<div class="meta">Target: <strong>{username}</strong> &nbsp;|&nbsp; {timestamp} &nbsp;|&nbsp; Scanned {total_sites} sites in {scan_time:.1f}s</div>

<div class="stats">
  <div class="stat-card found"><div class="num">{found_count}</div><div class="label">Found</div></div>
  <div class="stat-card notfound"><div class="num">{not_found_count}</div><div class="label">Not Found</div></div>
  <div class="stat-card unknown"><div class="num">{unknown_count}</div><div class="label">Unknown</div></div>
  <div class="stat-card total"><div class="num">{total_sites}</div><div class="label">Total Sites</div></div>
</div>

<h2 class="section-title">Found Accounts ({found_count})</h2>
<input type="text" class="search-box" id="searchBox" placeholder="Search by site name, URL or category..." onkeyup="filterTable()">
<div class="filters" id="catFilters">
  <button class="filter-btn active" onclick="filterByCategory(this, 'all')">All</button>
</div>

<table id="resultsTable">
<thead><tr><th>#</th><th>Site</th><th>Category</th><th>URL</th><th>Time</th></tr></thead>
<tbody id="resultsBody">
{rows}
</tbody>
</table>

<script>
const allRows = document.querySelectorAll('#resultsBody tr');
const categories = new Set();
allRows.forEach(r => {{
  const cat = r.dataset.category || '';
  if (cat) categories.add(cat);
}});

const filterDiv = document.getElementById('catFilters');
categories.forEach(cat => {{
  const btn = document.createElement('button');
  btn.className = 'filter-btn';
  btn.textContent = cat;
  btn.onclick = () => filterByCategory(btn, cat);
  filterDiv.appendChild(btn);
}});

function filterByCategory(btn, cat) {{
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  filterTable(cat);
}}

function filterTable(category) {{
  const q = document.getElementById('searchBox').value.toLowerCase();
  const activeCat = category || document.querySelector('.filter-btn.active')?.textContent || 'all';
  allRows.forEach(row => {{
    const text = row.textContent.toLowerCase();
    const cat = row.dataset.category || '';
    const matchSearch = !q || text.includes(q);
    const matchCat = activeCat === 'all' || cat === activeCat;
    row.style.display = matchSearch && matchCat ? '' : 'none';
  }});
}}
</script>
</body>
</html>"""


def build_rows(result: UsernameResult) -> str:
    rows = []
    for i, r in enumerate(result.found, 1):
        row = (
            f'<tr data-category="{r.category}">'
            f'<td>{i}</td>'
            f'<td><strong>{r.site_name}</strong></td>'
            f'<td><span class="cat-badge">{r.category}</span></td>'
            f'<td><a href="{r.url}" target="_blank">{r.url[:70]}{"…" if len(r.url) > 70 else ""}</a></td>'
            f'<td>{r.response_time:.2f}s</td>'
            f'</tr>'
        )
        rows.append(row)
    return "\n".join(rows)


def save_html(result: UsernameResult, path: str) -> str:
    rows = build_rows(result)
    html = HTML_TEMPLATE.format(
        username=result.username,
        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
        total_sites=result.total_sites,
        scan_time=result.scan_time,
        found_count=len(result.found),
        not_found_count=len(result.not_found),
        unknown_count=len(result.unknown),
        rows=rows,
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def auto_filename(target: str, scan_type: str, output_dir: str = ".") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c for c in target if c.isalnum() or c in "._-")[:40]
    return str(Path(output_dir) / f"{scan_type}_{safe}_{ts}.html")
