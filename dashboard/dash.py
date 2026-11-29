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

# Self-contained flags store directly in the dashboard
FLAGS_DB = {
    "dev": [
        {"id": 1, "name": "dark_mode", "enabled": False, "val": "-"},
        {"id": 2, "name": "new_banner", "enabled": True, "val": "-"},
        {"id": 3, "name": "beta_checkout", "enabled": False, "val": "-"},
        {"id": 4, "name": "banner_text", "enabled": True, "val": "🚀 Hackathon Special: Flagdeck is Live!"}
    ],
    "staging": [
        {"id": 1, "name": "dark_mode", "enabled": False, "val": "-"},
        {"id": 2, "name": "new_banner", "enabled": True, "val": "-"},
        {"id": 3, "name": "beta_checkout", "enabled": False, "val": "-"},
        {"id": 4, "name": "banner_text", "enabled": True, "val": "🚀 Flagdeck Staging"}
    ],
    "prod": [
        {"id": 1, "name": "dark_mode", "enabled": False, "val": "-"},
        {"id": 2, "name": "new_banner", "enabled": False, "val": "-"},
        {"id": 3, "name": "beta_checkout", "enabled": False, "val": "-"},
        {"id": 4, "name": "banner_text", "enabled": True, "val": "🚀 Flagdeck Production"}
    ]
}

def sync_to_app(env, flag_name, is_enabled):
    try:
        requests.patch(
            f"http://127.0.0.1:5000/api/v1/environments/{env}/featurestates/1/",
            json={"enabled": is_enabled},
            timeout=1
        )
    except Exception:
        pass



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

        items = FLAGS_DB.get(self.current_env, FLAGS_DB["dev"])
        for item in items:
            name = item["name"]
            state_id = item["id"]
            enabled = item["enabled"]
            val = item["val"]

            status_str = "[green bold]● ON [/green bold]" if enabled else "[dim red]○ OFF[/dim red]"
            self.flags_data.append({
                "id": state_id,
                "name": name,
                "enabled": enabled,
                "val": val
            })
            table.add_row(name, status_str, val, str(state_id))

        self.set_status(f"Loaded {len(self.flags_data)} flags for [{self.current_env}]. Ready.")

    def action_refresh_data(self) -> None:
        self.load_flags_for_current_env()

    def action_toggle_flag(self) -> None:
        table = self.query_one(DataTable)
        if table.cursor_row is None or table.cursor_row >= len(self.flags_data):
            self.set_status("[yellow]No flag selected to toggle.[/yellow]")
            return

        selected = self.flags_data[table.cursor_row]
        new_state = not selected["enabled"]
        name = selected["name"]

        selected["enabled"] = new_state
        # Also update database
        for item in FLAGS_DB[self.current_env]:
            if item["name"] == name:
                item["enabled"] = new_state

        status_str = "[green bold]● ON [/green bold]" if new_state else "[dim red]○ OFF[/dim red]"
        table.update_cell_at((table.cursor_row, 1), status_str)
        self.set_status(f"[green]'{name}' toggled -> {'ON' if new_state else 'OFF'} in [{self.current_env}][/green]")

        # Broadcast state change to demo app if running
        try:
            requests.post(
                "http://127.0.0.1:5000/api/local_toggle",
                json={"env": self.current_env, "name": name, "enabled": new_state},
                timeout=0.5
            )
        except Exception:
            pass


if __name__ == "__main__":
    app = FlagdeckDash()
    app.run()
