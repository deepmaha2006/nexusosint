from __future__ import annotations

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from rich.align import Align

from core.models import (
    UsernameResult, EmailResult, PhoneResult, DomainResult,
    PersonResult, Status, SiteResult,
)

console = Console()

BANNER = r"""
 ███╗   ██╗███████╗██╗  ██╗██╗   ██╗███████╗ ██████╗ ███████╗██╗███╗   ██╗████████╗
 ████╗  ██║██╔════╝╚██╗██╔╝██║   ██║██╔════╝██╔═══██╗██╔════╝██║████╗  ██║╚══██╔══╝
 ██╔██╗ ██║█████╗   ╚███╔╝ ██║   ██║███████╗██║   ██║███████╗██║██╔██╗ ██║   ██║
 ██║╚██╗██║██╔══╝   ██╔██╗ ██║   ██║╚════██║██║   ██║╚════██║██║██║╚██╗██║   ██║
 ██║ ╚████║███████╗██╔╝ ██╗╚██████╔╝███████║╚██████╔╝███████║██║██║ ╚████║   ██║
 ╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝ ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝   ╚═╝
"""

CATEGORY_COLORS = {
    "social": "bright_blue",
    "tech": "bright_cyan",
    "gaming": "bright_green",
    "music": "bright_magenta",
    "video": "bright_red",
    "photography": "yellow",
    "creative": "magenta",
    "writing": "cyan",
    "forums": "bright_white",
    "professional": "blue",
    "education": "green",
    "shopping": "bright_yellow",
    "crypto": "gold1",
    "adult": "red",
    "travel": "bright_cyan",
    "sports": "bright_green",
    "entertainment": "bright_magenta",
    "messaging": "bright_blue",
    "finance": "green",
    "android": "bright_green",
    "darkweb": "red",
    "unknown": "white",
}


def print_banner() -> None:
    console.print(
        Panel(
            Align.center(
                Text(BANNER, style="bold cyan") +
                Text("\n  Open-Source Intelligence Platform", style="bold white") +
                Text("\n  v1.0.0 | github.com/nexusosint/nexusosint", style="dim")
            ),
            box=box.DOUBLE_EDGE,
            border_style="bright_cyan",
            padding=(0, 2),
        )
    )


def print_username_results(result: UsernameResult, show_not_found: bool = False) -> None:
    console.print()
    console.rule(f"[bold cyan] Username: {result.username} [/bold cyan]")
    console.print(
        f"[dim]Scanned {result.total_sites} sites in {result.scan_time:.1f}s  |  "
        f"[green]Found: {len(result.found)}[/green]  "
        f"[red]Not Found: {len(result.not_found)}[/red]  "
        f"[yellow]Unknown: {len(result.unknown)}[/yellow]  "
        f"[dim]Errors: {len(result.errors)}[/dim]"
    )
    console.print()

    if result.found:
        table = Table(
            show_header=True,
            header_style="bold cyan",
            box=box.ROUNDED,
            border_style="bright_black",
            show_lines=False,
            expand=True,
        )
        table.add_column("[+] Site", style="bold white", min_width=20)
        table.add_column("Category", style="dim", min_width=12)
        table.add_column("URL", style="bright_cyan", no_wrap=False)
        table.add_column("Time", style="dim", min_width=8, justify="right")

        current_category = None
        for r in result.found:
            cat = r.category or "unknown"
            if cat != current_category:
                current_category = cat
                color = CATEGORY_COLORS.get(cat, "white")
                table.add_row(
                    f"[{color}]{cat.upper()}[/{color}]",
                    "", "", "",
                    style="dim",
                )

            color = CATEGORY_COLORS.get(cat, "white")
            nsfw_tag = " [red][NSFW][/red]" if r.is_nsfw else ""
            table.add_row(
                f"[{color}]✓ {r.site_name}[/{color}]{nsfw_tag}",
                f"[dim]{cat}[/dim]",
                f"[link={r.url}]{r.url}[/link]",
                f"[dim]{r.response_time:.2f}s[/dim]",
            )

        console.print(table)

    else:
        console.print("[yellow]  No accounts found.[/yellow]")

    if show_not_found and result.not_found:
        console.print()
        console.print("[dim]Sites where username was NOT found:[/dim]")
        not_found_text = Text()
        for r in result.not_found:
            not_found_text.append(f"  ✗ {r.site_name}\n", style="dim red")
        console.print(not_found_text)

    console.print()


def print_email_results(result: EmailResult) -> None:
    console.print()
    console.rule(f"[bold cyan] Email: {result.email} [/bold cyan]")

    info_table = Table(
        show_header=False, box=box.ROUNDED, border_style="bright_black", expand=False
    )
    info_table.add_column("Key", style="bold dim", min_width=20)
    info_table.add_column("Value", style="white")

    info_table.add_row("Valid Format", "[green]✓ Yes[/green]" if result.valid else "[red]✗ No[/red]")
    info_table.add_row("Domain", result.domain or "-")
    info_table.add_row("Provider", result.provider or "-")
    info_table.add_row("Free Provider", "[yellow]Yes[/yellow]" if result.free_provider else "No")
    info_table.add_row("Disposable", "[red]⚠ Yes[/red]" if result.disposable else "No")

    if result.gravatar_url:
        info_table.add_row("Gravatar", f"[link={result.gravatar_url}][green]✓ Found[/green][/link]")
    else:
        info_table.add_row("Gravatar", "[dim]Not found[/dim]")

    console.print(info_table)

    if result.associated_usernames:
        console.print()
        console.print("[bold]Possible Usernames:[/bold]")
        for un in result.associated_usernames:
            console.print(f"  [cyan]→[/cyan] {un}")

    if result.breaches:
        console.print()
        breach_table = Table(
            title="[bold red]⚠ Data Breaches Found[/bold red]",
            box=box.ROUNDED,
            border_style="red",
        )
        breach_table.add_column("Service", style="bold white")
        breach_table.add_column("Domain")
        breach_table.add_column("Date")
        breach_table.add_column("Leaked Data")

        for breach in result.breaches:
            breach_table.add_row(
                breach.name,
                breach.domain,
                breach.breach_date,
                ", ".join(breach.data_classes[:5]),
            )

        console.print(breach_table)
    elif result.valid:
        console.print("[dim]  No breach data (HIBP API key not configured)[/dim]")

    console.print()


