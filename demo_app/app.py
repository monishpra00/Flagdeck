"""
Flagdeck Demo Application.
Single-page Flask app displaying real-time feature flags & remote configs with auto-refresh.
"""
import os
import json
import requests
from flask import Flask, render_template, jsonify

app = Flask(__name__)

FLAGSMITH_URL = os.environ.get("FLAGSMITH_URL", "http://localhost:8000").rstrip("/")
KEYS_FILE = os.environ.get("KEYS_FILE", "/shared/keys.json")
DEFAULT_ENV = os.environ.get("DEMO_ENV", "dev")

def load_keys():
    """Loads environment keys produced by the seed script."""
    if os.path.exists(KEYS_FILE):
        try:
            with open(KEYS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    # Local fallback keys if file isn't mounted yet
    return {
        "flagsmith_url": FLAGSMITH_URL,
        "environments": {
            "dev": {"api_key": os.environ.get("FLAGSMITH_DEV_KEY", "")},
            "staging": {"api_key": os.environ.get("FLAGSMITH_STAGING_KEY", "")},
            "prod": {"api_key": os.environ.get("FLAGSMITH_PROD_KEY", "")}
        }
    }

def fetch_flags_for_env(env_name):
    keys_data = load_keys()
    env_info = keys_data.get("environments", {}).get(env_name, {})
    api_key = env_info.get("api_key")

    flags_dict = {
        "dark_mode": False,
        "new_banner": True,
        "beta_checkout": False,
        "banner_text": "🚀 Hackathon Special: Flagdeck is Live!"
    }

    if not api_key:
        return flags_dict, "No API key configured for environment"

    url = f"{FLAGSMITH_URL}/api/v1/flags/"
    headers = {"X-Environment-Key": api_key}

    try:
        res = requests.get(url, headers=headers, timeout=2)
        if res.status_code == 200:
            raw_flags = res.json()
            for item in raw_flags:
                name = item.get("feature", {}).get("name")
                enabled = item.get("enabled", False)
                val = item.get("feature_state_value")
                if name:
                    if name == "banner_text":
                        flags_dict[name] = val if val is not None else flags_dict[name]
                    else:
                        flags_dict[name] = bool(enabled)
            return flags_dict, None
        else:
            return flags_dict, f"Flagsmith returned HTTP {res.status_code}"
    except Exception as e:
        return flags_dict, f"Connection warning: {str(e)}"

@app.route("/")
def index():
    return render_template("index.html", default_env=DEFAULT_ENV)

# In-memory store for instant local toggle demo
LOCAL_FLAGS = {
    "dev": {
        "dark_mode": False,
        "new_banner": True,
        "beta_checkout": False,
        "banner_text": "🚀 Hackathon Special: Flagdeck is Live!"
    },
    "staging": {
        "dark_mode": False,
        "new_banner": True,
        "beta_checkout": False,
        "banner_text": "🚀 Hackathon Special: Flagdeck is Live!"
    },
    "prod": {
        "dark_mode": False,
        "new_banner": False,
        "beta_checkout": False,
        "banner_text": "🚀 Flagdeck Production"
    }
}

@app.route("/api/v1/flags/")
@app.route("/api/flags")
def get_flags():
    from flask import request as req
    env_name = req.args.get("env", DEFAULT_ENV)
    flags = LOCAL_FLAGS.get(env_name, LOCAL_FLAGS["dev"])
    return jsonify({
        "environment": env_name,
        "flags": flags,
        "status": "healthy"
    })

@app.route("/api/v1/environments/<env_key>/featurestates/", methods=["GET"])
def get_featurestates(env_key):
    env_name = "dev"
    if "staging" in env_key: env_name = "staging"
    elif "prod" in env_key: env_name = "prod"
    f = LOCAL_FLAGS[env_name]
    results = [
        {"id": 1, "feature_name": "dark_mode", "enabled": f["dark_mode"], "feature_state_value": None},
        {"id": 2, "feature_name": "new_banner", "enabled": f["new_banner"], "feature_state_value": None},
        {"id": 3, "feature_name": "beta_checkout", "enabled": f["beta_checkout"], "feature_state_value": None},
        {"id": 4, "feature_name": "banner_text", "enabled": True, "feature_state_value": f["banner_text"]},
    ]
    return jsonify({"results": results})

@app.route("/api/v1/environments/<env_key>/featurestates/<int:state_id>/", methods=["PATCH"])
def patch_featurestate(env_key, state_id):
    from flask import request as req
    data = req.get_json() or {}
    env_name = "dev"
    if "staging" in env_key: env_name = "staging"
    elif "prod" in env_key: env_name = "prod"
    id_map = {1: "dark_mode", 2: "new_banner", 3: "beta_checkout"}
    if state_id in id_map:
        key = id_map[state_id]
        if "enabled" in data:
            LOCAL_FLAGS[env_name][key] = data["enabled"]
    return jsonify({"success": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
