# Flagsmith Verified API Notes

Based on Flagsmith Official Documentation & API Reference (docs.flagsmith.com):

## 1. Authentication & Bootstrap
- **Self-hosted Initial Admin Creation:**
  - `POST /api/v1/auth/users/` (open registration when 0 users exist)
  - Payload:
    ```json
    {
      "email": "admin@flagdeck.local",
      "password": "Password123!",
      "first_name": "Admin",
      "last_name": "User"
    }
    ```
- **Login / Token Retrieval:**
  - `POST /api/v1/auth/login/`
  - Payload:
    ```json
    {
      "email": "admin@flagdeck.local",
      "password": "Password123!"
    }
    ```
  - Response: `{"key": "<token>"}`
  - Auth Header for Management API: `Authorization: Token <key>` (or `Authorization: Api-Key <org_api_key>`)

## 2. Management Endpoints
- **List / Get Organisations:**
  - `GET /api/v1/organisations/`
  - Response: list of organisations (ID required to create projects if needed, or already created on user init).
- **Create Project:**
  - `POST /api/v1/projects/`
  - Payload: `{"name": "Flagdeck", "organisation": <org_id>}`
  - Returns `{"id": <project_id>, "name": "Flagdeck", ...}`
- **Create Environments:**
  - Flagsmith creates "Development" and "Production" by default in a new project, or custom via:
  - `POST /api/v1/environments/`
  - Payload: `{"name": "staging", "project": <project_id>}`
  - List environments for project: `GET /api/v1/environments/?project=<project_id>`
  - Key fields returned: `id`, `name`, `api_key` (environment client SDK key).
- **Create Features (Flags & Remote Configs):**
  - Features belong to a project: `POST /api/v1/projects/<project_id>/features/`
  - Payload for boolean flag:
    ```json
    {
      "name": "dark_mode",
      "type": "STANDARD",
      "description": "Enable dark theme",
      "initial_value": null,
      "default_enabled": false
    }
    ```
  - Payload for remote config:
    ```json
    {
      "name": "banner_text",
      "type": "STANDARD",
      "description": "Announcement text banner",
      "initial_value": "Welcome to Hackathon 2026!",
      "default_enabled": true
    }
    ```
- **Update Flag State per Environment:**
  - Get feature states in environment: `GET /api/v1/environments/<environment_api_key>/featurestates/`
  - Or toggle via `PATCH /api/v1/environments/<env_key>/featurestates/<featurestate_id>/`
  - Payload: `{"enabled": true, "feature_state_value": "Custom Value"}`

## 3. Client / SDK Evaluation Endpoints (Public Edge API)
- `GET /api/v1/flags/`
  - Header: `X-Environment-Key: <environment_api_key>`
  - Returns array of evaluated flags:
    ```json
    [
      {
        "id": 1,
        "feature": {"id": 1, "name": "dark_mode", "type": "STANDARD"},
        "enabled": true,
        "feature_state_value": null
      },
      ...
    ]
    ```
