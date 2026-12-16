# Slactive

A lightweight, privacy-safe desktop app and background service that tracks your mouse & keyboard activity using **Hubstaff's per-second calculation method** and automatically updates your **Slack status icon** (and optional status text) based on activity percentage rules configured directly in the UI.

## Architecture

Follows the same clean hexagonal architecture (`src/` layout) and neo-brutalist desktop UI theme as [Niggler](https://github.com/notAlshami/Niggler):

- `src/slactive/config.py` — Pure domain configuration dataclasses, validation, and rule matching (zero IO/framework imports).
- `src/slactive/core/` — Pure application core (`ports.py`, `tracker.py`, `service.py`, `lifecycle.py`).
- `src/slactive/infrastructure/` — Platform & IO adapters (`idle.py`, `slack.py`, `configuration.py`, `process.py`, `worker.py`, `launcher.py`).
- `src/slactive/desktop/` — Neo-brutalist Tkinter desktop UI (`settings.py`, `controller.py`, `rules_page.py`, `tracking_page.py`, `slack_page.py`, `tabs.py`, `theme.py`, `widgets.py`, `about.py`).
- `src/slactive/runtime.py` — Composition root wiring `core` services to `infrastructure` adapters.
- `src/slactive/commands/` & `src/slactive/cli.py` — Typer + Rich CLI commands.
- `tests/test_architecture.py` — AST boundary guards enforcing layer isolation.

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

Requires Python 3.10+ and `python3-tk` (for the desktop UI). Using [`uv`](https://docs.astral.sh/uv/):

```bash
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

---

## 2. Configure Everything in the UI

Launch the desktop settings window:

```bash
slactive          # or: slactive ui  /  python main.py
```

1. **RULES tab:** Add, edit, or remove percentage tiers (`Min %`, Slack `Emoji` like `:fire:`, and optional `Status` text supporting `{rate}` and `{rate_exact}`).
2. **TRACKING tab:** Set your timeframe window in minutes (default `30`), choose `fixed` (Hubstaff blocks) or `rolling`, and configure sampling interval.
3. **SLACK tab:** Paste your Slack **User OAuth Token** (`xoxp-...`) with the **`users.profile:write`** scope, set optional auto-clear expiration, and click **TEST CONNECTION**.
4. Click **START** to save your settings and launch Slactive in the background, **SAVE** to hot-reload a running worker without restarting, **STOP** to stop it, or **COPY COMMAND** to add it to Startup Applications.

> **Getting a Slack User OAuth Token (`xoxp-`):**
> 1. Open [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From scratch**.
> 2. Go to **OAuth & Permissions** → **User Token Scopes** → add **`users.profile:write`**.
> 3. Click **Install to Workspace** and copy the **User OAuth Token** (`xoxp-...`).

---

## 3. CLI Commands

```bash
slactive                  # Open the desktop configuration UI
slactive ui               # Open the desktop configuration UI
slactive start            # Start the background worker using saved UI settings
slactive status           # Check background worker status & log path
slactive stop             # Stop the background worker
slactive config show      # Print saved UI settings & rules in Rich tables
slactive config reset     # Reset saved UI settings to defaults
slactive test-idle        # Live test mouse/keyboard idle detection
slactive test-slack       # Verify Slack token & preview rule match (--apply to push)
slactive install-service  # Install Linux systemd --user autostart service
```

---

## 4. Development & Checks

```bash
pytest -v
ruff check src tests main.py scripts
```
