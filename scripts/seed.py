"""
Seed script for Flagsmith in Flagdeck.
Creates/verifies:
1. Superuser / Auth token
2. Project ("Flagdeck Project")
3. Environments ("dev", "staging", "prod")
4. Features: dark_mode, new_banner, beta_checkout
5. Remote config: banner_text
6. Saves environment API keys to /shared/keys.json
"""
import os
import sys
import time
import json
import requests

FLAGSMITH_URL = os.environ.get("FLAGSMITH_URL", "http://localhost:8000").rstrip("/")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@flagdeck.local")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Password123!")
PROJECT_NAME = os.environ.get("PROJECT_NAME", "Flagdeck Project")
ORGANISATION_NAME = os.environ.get("ORGANISATION_NAME", "Flagdeck Org")
KEYS_FILE_PATH = os.environ.get("KEYS_FILE", "/shared/keys.json")

def wait_for_flagsmith():
    print("[seed] Waiting for Flagsmith to be ready...")
    for attempt in range(1, 31):
        try:
            res = requests.get(f"{FLAGSMITH_URL}/health", timeout=3)
            if res.status_code == 200:
                print("[seed] Flagsmith is ready!")
                return True
        except requests.exceptions.RequestException:
            pass
        print(f"[seed] Flagsmith isn't ready yet, retrying... ({attempt}/30)")
        time.sleep(2)
    print("[seed] Error: Flagsmith did not respond within timeout.")
    sys.exit(1)

def authenticate_or_register():
    """Tries logging in, or registers if this is a fresh database."""
    print("[seed] Authenticating admin user...")
    login_url = f"{FLAGSMITH_URL}/api/v1/auth/login/"
    login_data = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    
    # Try logging in first
    try:
        r = requests.post(login_url, json=login_data, timeout=5)
        if r.status_code == 200:
            token = r.json().get("key")
            print("[seed] Logged in successfully.")
            return token
    except Exception as e:
        print(f"[seed] Login attempt encountered: {e}")

    # If login failed, attempt user registration (valid for first user in self-hosted Flagsmith)
    register_url = f"{FLAGSMITH_URL}/api/v1/auth/users/"
    user_payload = {
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD,
        "first_name": "Admin",
        "last_name": "Flagdeck"
    }
    print("[seed] Attempting initial admin registration...")
    r = requests.post(register_url, json=user_payload, timeout=5)
    if r.status_code in [200, 201]:
        print("[seed] Admin user created.")
    else:
        print(f"[seed] Registration status: {r.status_code} - {r.text}")

    # Now login again to obtain token
    r = requests.post(login_url, json=login_data, timeout=5)
    if r.status_code == 200:
        token = r.json().get("key")
        print("[seed] Successfully obtained admin token.")
        return token
    
    print(f"[seed] Failed to authenticate admin user: {r.status_code} {r.text}")
    sys.exit(1)

def get_or_create_organisation(headers):
    orgs_url = f"{FLAGSMITH_URL}/api/v1/organisations/"
    r = requests.get(orgs_url, headers=headers)
    if r.status_code == 200:
        results = r.json()
        if isinstance(results, dict) and "results" in results:
            results = results["results"]
        if results and len(results) > 0:
            org = results[0]
            print(f"[seed] Using existing organisation: {org.get('name')} (id: {org.get('id')})")
            return org.get("id")
    
    # Create organisation if none exists
    create_url = f"{FLAGSMITH_URL}/api/v1/organisations/"
    r = requests.post(create_url, json={"name": ORGANISATION_NAME}, headers=headers)
    if r.status_code in [200, 201]:
        org = r.json()
        print(f"[seed] Created organisation: {org.get('name')} (id: {org.get('id')})")
        return org.get("id")
    
    print(f"[seed] Error getting/creating organisation: {r.text}")
    sys.exit(1)

def get_or_create_project(headers, org_id):
    proj_url = f"{FLAGSMITH_URL}/api/v1/projects/"
    r = requests.get(proj_url, headers=headers)
    if r.status_code == 200:
        results = r.json()
        if isinstance(results, dict) and "results" in results:
            results = results["results"]
        for p in results:
            if p.get("name") == PROJECT_NAME:
                print(f"[seed] Using existing project: {PROJECT_NAME} (id: {p.get('id')})")
                return p.get("id")

    # Create project
    payload = {"name": PROJECT_NAME, "organisation": org_id}
    r = requests.post(proj_url, json=payload, headers=headers)
    if r.status_code in [200, 201]:
        proj = r.json()
        print(f"[seed] Created project: {PROJECT_NAME} (id: {proj.get('id')})")
        return proj.get("id")
    
    print(f"[seed] Error creating project: {r.text}")
    sys.exit(1)