def print_phone_results(result: PhoneResult) -> None:
    console.print()
    console.rule(f"[bold cyan] Phone: {result.number} [/bold cyan]")

    table = Table(show_header=False, box=box.ROUNDED, border_style="bright_black")
    table.add_column("Key", style="bold dim", min_width=22)
    table.add_column("Value", style="white")

    valid_str = "[green]✓ Valid[/green]" if result.is_valid else "[red]✗ Invalid[/red]"
    table.add_row("Valid", valid_str)
    table.add_row("E.164 Format", result.formatted_e164 or "-")
    table.add_row("National Format", result.formatted_national or "-")
    table.add_row("International", result.formatted_international or "-")
    table.add_row("Country", f"{result.country_name} ({result.country_code})" if result.country_name else result.country_code or "-")
    table.add_row("Region", result.region or "-")
    table.add_row("Carrier", result.carrier or "[dim]Unknown[/dim]")
    table.add_row("Line Type", result.line_type or "-")

    if result.whatsapp is not None:
        wa_str = "[green]✓ Found[/green]" if result.whatsapp else "[dim]Not found[/dim]"
    else:
        wa_str = "[dim]Not checked[/dim]"
    table.add_row("WhatsApp", wa_str)

    console.print(table)
    console.print()


def print_domain_results(result: DomainResult) -> None:
    console.print()
    console.rule(f"[bold cyan] Domain: {result.domain} [/bold cyan]")

    table = Table(show_header=False, box=box.ROUNDED, border_style="bright_black")
    table.add_column("Key", style="bold dim", min_width=22)
    table.add_column("Value", style="white")

    table.add_row("IP Address", result.ip_address or "[red]Unresolvable[/red]")
    table.add_row("Country", result.country or "-")
    table.add_row("Organization", result.org or "-")
    table.add_row("Registrar", result.registrar or "-")
    table.add_row("Registered", result.registered_date or "-")
    table.add_row("Expires", result.expiry_date or "-")
    table.add_row("Updated", result.updated_date or "-")

    if result.name_servers:
        table.add_row("Name Servers", "\n".join(result.name_servers[:4]))

    if result.certificates:
        table.add_row("SSL Certs (crt.sh)", f"{len(result.certificates)} entries found")

    if result.web_archive_count:
        table.add_row("Web Archive Snapshots", str(result.web_archive_count))

    if result.technologies:
        table.add_row("Technologies", ", ".join(result.technologies))

    console.print(table)

    if result.dns_records:
        console.print()
        dns_table = Table(
            title="[bold]DNS Records[/bold]",
            box=box.SIMPLE,
            border_style="bright_black",
        )
        dns_table.add_column("Type", style="bold cyan", min_width=8)
        dns_table.add_column("Value", style="white")
        dns_table.add_column("TTL", style="dim", justify="right")

        for rec in result.dns_records:
            dns_table.add_row(rec.record_type, rec.value[:80], str(rec.ttl))

        console.print(dns_table)

    if result.headers:
        console.print()
        console.print("[bold dim]Security Headers:[/bold dim]")
        security_headers = ["strict-transport-security", "content-security-policy",
                           "x-frame-options", "x-content-type-options", "permissions-policy"]
        h_lower = {k.lower(): v for k, v in result.headers.items()}
        for h in security_headers:
            if h in h_lower:
                console.print(f"  [green]✓[/green] [dim]{h}[/dim]")
            else:
                console.print(f"  [red]✗[/red] [dim]{h}[/dim] [dim](missing)[/dim]")

    console.print()


def print_person_results(result: PersonResult) -> None:
    console.print()
    console.rule(f"[bold cyan] Person: {result.name} [/bold cyan]")

    if result.location:
        console.print(f"[dim]Location: {result.location}[/dim]")

    if result.email_patterns:
        console.print()
        console.print("[bold]Possible Email Addresses:[/bold]")
        for email in result.email_patterns[:10]:
            console.print(f"  [cyan]→[/cyan] {email}")

    if result.web_mentions:
        console.print()
        console.print("[bold]Web Mentions:[/bold]")
        for mention in result.web_mentions[:8]:
            console.print(f"  [cyan]→[/cyan] [link={mention['url']}]{mention['url']}[/link]")
            if mention.get("text"):
                console.print(f"     [dim]{mention['text'][:100]}[/dim]")

    console.print()


def print_summary(
    target: str,
    found: int,
    total: int,
    output_files: list[str],
) -> None:
    console.print()
    summary_lines = [
        f"  Target:  [bold]{target}[/bold]",
        f"  Found:   [green]{found}/{total}[/green] sites",
    ]
    if output_files:
        for f in output_files:
            summary_lines.append(f"  Output:  [cyan]{f}[/cyan]")

    console.print(
        Panel(
            "\n".join(summary_lines),
            title="[bold]Scan Complete[/bold]",
            border_style="bright_cyan",
            box=box.ROUNDED,
        )
    )
