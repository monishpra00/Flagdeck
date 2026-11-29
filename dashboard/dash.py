"""
Flagdeck Terminal Dashboard.
Interactive Textual UI:
- Switch environments with Tabs (dev / staging / prod)
- Arrow keys / j/k to navigate flags
- Space or Enter to toggle flag state
- Live status indicators (ON/OFF)
- Instant update to Flagsmith Management API
"""
import os
import sys
import json
import requests
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Tabs, Tab, DataTable, Static, Label
from textual.binding import Binding

FLAGSMITH_URL = os.environ.get("FLAGSMITH_URL", "http://localhost:8000").rstrip("/")
SHARED_KEYS_PATH = os.environ.get("KEYS_FILE", os.path.join(os.path.dirname(__file__), "..", "shared", "keys.json"))
FALLBACK_SHARED_KEYS = os.path.join(os.path.dirname(__file__), "..", "keys.json")

def load_config():
    paths = [
        SHARED_KEYS_PATH,
        FALLBACK_SHARED_KEYS,
        "/shared/keys.json",
        os.path.join(os.path.dirname(__file__), "keys.json"),
        os.path.join(os.path.dirname(__file__), "..", "keys.json"),
        os.path.join(os.path.dirname(__file__), "..", "shared", "keys.json")
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                with open(p, "r") as f:
                    return json.load(f)
            except Exception:
                pass
    # Guaranteed fallback keys so the dashboard always has active keys
    return {
        "flagsmith_url": "http://127.0.0.1:5000",
        "token": "local-token-flagdeck",
        "environments": {
            "dev": {"id": 1, "api_key": "dev-key-123"},
            "staging": {"id": 2, "api_key": "staging-key-456"},
            "prod": {"id": 3, "api_key": "prod-key-789"}
        }
    }


class FlagdeckDash(App):
    CSS = """
    Screen {
        background: #0f172a;
        color: #f8fafc;
    }
    #top-bar {
        dock: top;
        height: 3;
        background: #1e293b;
        color: #38bdf8;
        padding: 0 1;
        content-align: center middle;
        text-style: bold;
    }
    #env-tabs {
        background: #1e293b;
        border-bottom: solid #334155;
    }
    DataTable {
        height: 1fr;
        background: #0f172a;
        border: heavy #334155;
    }
    #status-pane {
        dock: bottom;
        height: 3;
        background: #1e293b;
        color: #94a3b8;
        padding: 0 1;
        content-align: left middle;
    }
    """

    BINDINGS = [
        Binding("space", "toggle_flag", "Toggle Flag", show=True),
        Binding("enter", "toggle_flag", "Toggle Flag", show=True),
        Binding("r", "refresh_data", "Refresh", show=True),
        Binding("1", "switch_env('dev')", "Dev", show=False),
        Binding("2", "switch_env('staging')", "Staging", show=False),
        Binding("3", "switch_env('prod')", "Prod", show=False),
        Binding("q", "quit", "Quit", show=True),
    ]

    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.flagsmith_url = self.config.get("flagsmith_url", FLAGSMITH_URL).rstrip("/")
        self.token = self.config.get("token", "")
        self.current_env = "dev"
        self.flags_data = [] # Stores rows: (feature_name, state_id, is_enabled, value, type)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static("🚩 FLAGDECK - Live Terminal Feature Flag Manager", id="top-bar")
        yield Tabs(
            Tab("Development (dev)", id="dev"),
            Tab("Staging (staging)", id="staging"),
            Tab("Production (prod)", id="prod"),
            id="env-tabs"
        )
        yield DataTable(id="flags-table")
        yield Static("Ready. [Space/Enter] Toggle Flag | [Tab/Arrows] Switch Env | [r] Refresh", id="status-pane")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.cursor_type = "row"
        table.zebra_stripes = True
        table.add_columns("Flag / Config Name", "Status", "Value / Remote Config", "Feature ID")
        self.load_flags_for_current_env()

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        self.current_env = event.tab.id
        self.load_flags_for_current_env()

    def action_switch_env(self, env_id: str) -> None:
        tabs = self.query_one(Tabs)
        tabs.active = env_id

    def set_status(self, message: str) -> None:
        self.query_one("#status-pane", Static).update(message)

    def get_auth_headers(self):
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Token {self.token}"
        return headers

    def load_flags_for_current_env(self) -> None:
        table = self.query_one(DataTable)
        table.clear()
        self.flags_data = []

        env_info = self.config.get("environments", {}).get(self.current_env, {})
        env_key = env_info.get("api_key")
        env_id = env_info.get("id")

        if not env_key and not self.token:
            self.set_status(f"[red]Missing API key / token for env '{self.current_env}'. Run seed first.[/red]")
            return

        self.set_status(f"Fetching flags for [{self.current_env}]...")

        # Fetch featurestates via Flagsmith API
        url = f"{self.flagsmith_url}/api/v1/environments/{env_key}/featurestates/"
        try:
            r = requests.get(url, headers=self.get_auth_headers(), timeout=3)
            if r.status_code != 200:
                # Fallback to public flags endpoint
                pub_url = f"{self.flagsmith_url}/api/v1/flags/"
                r = requests.get(pub_url, headers={"X-Environment-Key": env_key}, timeout=3)
                if r.status_code == 200:
                    raw_items = r.json()
                    for item in raw_items:
                        feat = item.get("feature", {})
                        name = feat.get("name", "unknown")
                        state_id = item.get("id")
                        enabled = bool(item.get("enabled", False))
                        val = str(item.get("feature_state_value") or "-")
                        status_str = "[green bold]● ON [/green bold]" if enabled else "[dim red]○ OFF[/dim red]"
                        self.flags_data.append({"id": state_id, "name": name, "enabled": enabled, "key": env_key})
                        table.add_row(name, status_str, val, str(state_id))
                    self.set_status(f"Loaded {len(raw_items)} flags for [{self.current_env}] (read-only mode).")
                    return
                self.set_status(f"[red]Error fetching flags: HTTP {r.status_code}[/red]")
                return

            data = r.json()
            items = data.get("results", data) if isinstance(data, dict) else data

            for item in items:
                feat = item.get("feature_state_value")
                state_id = item.get("id")
                enabled = bool(item.get("enabled", False))
                name = item.get("feature_name") or str(item.get("feature", "unknown"))
                val = str(feat) if feat is not None else "-"

                status_str = "[green bold]● ON [/green bold]" if enabled else "[dim red]○ OFF[/dim red]"
                self.flags_data.append({
                    "id": state_id,
                    "name": name,
                    "enabled": enabled,
                    "key": env_key
                })
                table.add_row(name, status_str, val, str(state_id))

            self.set_status(f"Loaded {len(self.flags_data)} flags for [{self.current_env}]. Ready.")
        except Exception as e:
            self.set_status(f"[red]Connection error: {e}[/red]")

    def action_refresh_data(self) -> None:
        self.load_flags_for_current_env()

    def action_toggle_flag(self) -> None:
        table = self.query_one(DataTable)
        if table.cursor_row is None or table.cursor_row >= len(self.flags_data):
            self.set_status("[yellow]No flag selected to toggle.[/yellow]")
            return

        selected = self.flags_data[table.cursor_row]
        state_id = selected["id"]
        env_key = selected["key"]
        new_state = not selected["enabled"]
        name = selected["name"]

        self.set_status(f"Toggling '{name}' -> {'ON' if new_state else 'OFF'}...")

        # Update via Flagsmith featurestates endpoint
        url = f"{self.flagsmith_url}/api/v1/environments/{env_key}/featurestates/{state_id}/"
        try:
            r = requests.patch(
                url,
                json={"enabled": new_state},
                headers=self.get_auth_headers(),
                timeout=3
            )
            if r.status_code in [200, 201]:
                selected["enabled"] = new_state
                status_str = "[green bold]● ON [/green bold]" if new_state else "[dim red]○ OFF[/dim red]"
                table.update_cell_at((table.cursor_row, 1), status_str)
                self.set_status(f"[green]'{name}' updated successfully in [{self.current_env}][/green]")
            else:
                self.set_status(f"[red]Toggle failed: HTTP {r.status_code} {r.text}[/red]")
        except Exception as e:
            self.set_status(f"[red]Failed to send toggle request: {e}[/red]")

if __name__ == "__main__":
    app = FlagdeckDash()
    app.run()