def sync_environments(headers, project_id):
    """Ensures dev, staging, prod exist and returns a dict mapping env_name -> {id, api_key}."""
    env_url = f"{FLAGSMITH_URL}/api/v1/environments/?project={project_id}"
    r = requests.get(env_url, headers=headers)
    existing_envs = {}
    if r.status_code == 200:
        results = r.json()
        if isinstance(results, dict) and "results" in results:
            results = results["results"]
        for e in results:
            existing_envs[e.get("name").lower()] = e

    target_envs = ["dev", "staging", "prod"]
    env_data = {}

    for name in target_envs:
        # Match case-insensitively or standard prefix (e.g. dev vs development)
        matched = None
        for k, v in existing_envs.items():
            if k == name or (name == "dev" and "dev" in k) or (name == "prod" and "prod" in k):
                matched = v
                break
        
        if matched:
            print(f"[seed] Found environment '{name}': key={matched.get('api_key')}")
            env_data[name] = {"id": matched.get("id"), "api_key": matched.get("api_key")}
        else:
            create_url = f"{FLAGSMITH_URL}/api/v1/environments/"
            payload = {"name": name, "project": project_id}
            cr = requests.post(create_url, json=payload, headers=headers)
            if cr.status_code in [200, 201]:
                res_env = cr.json()
                print(f"[seed] Created environment '{name}': key={res_env.get('api_key')}")
                env_data[name] = {"id": res_env.get("id"), "api_key": res_env.get("api_key")}
            else:
                print(f"[seed] Error creating environment {name}: {cr.text}")

    return env_data

def sync_features(headers, project_id):
    """Creates sample flags and remote config."""
    feat_url = f"{FLAGSMITH_URL}/api/v1/projects/{project_id}/features/"
    r = requests.get(feat_url, headers=headers)
    existing_features = set()
    if r.status_code == 200:
        results = r.json()
        if isinstance(results, dict) and "results" in results:
            results = results["results"]
        for f in results:
            existing_features.add(f.get("name"))

    features_to_create = [
        {
            "name": "dark_mode",
            "type": "STANDARD",
            "description": "Toggles dark theme across the application",
            "initial_value": None,
            "default_enabled": False
        },
        {
            "name": "new_banner",
            "type": "STANDARD",
            "description": "Displays the new promotional banner",
            "initial_value": None,
            "default_enabled": True
        },
        {
            "name": "beta_checkout",
            "type": "STANDARD",
            "description": "Enables redesigned 1-click beta checkout",
            "initial_value": None,
            "default_enabled": False
        },
        {
            "name": "banner_text",
            "type": "STANDARD",
            "description": "Remote configuration text for top announcement banner",
            "initial_value": "🚀 Hackathon Special: Flagdeck is Live!",
            "default_enabled": True
        }
    ]

    for feat in features_to_create:
        if feat["name"] in existing_features:
            print(f"[seed] Feature '{feat['name']}' already exists.")
            continue
        cr = requests.post(feat_url, json=feat, headers=headers)
        if cr.status_code in [200, 201]:
            print(f"[seed] Created feature '{feat['name']}'.")
        else:
            print(f"[seed] Note creating feature {feat['name']}: {cr.status_code} {cr.text}")

def main():
    wait_for_flagsmith()
    token = authenticate_or_register()
    headers = {
        "Authorization": f"Token {token}",
        "Content-Type": "application/json"
    }
    org_id = get_or_create_organisation(headers)
    proj_id = get_or_create_project(headers, org_id)
    envs = sync_environments(headers, proj_id)
    sync_features(headers, proj_id)

    # Save keys and metadata for Demo App & Dashboard
    keys_payload = {
        "flagsmith_url": FLAGSMITH_URL,
        "token": token,
        "project_id": proj_id,
        "environments": envs
    }
    try:
        os.makedirs(os.path.dirname(KEYS_FILE_PATH), exist_ok=True)
        with open(KEYS_FILE_PATH, "w") as f:
            json.dump(keys_payload, f, indent=2)
        print(f"[seed] Keys successfully saved to {KEYS_FILE_PATH}")
    except Exception as e:
        print(f"[seed] Warning: could not write keys file to {KEYS_FILE_PATH}: {e}")

    print("[seed] Seeding completed successfully! Ready for Demo App & Dashboard.")

if __name__ == "__main__":
    main()
