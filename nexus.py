#!/usr/bin/env python3
"""
NexusOSINT - Open Source Intelligence Platform
Cross-platform OSINT tool for Windows and Linux
"""
from __future__ import annotations

import sys
import os
from pathlib import Path
from typing import Optional, List

# Ensure project root is in path
sys.path.insert(0, str(Path(__file__).parent))

import typer
from rich.console import Console
from rich.prompt import Confirm

from core.scanner import AsyncScanner, run_async
from output.console import (
    print_banner, print_username_results, print_email_results,
    print_phone_results, print_domain_results, print_person_results,
    print_summary,
)

app = typer.Typer(
    name="nexus",
    help="NexusOSINT - Find anyone, anywhere on the internet.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
console = Console()


def _make_scanner(
    timeout: int = 10,
    concurrent: int = 50,
    proxy: Optional[str] = None,
    delay: float = 0.0,
) -> AsyncScanner:
    return AsyncScanner(
        max_concurrent=concurrent,
        timeout=timeout,
        proxy=proxy,
        delay=delay,
    )


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        print_banner()
        console.print("[dim]  Use --help for usage information[/dim]\n")


@app.command("username", help="Hunt a username across 500+ platforms.")
def cmd_username(
    username: str = typer.Argument(..., help="Username to search"),
    output: Optional[str] = typer.Option(None, "-o", "--output", help="Output directory (default: current dir)"),
    json: bool = typer.Option(False, "--json", help="Save JSON report"),
    csv: bool = typer.Option(False, "--csv", help="Save CSV report"),
    html: bool = typer.Option(True, "--html/--no-html", help="Save HTML report"),
    not_found: bool = typer.Option(False, "--not-found", help="Also show sites where not found"),
    nsfw: bool = typer.Option(False, "--nsfw", help="Include NSFW sites"),
    categories: Optional[str] = typer.Option(None, "-c", "--categories", help="Comma-separated categories: social,tech,gaming,..."),
    timeout: int = typer.Option(10, "-t", "--timeout", help="Request timeout in seconds"),
    concurrent: int = typer.Option(50, "--concurrent", help="Max concurrent requests"),
    proxy: Optional[str] = typer.Option(None, "--proxy", help="HTTP/SOCKS5 proxy URL"),
    delay: float = typer.Option(0.0, "--delay", help="Delay between requests (seconds)"),
    no_banner: bool = typer.Option(False, "--no-banner", help="Skip banner"),
) -> None:
    if not no_banner:
        print_banner()

    from modules.username import scan_username, validate_username

    valid, msg = validate_username(username)
    if not valid:
        console.print(f"[red]Error:[/red] {msg}")
        raise typer.Exit(1)

    cat_list = [c.strip() for c in categories.split(",")] if categories else None
    output_dir = output or "."
    os.makedirs(output_dir, exist_ok=True)

    scanner = _make_scanner(timeout=timeout, concurrent=concurrent, proxy=proxy, delay=delay)

    console.print(f"[cyan]Scanning username:[/cyan] [bold]{username}[/bold]")

    async def _run():
        async with scanner:
            return await scan_username(
                username=username,
                scanner=scanner,
                categories=cat_list,
                nsfw=nsfw,
                show_progress=True,
            )

    result = run_async(_run())
    print_username_results(result, show_not_found=not_found)

    output_files = []

    if html:
        from output.html_out import save_html, auto_filename as html_fn
        path = html_fn(username, "username", output_dir)
        save_html(result, path)
        output_files.append(path)

    if json:
        from output.json_out import save_json, auto_filename as json_fn
        import dataclasses
        path = json_fn(username, "username", output_dir)
        save_json(dataclasses.asdict(result), path)
        output_files.append(path)

    if csv:
        from output.csv_out import save_username_csv, auto_filename as csv_fn
        path = csv_fn(username, "username", output_dir)
        save_username_csv(result, path)
        output_files.append(path)

    print_summary(username, len(result.found), result.total_sites, output_files)


@app.command("email", help="Investigate an email address.")
def cmd_email(
    email: str = typer.Argument(..., help="Email address to investigate"),
    hibp_key: Optional[str] = typer.Option(None, "--hibp-key", envvar="HIBP_API_KEY", help="HaveIBeenPwned API key"),
    also_username: bool = typer.Option(False, "--also-username", help="Also run username search on derived usernames"),
    timeout: int = typer.Option(10, "-t", "--timeout"),
    concurrent: int = typer.Option(30, "--concurrent"),
    no_banner: bool = typer.Option(False, "--no-banner"),
) -> None:
    if not no_banner:
        print_banner()

    from modules.email_scan import scan_email

    scanner = _make_scanner(timeout=timeout, concurrent=concurrent)

    console.print(f"[cyan]Investigating email:[/cyan] [bold]{email}[/bold]")

    async def _run():
        async with scanner:
            return await scan_email(email, scanner, hibp_api_key=hibp_key)

    result = run_async(_run())
    print_email_results(result)

    if also_username and result.associated_usernames:
        console.print("[dim]Running username search on derived usernames...[/dim]")
        from modules.username import scan_username, validate_username
        for un in result.associated_usernames[:3]:
            valid, _ = validate_username(un)
            if not valid:
                continue
            async def _run_un(u=un):
                async with _make_scanner(timeout=timeout, concurrent=concurrent):
                    return await scan_username(u, scanner=_make_scanner(timeout=timeout, concurrent=concurrent), show_progress=True)
            un_result = run_async(_run_un())
            print_username_results(un_result)


@app.command("phone", help="Look up a phone number.")
def cmd_phone(
    number: str = typer.Argument(..., help="Phone number (e.g. +1-555-867-5309)"),
    country: str = typer.Option("US", "--country", "-cc", help="Default country code hint (ISO 3166-1 alpha-2)"),
    timeout: int = typer.Option(10, "-t", "--timeout"),
    no_banner: bool = typer.Option(False, "--no-banner"),
) -> None:
    if not no_banner:
        print_banner()

    from modules.phone import scan_phone

    scanner = _make_scanner(timeout=timeout, concurrent=10)

    console.print(f"[cyan]Looking up phone:[/cyan] [bold]{number}[/bold]")

    async def _run():
        async with scanner:
            return await scan_phone(number, scanner, country_hint=country)

    result = run_async(_run())
    print_phone_results(result)


@app.command("domain", help="Investigate a domain or IP address.")
def cmd_domain(
    target: str = typer.Argument(..., help="Domain name or IP (e.g. example.com)"),
    output: Optional[str] = typer.Option(None, "-o", "--output"),
    json: bool = typer.Option(False, "--json"),
    timeout: int = typer.Option(10, "-t", "--timeout"),
    no_banner: bool = typer.Option(False, "--no-banner"),
) -> None:
    if not no_banner:
        print_banner()

    from modules.domain import scan_domain

    scanner = _make_scanner(timeout=timeout, concurrent=10)

    console.print(f"[cyan]Investigating domain:[/cyan] [bold]{target}[/bold]")

    async def _run():
        async with scanner:
            return await scan_domain(target, scanner)

    result = run_async(_run())
    print_domain_results(result)

    if json:
        import dataclasses
        from output.json_out import save_json, auto_filename as json_fn
        output_dir = output or "."
        path = json_fn(target, "domain", output_dir)
        save_json(dataclasses.asdict(result), path)
        console.print(f"[dim]Saved: {path}[/dim]")


@app.command("person", help="Search for a person by name.")
def cmd_person(
    name: str = typer.Argument(..., help="Full name (e.g. 'John Doe')"),
    location: str = typer.Option("", "-l", "--location", help="City/country to narrow search"),
    company: str = typer.Option("", "--company", help="Employer (for email pattern generation)"),
    also_username: bool = typer.Option(False, "--also-username", help="Run username search on name variations"),
    timeout: int = typer.Option(10, "-t", "--timeout"),
    no_banner: bool = typer.Option(False, "--no-banner"),
) -> None:
    if not no_banner:
        print_banner()

    from modules.person import scan_person

    scanner = _make_scanner(timeout=timeout, concurrent=10)

    console.print(f"[cyan]Searching for person:[/cyan] [bold]{name}[/bold]")

    async def _run():
        async with scanner:
            return await scan_person(name, location=location, company=company, scanner=scanner)

    result = run_async(_run())
    print_person_results(result)

    if also_username:
        from modules.username import scan_username, validate_username
        parts = name.lower().split()
        candidates = []
        if parts:
            candidates.append(parts[0])
        if len(parts) >= 2:
            candidates.append(f"{parts[0]}{parts[-1]}")
            candidates.append(f"{parts[0]}.{parts[-1]}")
            candidates.append(f"{parts[0][0]}{parts[-1]}")

        for un in candidates[:2]:
            valid, _ = validate_username(un)
            if not valid:
                continue
            console.print(f"[dim]Username search: {un}[/dim]")
            async def _run_un(u=un):
                async with _make_scanner(timeout=timeout, concurrent=50) as sc:
                    return await scan_username(u, scanner=sc, show_progress=True)
            un_result = run_async(_run_un())
            print_username_results(un_result)


@app.command("android", help="Search Android apps by developer or package ID.")
def cmd_android(
    query: str = typer.Argument(..., help="Developer name or package ID (e.g. com.example.app)"),
    type_: str = typer.Option("developer", "--type", "-t", help="Search type: developer|package"),
    no_banner: bool = typer.Option(False, "--no-banner"),
) -> None:
    if not no_banner:
        print_banner()

    from modules.android import search_android

    scanner = _make_scanner(timeout=15, concurrent=5)

    console.print(f"[cyan]Android search:[/cyan] [bold]{query}[/bold] (type: {type_})")

    async def _run():
        async with scanner:
            return await search_android(query, scanner, search_type=type_)

    result = run_async(_run())

    from rich.table import Table
    from rich import box

    all_apps = result.developer_apps + result.package_apps + result.keyword_apps
    if not all_apps:
        console.print("[yellow]No apps found.[/yellow]")
        return

    table = Table(box=box.ROUNDED, border_style="bright_black")
    table.add_column("Package ID", style="cyan")
    table.add_column("Name", style="bold white")
    table.add_column("Developer")
    table.add_column("Links")

    for app in all_apps:
        links = []
        if app.play_url:
            links.append(f"[link={app.play_url}]Play[/link]")
        if app.fdroid_url:
            links.append(f"[link={app.fdroid_url}]F-Droid[/link]")
        if app.apkpure_url:
            links.append(f"[link={app.apkpure_url}]APKPure[/link]")

        table.add_row(
            app.package_id, app.name, app.developer, " | ".join(links) or "-"
        )

    console.print(table)


@app.command("full", help="Run ALL modules on a target — the deep investigation.")
def cmd_full(
    target: str = typer.Argument(..., help="Target: username, email, phone, domain, or name"),
    target_type: str = typer.Option("auto", "--type", help="Target type: auto|username|email|phone|domain|person"),
    output: Optional[str] = typer.Option(None, "-o", "--output"),
    nsfw: bool = typer.Option(False, "--nsfw"),
    timeout: int = typer.Option(10, "-t", "--timeout"),
    no_banner: bool = typer.Option(False, "--no-banner"),
) -> None:
    if not no_banner:
        print_banner()

    console.print(f"[cyan]Full OSINT investigation:[/cyan] [bold]{target}[/bold]\n")

    detected = target_type
    if target_type == "auto":
        import re
        if re.match(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", target):
            detected = "email"
        elif re.match(r"^\+?[0-9\s\-\(\)]{7,20}$", target):
            detected = "phone"
        elif re.match(r"^[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", target) and "." in target:
            detected = "domain"
        elif " " in target:
            detected = "person"
        else:
            detected = "username"

    console.print(f"[dim]Detected type: {detected}[/dim]\n")

    kwargs = ["--no-banner"]
    if detected == "username":
        kwargs_str = f"nexus username {target} --no-banner" + (" --nsfw" if nsfw else "")
        cmd_username.callback(
            username=target, output=output, json=False, csv=False, html=True,
            not_found=False, nsfw=nsfw, categories=None, timeout=timeout,
            concurrent=50, proxy=None, delay=0.0, no_banner=True,
        )
    elif detected == "email":
        cmd_email.callback(
            email=target, hibp_key=None, also_username=True,
            timeout=timeout, concurrent=30, no_banner=True,
        )
    elif detected == "phone":
        cmd_phone.callback(number=target, country="US", timeout=timeout, no_banner=True)
    elif detected == "domain":
        cmd_domain.callback(target=target, output=output, json=False, timeout=timeout, no_banner=True)
    elif detected == "person":
        cmd_person.callback(
            name=target, location="", company="", also_username=True,
            timeout=timeout, no_banner=True,
        )


if __name__ == "__main__":
    app()
