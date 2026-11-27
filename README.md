# Flagdeck

> Turn on self-hosted feature flags in seconds, not hours.
> A zero-friction toolkit that launches Flagsmith, auto-provisions environments, and includes a live demo app plus a terminal dashboard.

```
+--------------------------------------------------------------------------+
|  FLAGDECK TERMINAL DASHBOARD                                             |
|  [ dev ]   staging   prod                                                |
|  Flag Name        Status     Value                                       |
|  * dark_mode      [ON ]      -                                           |
|    new_banner     [ON ]      -                                           |
|    banner_text    [ON ]      "Hackathon Special: Flagdeck is Live!"      |
|    beta_checkout  [OFF]      -                                           |
|  [Space] Toggle Flag   [Tab] Switch Env   [q] Quit                       |
+--------------------------------------------------------------------------+
```

## Quick Start

Get running in three commands:

```bash
cp .env.example .env
make up
make dash
```

Once started:
- **Demo App**: Open [http://localhost:5000](http://localhost:5000)
- **Flagsmith Admin UI**: Open [http://localhost:8000](http://localhost:8000) (Login: `admin@flagdeck.local` / `Password123!`)

---

## How It Works

1. **Self-Hosted Engine**: `docker-compose.yml` spins up a PostgreSQL database and Flagsmith backend.
2. **Automated Seeding**: `scripts/seed.py` creates the organization, creates `dev`, `staging`, and `prod` environments, initializes 3 sample feature flags (`dark_mode`, `new_banner`, `beta_checkout`), and sets up a remote configuration value (`banner_text`). It exports active environment keys to a shared volume.
3. **Live Demo Web App**: A lightweight single-page Flask application (`demo_app/`) queries Flagsmith every 2 seconds, demonstrating instant UI adaptations to toggles without page reloads.
4. **Terminal Dashboard**: A Textual-based interactive CLI (`dashboard/dash.py`) lets developers inspect and toggle flags across all environments right from the terminal using keyboard shortcuts.

---

## Troubleshooting

- **Container readiness delay**: On first pull, Flagsmith migrations take ~15-30 seconds. The seed container has built-in retries and will print retry notices until the server is ready.
- **Port conflicts**: If port 8000 or 5000 is occupied, adjust `FLAGSMITH_PORT` or `DEMO_APP_PORT` inside your `.env` file.
- **Reset everything**: Run `make clean` to wipe database volumes and recreate a clean slate.
