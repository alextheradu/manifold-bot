# Manifold Trading Bot

An autonomous prediction market trader for [Manifold Markets](https://manifold.markets?r=d2hvc3RoYXRwb2tlbW9u) powered by Claude Sonnet via OpenRouter, Brave Search for research, and a real-time Next.js dashboard.

---

## What It Does

Every 10 minutes the bot automatically:

1. Fetches the 15 most liquid open binary markets from Manifold
2. Runs a Brave Search query for each market topic to gather recent news
3. Sends market data + search results to Claude Sonnet (via OpenRouter)
4. Claude decides: **BUY YES**, **BUY NO**, or **SKIP**
5. Executes bets where an edge ≥ 8% is found
6. Streams all activity to the dashboard in real-time over WebSocket

The dashboard shows your balance, P&L, what the bot is currently trading, its full reasoning, and a live activity feed.

---

## Prerequisites

- Python 3.12+
- Node.js 18+
- A [Manifold Markets](https://manifold.markets) account with API key
- An [OpenRouter](https://openrouter.ai) API key (for Claude Sonnet access)
- A Brave Search API key OR use the free endpoint at `https://search.hackclub.com/res/v1/web/search` (no key required)

---

## Setup

### 1. Clone and enter the bot directory

```bash
cd manifold-bot
```

### 2. Create a Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your keys:

```ini
# Required
MANIFOLD_API_KEY=your_manifold_api_key_here
OPENROUTER_API_KEY=your_openrouter_api_key_here

# Brave Search — use search.hackclub.com for free access (no key needed)
BRAVE_SEARCH_API_KEY=
BRAVE_SEARCH_BASE_URL=https://search.hackclub.com/res/v1/web/search

# Optional tuning
MAX_BET_AMOUNT=25            # Max mana per bet
MAX_TURN_BET_AMOUNT=100      # Max mana spent in a single cycle
MIN_EDGE_THRESHOLD=0.08      # Min probability edge to bet (8%)
LOW_MANA_THRESHOLD=100       # If balance drops below this, trigger a forum donation plea
LOW_MANA_BEG_COOLDOWN_MINUTES=720
SCHEDULER_INTERVAL_MINUTES=10
```

**Getting your Manifold API key:**
Go to [manifold.markets](https://manifold.markets) → Profile → Settings → API key

**Getting your OpenRouter API key:**
Go to [openrouter.ai/keys](https://openrouter.ai/keys) → Create key

### 5. Build the frontend

```bash
cd ../frontend   # if you're in manifold-bot/, this goes to frontend/
npm install
npm run build    # generates frontend/out/ (static export)
```

The backend serves the built frontend — you only need to run one server.

---

## Running

**One terminal, one port.**

```bash
cd manifold-bot
source .venv/bin/activate
python -m bot.main
# or: uvicorn bot.main:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://localhost:8000` — the dashboard loads directly.

The WebSocket connects automatically to `ws://localhost:8000/ws` (same host, derived from `window.location`).

> **After changing frontend code**, rebuild with `cd frontend && npm run build`, then restart the backend.

---

## Dashboard Overview

| Section | What it shows |
|---------|--------------|
| **Balance** | Current mana balance + portfolio value + net P&L |
| **Bot Status** | Idle / Running + countdown to next cycle |
| **Quick Stats** | Total trades, YES bets, NO bets |
| **Thinking Log** | Claude's reasoning for each market analyzed — confidence bar + full text |
| **Activity Feed** | Live event stream — cycle starts, bets placed, errors |
| **Trade History** | All executed trades with outcome, amount, probability at time of trade |

The top-right indicator shows **Live** (green pulse) when the WebSocket is connected, or **Reconnecting** when it's trying to reconnect.

---

## Configuration Reference

All settings live in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `MANIFOLD_API_KEY` | — | Required. Your Manifold API key |
| `BRAVE_SEARCH_API_KEY` | — | Optional if using the free hackclub endpoint |
| `BRAVE_SEARCH_BASE_URL` | `https://search.hackclub.com/res/v1/web/search` | Brave Search endpoint (supports custom/proxied endpoints) |
| `OPENROUTER_API_KEY` | — | Required. OpenRouter key for Claude access |
| `OPENROUTER_MODEL` | `anthropic/claude-sonnet-4-5` | OpenRouter model ID |
| `MAX_BET_AMOUNT` | `25` | Maximum mana staked per bet |
| `MAX_TURN_BET_AMOUNT` | `100` | Maximum mana spent in a single trading cycle |
| `MIN_EDGE_THRESHOLD` | `0.08` | Minimum edge (8%) required before betting |
| `LOW_MANA_THRESHOLD` | `100` | Balance threshold that triggers a donation forum post |
| `LOW_MANA_BEG_COOLDOWN_MINUTES` | `720` | Cooldown between low-balance donation pleas |
| `SCHEDULER_INTERVAL_MINUTES` | `10` | How often the bot runs a full cycle |
| `DATABASE_PATH` | `bot.db` | SQLite database file path |

When low-balance pleading is enabled, the bot creates an AI-written top-level forum post on Manifold rather than replying in a market thread.

---

## How Bet Sizing Works

Bet size scales with Claude's confidence:
- Confidence 0.5 → 50% of `MAX_BET_AMOUNT`
- Confidence 0.75 → 75% of `MAX_BET_AMOUNT`
- Confidence 1.0 → 100% of `MAX_BET_AMOUNT`

The bot also enforces `MIN_EDGE_THRESHOLD` — even if Claude says BUY, if the estimated edge is below 8%, the bet is skipped.

---

## Running Tests

```bash
cd manifold-bot
source .venv/bin/activate
pytest tests/ -v
```

Expected: 22 tests pass.

---

## Project Structure

```
manifold-bot/          # Python backend
  bot/
    config.py          # Settings (pydantic-settings + .env)
    models.py          # Pydantic data models
    database.py        # SQLite persistence
    manifold.py        # Manifold Markets API client
    brave_search.py    # Brave Search client
    llm.py             # OpenRouter / Claude Sonnet
    trader.py          # Core trading loop
    ws_manager.py      # WebSocket broadcast
    scheduler.py       # APScheduler 10-min cycle
    main.py            # FastAPI app
  tests/               # 22 pytest tests

frontend/              # Next.js 15 dashboard
  app/
    page.tsx           # Main dashboard
    layout.tsx         # Root layout
    globals.css        # Design tokens
  components/
    BalanceCard.tsx
    BotStatus.tsx
    ThinkingFeed.tsx   # GSAP SplitText word reveals
    TradeHistory.tsx
    UpdatesFeed.tsx
  hooks/
    useWebSocket.ts    # Auto-reconnecting WS
  lib/
    types.ts           # TypeScript types
```
