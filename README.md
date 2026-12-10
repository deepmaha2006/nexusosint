# NexusOSINT

**Open-Source Intelligence Platform** — Find anyone, anywhere on the internet.

> Scan 500+ platforms for usernames, emails, phone numbers, domains, and more. Faster than Sherlock. Deeper than any alternative.

---

## Features

- **Username Hunt** — 500+ sites, concurrent scanning, real-time results
- **Email Investigation** — HIBP breach check, Gravatar, provider detection, username derivation
- **Phone Lookup** — Country/carrier/line-type via phonenumbers, WhatsApp detection
- **Domain OSINT** — WHOIS, DNS, SSL certs (crt.sh), tech stack, security headers
- **Person Search** — Email pattern generation, web mentions, social cross-reference
- **Android Apps** — Google Play, F-Droid, APKPure developer/package lookup
- **Web UI** — Beautiful browser interface with real-time WebSocket progress
- **Multiple output formats** — HTML report, JSON, CSV

---

## Quick Start

### Requirements

- Python 3.10+
- Windows 10/11 or Linux (Ubuntu 20.04+)

### Install (Windows)

```bat
git clone https://github.com/nexusosint/nexusosint.git
cd nexusosint
pip install -r requirements.txt
python nexus.py --help
```

### Install (Linux / macOS)

```bash
git clone https://github.com/nexusosint/nexusosint.git
cd nexusosint
pip install -r requirements.txt
python nexus.py --help
```

### Optional: install globally

```bash
pip install -e .
nexus --help
```

---

## CLI Usage

### Username Search

```bash
# Basic scan
python nexus.py username johndoe

# Save JSON + CSV, include NSFW sites
python nexus.py username johndoe --json --csv --nsfw

# Only scan social and gaming categories
python nexus.py username johndoe -c social,gaming

# Custom timeout, concurrent requests
python nexus.py username johndoe -t 15 --concurrent 100
```

### Email Investigation

```bash
python nexus.py email john@example.com

# With HIBP breach check (requires free API key from haveibeenpwned.com)
python nexus.py email john@example.com --hibp-key YOUR_KEY

# Also run username search on derived usernames
python nexus.py email john@example.com --also-username
```

### Phone Lookup

```bash
python nexus.py phone "+1 555 867 5309"
python nexus.py phone "07911 123456" --country GB
python nexus.py phone "+91-98765-43210"
```

### Domain Investigation

```bash
python nexus.py domain example.com
python nexus.py domain 8.8.8.8
python nexus.py domain example.com --json -o ./reports
```

### Person Search

```bash
python nexus.py person "John Doe"
python nexus.py person "Jane Smith" -l "New York" --company "Acme Corp"
python nexus.py person "John Doe" --also-username
```

### Android App Search

```bash
# Search by developer name
python nexus.py android "Meta Platforms" --type developer

# Lookup by package ID
python nexus.py android com.instagram.android --type package
```

### Full Auto Investigation

```bash
# Auto-detect target type and run all relevant modules
python nexus.py full johndoe
python nexus.py full "john@gmail.com"
python nexus.py full "+1-555-867-5309"
python nexus.py full "John Doe"
```

---

## Web Interface

Launch the web server for a browser-based UI:

```bash
pip install fastapi uvicorn
python server.py
```

Then open: **http://localhost:8080**

### Deploy online (free)

**Railway:**
```bash
railway up
```

**Render:**
```bash
# render.yaml already included
```

**Docker:**
```bash
docker build -t nexusosint .
docker run -p 8080:8080 nexusosint
```

---

## Options Reference

| Flag | Default | Description |
|------|---------|-------------|
| `-t, --timeout` | 10 | Request timeout in seconds |
| `--concurrent` | 50 | Max simultaneous requests |
| `--proxy` | None | HTTP/SOCKS5 proxy (`socks5://127.0.0.1:9050`) |
| `--delay` | 0.0 | Delay between requests (rate limiting evasion) |
| `--nsfw` | off | Include adult content sites |
| `-c, --categories` | all | Filter by category: `social,tech,gaming,music,...` |
| `-o, --output` | `.` | Output directory for reports |
| `--json` | off | Save JSON report |
| `--csv` | off | Save CSV report |
| `--html` | on | Save interactive HTML report |
| `--no-banner` | off | Skip ASCII banner |

---

## Categories

| Category | Sites |
|----------|-------|
| `social` | Twitter, Instagram, TikTok, Bluesky, Mastodon, Threads, VK, Snapchat... |
| `tech` | GitHub, GitLab, HackerNews, StackOverflow, Dev.to, HuggingFace... |
| `gaming` | Steam, Twitch, Roblox, Chess.com, Lichess, GameJolt, itch.io... |
| `music` | SoundCloud, Spotify, Last.fm, Bandcamp, Mixcloud, Audiomack... |
| `video` | YouTube, Vimeo, Dailymotion, Rumble, Odysee, Kick... |
| `creative` | Behance, Dribbble, ArtStation, DeviantArt, Pixiv, Artstation... |
| `professional` | LinkedIn, AngelList, Upwork, Fiverr, Crunchbase, About.me... |
| `writing` | Medium, Substack, Wattpad, WordPress, Hashnode, Dev.to... |
| `shopping` | Etsy, Poshmark, Depop, Mercari, Redbubble... |
| `education` | Duolingo, Codecademy, Khan Academy, GoodReads, Academia.edu... |
| `forums` | Reddit, Quora, Ask.fm, Disqus... |
| `crypto` | CoinGecko, Hive, Steemit... |
| `android` | F-Droid, APKPure |

---

## Output

Each scan generates an interactive HTML report saved to the output directory:

- **Filter by category** — click category buttons
- **Search** — real-time filter by site name or URL
- **Statistics** — found/not found/unknown counters
- **Click-through links** — direct links to found profiles

---

## Configuration

Set API keys as environment variables:

```bash
# Windows
set HIBP_API_KEY=your_key_here

# Linux/macOS
export HIBP_API_KEY=your_key_here
```

Or pass via flag:
```bash
python nexus.py email john@example.com --hibp-key YOUR_KEY
```

---

## Legal & Ethics

NexusOSINT is intended for:
- Investigating your own online presence
- Authorized penetration testing (with written permission)
- Security research and academic study
- OSINT training and education

**Do not use this tool to stalk, harass, or harm individuals.**

The authors assume no responsibility for misuse.

---

## License

MIT — free to use, modify, and distribute.
