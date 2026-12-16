# Slactive

A lightweight, privacy-safe Python background service that tracks your mouse & keyboard activity using **Hubstaff's per-second calculation method** and automatically updates your **Slack status icon** (and optional status text) based on configurable activity percentage tiers.

## Architecture

Follows a clean hexagonal architecture (`src/` layout):

- `src/slactive/config.py` — Pure domain configuration dataclasses, validation, and rule matching (zero IO/framework imports).
- `src/slactive/core/` — Pure application core (`ports.py`, `tracker.py`, `service.py`, `lifecycle.py`).
- `src/slactive/infrastructure/` — Platform & IO adapters (`idle.py`, `slack.py`, `configuration.py`, `process.py`, `worker.py`).
- `src/slactive/runtime.py` — Composition root wiring `core` services to `infrastructure` adapters.
- `src/slactive/desktop/` — Neo-brutalist Tkinter settings UI (`settings.py`, `controller.py`, `rules_page.py`, `tracking_page.py`, `slack_page.py`, `tabs.py`, `theme.py`, `widgets.py`, `about.py`).
- `src/slactive/commands/` & `src/slactive/cli.py` — Typer + Rich CLI commands (`slactive` / `slactive ui` opens the desktop window).
- `tests/test_architecture.py` — AST boundary guards enforcing the dependency rules.

## How Activity Is Calculated (Hubstaff Style)

1. **Per-second sampling (zero keylogging):** Once per second, Slactive queries your OS idle timer directly via native APIs (Linux X11 `libXss` / `XScreenSaverQueryInfo`, macOS `CoreGraphics`, or Windows `GetLastInputInfo`). It never logs keystrokes, clicks, or mouse coordinates, and uses virtually 0% CPU.
2. **Presence, not intensity:** If at least one mouse or keyboard event occurred during that second, it counts as **Active (`1`)**; otherwise **Inactive (`0`)**.
3. **Window aggregation:** Over your configured timeframe (default **30 minutes = 1800 seconds**):

   $$\text{Activity Rate \%} = \frac{\text{Active Seconds}}{\text{Total Seconds}} \times 100$$

4. **Two window modes:**
   - `fixed` *(default, exact Hubstaff style)*: evaluates once at the end of every `window_minutes` block, updates Slack, and starts the next block.
   - `rolling`: maintains a sliding window over the last `window_minutes` and updates Slack every `update_interval_minutes`.

---

## 1. Setup

Requires Python 3.10+. Using [`uv`](https://docs.astral.sh/uv/):

```bash
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

You can also run from a source checkout via `python main.py` or `scripts/slactive.py`.

---

## 2. Get a Slack User OAuth Token (`xoxp-`)

Slack requires a **User Token (`xoxp-...`)** with the **`users.profile:write`** scope to update your personal status (Bot tokens `xoxb-` cannot update user profiles).

1. Go to [api.slack.com/apps](https://api.slack.com/apps) and click **Create New App** → **From scratch**.
2. Name it (e.g., `Slactive`) and pick your workspace.
3. Open **OAuth & Permissions** in the left sidebar.
4. Under **Scopes → User Token Scopes**, add **`users.profile:write`**.
5. Click **Install to Workspace**, approve, and copy the **User OAuth Token** (`xoxp-...`).
6. Save it in `.env`:

```bash
cp .env.example .env
# Edit .env and set SLACK_USER_TOKEN=xoxp-...
```

---

## 3. Configure Percentage Tiers & Icons

Edit [`config.yaml`](config.yaml) (JSON is also supported). When no `--config` flag is given, Slactive checks `./config.yaml` (or `./config.json`) first, then `~/.config/slactive/config.yaml`. **Changes are automatically reloaded while Slactive is running.**

```yaml
slack:
  token: ""                       # Leave blank to use SLACK_USER_TOKEN from env / .env
  status_expiration_minutes: auto # Auto-clears Slack status if PC shuts down (0 = never)

tracking:
  window_minutes: 30              # Activity calculation time frame (minutes)
  mode: fixed                     # "fixed" (Hubstaff blocks) or "rolling"
  update_interval_minutes: 5      # Only used when mode is "rolling"
  sample_interval_seconds: 1.0
  config_reload_seconds: 5.0

rules:
  - min_percent: 70
    emoji: ":fire:"
    status: "Deep work ({rate}%)"

  - min_percent: 40
    emoji: ":computer:"
    status: "Active ({rate}%)"

  - min_percent: 15
    emoji: ":coffee:"
    status: "Light activity ({rate}%)"

  - min_percent: 0
    emoji: ":zzz:"
    status: ""                    # Optional: omit or leave "" for icon-only
```

---

## 4. Usage

```bash
# Inspect and validate configuration & percentage rule table
slactive config show
slactive config validate
slactive config path

# Test live mouse/keyboard idle tracking
slactive test-idle --seconds 10

# Test Slack authentication and preview (or --apply) a matched rule
slactive test-slack --rate 75
slactive test-slack --rate 75 --apply

# Start / inspect / stop the detached background service (like Niggler)
slactive start
slactive status
slactive stop

# Or run in the foreground (supports --dry-run and --verbose)
slactive run --dry-run

# Optional: autostart on Linux login via systemd --user
slactive install-service
systemctl --user enable --now slactive.service
```

---

## 5. Development & Checks

```bash
pytest -v
ruff check src tests main.py scripts
```
