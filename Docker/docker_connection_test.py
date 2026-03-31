"""
Docker Connection Test (Docker Hub + Azure Container Registry)
===============================================================
Tests both Docker Hub and ACR — images, tags, push history,
deployment info, and everything useful for SDLC agent context.

Folder: AgenticSDLC-Chat/Docker/

Setup:
  Create a .env file in the same folder with:

  # Docker Hub
  DOCKERHUB_USERNAME=your_dockerhub_username
  DOCKERHUB_TOKEN=your_dockerhub_access_token   (or password)

  # Azure Container Registry
  ACR_NAME=your_registry_name                   (e.g. mycompany  → mycompany.azurecr.io)
  ACR_USERNAME=your_acr_username                (from Azure portal → ACR → Access keys)
  ACR_PASSWORD=your_acr_password                (from Azure portal → ACR → Access keys)

Install dependencies:
  pip install requests python-dotenv

Run:
  python docker_connection_test.py

Notes:
  - Docker Hub token: hub.docker.com → Account Settings → Security → New Access Token
  - ACR credentials: portal.azure.com → Container registries → your registry → Access keys
  - If you only have one (Hub or ACR), leave the other blank — script handles it
"""

import os
import sys
import base64
import json
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    print("ERROR: Run: pip install requests python-dotenv")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("WARNING: python-dotenv not installed. Using system env vars.\n")

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
DOCKERHUB_USERNAME = os.getenv("DOCKERHUB_USERNAME")
DOCKERHUB_TOKEN    = os.getenv("DOCKERHUB_TOKEN")

ACR_NAME     = os.getenv("ACR_NAME")        # just the name, not full URL
ACR_USERNAME = os.getenv("ACR_USERNAME")
ACR_PASSWORD = os.getenv("ACR_PASSWORD")

DOCKERHUB_API = "https://hub.docker.com/v2"
ACR_API       = f"https://{ACR_NAME}.azurecr.io" if ACR_NAME else None

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def section(title):
    print(f"\n{'─'*57}")
    print(f"  {title}")
    print(f"{'─'*57}")

def ok(msg):   print(f"  ✓  {msg}")
def warn(msg): print(f"  ⚠  {msg}")
def err(msg):  print(f"  ✗  {msg}")
def info(msg): print(f"     {msg}")
def header(msg): print(f"\n  {msg}")


def ago(iso):
    if not iso:
        return "unknown"
    try:
        iso = iso.split(".")[0].replace("Z", "").replace("+00:00", "")
        dt  = datetime.fromisoformat(iso)
        diff = datetime.utcnow() - dt
        days = diff.days
        if days < 0:
            return "just now"
        if days == 0:
            h = diff.seconds // 3600
            m = (diff.seconds % 3600) // 60
            if h > 0:
                return f"{h}h ago"
            return f"{m}m ago" if m else "just now"
        if days < 30:
            return f"{days}d ago"
        months = days // 30
        return f"{months}mo ago"
    except Exception:
        return str(iso)[:10]


def sizeof(size_bytes):
    if not size_bytes:
        return "unknown size"
    size_bytes = int(size_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


# ═════════════════════════════════════════════
# DOCKER HUB TESTS
# ═════════════════════════════════════════════

def dockerhub_get_token():
    """Get JWT token for Docker Hub API."""
    r = requests.post(
        f"{DOCKERHUB_API}/users/login",
        json={"username": DOCKERHUB_USERNAME, "password": DOCKERHUB_TOKEN},
        timeout=10
    )
    if r.status_code == 200:
        return r.json().get("token")
    return None


def test_dockerhub_auth():
    section("DOCKER HUB — 1. Authentication")
    if not DOCKERHUB_USERNAME or not DOCKERHUB_TOKEN:
        warn("DOCKERHUB_USERNAME or DOCKERHUB_TOKEN not set in .env — skipping Hub tests")
        return None

    token = dockerhub_get_token()
    if not token:
        err("Docker Hub login failed — check username and token/password")
        return None

    ok(f"Authenticated as: {DOCKERHUB_USERNAME}")
    return token


def test_dockerhub_account(token):
    section("DOCKER HUB — 2. Account info")
    if not token:
        warn("Skipping — not authenticated")
        return False

    r = requests.get(
        f"{DOCKERHUB_API}/users/{DOCKERHUB_USERNAME}",
        headers={"Authorization": f"JWT {token}"},
        timeout=10
    )
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    d = r.json()
    ok(f"Username   : {d.get('username')}")
    ok(f"Full name  : {d.get('full_name') or 'not set'}")
    ok(f"Company    : {d.get('company') or 'not set'}")
    info(f"Joined     : {d.get('date_joined', '?')[:10]}")
    return True


def test_dockerhub_repos(token):
    section("DOCKER HUB — 3. Repositories (images)")
    if not token:
        warn("Skipping — not authenticated")
        return False

    r = requests.get(
        f"{DOCKERHUB_API}/repositories/{DOCKERHUB_USERNAME}",
        headers={"Authorization": f"JWT {token}"},
        params={"page_size": 20, "ordering": "last_updated"},
        timeout=10
    )
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:100]}")
        return False

    results = r.json().get("results", [])
    count   = r.json().get("count", 0)
    ok(f"Found {count} image repository(ies)")

    if not results:
        info("  No images pushed yet — that's okay for a new account")
        return []

    for repo in results:
        name        = repo.get("name")
        description = repo.get("description") or "no description"
        pulls       = repo.get("pull_count", 0)
        stars       = repo.get("star_count", 0)
        updated     = ago(repo.get("last_updated"))
        is_private  = repo.get("is_private", False)
        visibility  = "private" if is_private else "public"
        info(f"\n  [{visibility}] {DOCKERHUB_USERNAME}/{name}")
        info(f"    Description : {description[:55]}")
        info(f"    Pulls: {pulls}  Stars: {stars}  Last updated: {updated}")

    return results  # return for tag testing


def test_dockerhub_tags(token, repos):
    section("DOCKER HUB — 4. Image tags & push history")
    if not token or not repos:
        warn("Skipping — no repos found")
        return False

    for repo in repos[:3]:  # check first 3 repos
        name = repo.get("name")
        info(f"\n  Image: {DOCKERHUB_USERNAME}/{name}")

        r = requests.get(
            f"{DOCKERHUB_API}/repositories/{DOCKERHUB_USERNAME}/{name}/tags",
            headers={"Authorization": f"JWT {token}"},
            params={"page_size": 10, "ordering": "-last_updated"},
            timeout=10
        )
        if r.status_code != 200:
            err(f"  Failed to get tags: {r.status_code}")
            continue

        tags = r.json().get("results", [])
        ok(f"  Found {len(tags)} tag(s)")

        for tag in tags:
            tag_name  = tag.get("name")
            pushed    = ago(tag.get("last_updated"))
            size      = sizeof(tag.get("full_size"))
            pusher    = tag.get("last_updater_username", "unknown")

            # Get digest (image ID) if available
            images    = tag.get("images", [])
            digest    = images[0].get("digest", "")[:19] if images else ""
            arch      = images[0].get("architecture", "?") if images else "?"

            info(f"    tag: {tag_name:<20} size: {size:<10} pushed: {pushed:<12} by: {pusher}")
            if digest:
                info(f"         digest: {digest}...  arch: {arch}")

    return True


def test_dockerhub_activity(token, repos):
    section("DOCKER HUB — 5. Deployment & activity summary (SDLC context)")
    if not token or not repos:
        warn("Skipping — no repos found")
        return False

    ok("SDLC-relevant data extracted from Docker Hub:")

    for repo in repos[:5]:
        name    = repo.get("name")
        updated = ago(repo.get("last_updated"))
        pulls   = repo.get("pull_count", 0)
        info(f"\n  {DOCKERHUB_USERNAME}/{name}")
        info(f"    Last deploy  : {updated}")
        info(f"    Total pulls  : {pulls}  (proxy for deployment frequency)")
        info(f"    Is private   : {repo.get('is_private', False)}")

    return True


# ═════════════════════════════════════════════
# AZURE CONTAINER REGISTRY TESTS
# ═════════════════════════════════════════════

def acr_get_token():
    """Get ACR Bearer token via Basic auth exchange."""
    if not ACR_NAME or not ACR_USERNAME or not ACR_PASSWORD:
        return None

    # Exchange basic creds for bearer token
    encoded = base64.b64encode(f"{ACR_USERNAME}:{ACR_PASSWORD}".encode()).decode()
    r = requests.get(
        f"{ACR_API}/v2/",
        headers={"Authorization": f"Basic {encoded}"},
        timeout=10
    )
    # 401 with WWW-Authenticate means registry exists, creds may need token exchange
    if r.status_code in (200, 401):
        return encoded  # use basic auth directly for simplicity
    return None


def acr_request(path, auth_encoded, params=None):
    return requests.get(
        f"{ACR_API}{path}",
        headers={"Authorization": f"Basic {auth_encoded}"},
        params=params,
        timeout=10
    )


def test_acr_auth():
    section("AZURE CONTAINER REGISTRY — 1. Authentication")
    if not ACR_NAME:
        warn("ACR_NAME not set in .env — skipping ACR tests")
        return None
    if not ACR_USERNAME or not ACR_PASSWORD:
        warn("ACR_USERNAME or ACR_PASSWORD not set — skipping ACR tests")
        return None

    info(f"Registry URL: {ACR_NAME}.azurecr.io")

    encoded = base64.b64encode(f"{ACR_USERNAME}:{ACR_PASSWORD}".encode()).decode()
    r = requests.get(
        f"{ACR_API}/v2/",
        headers={"Authorization": f"Basic {encoded}"},
        timeout=10
    )

    if r.status_code == 200:
        ok(f"Authenticated to ACR: {ACR_NAME}.azurecr.io")
        ok(f"Username: {ACR_USERNAME}")
        return encoded
    elif r.status_code == 401:
        err(f"Auth failed: 401 — check ACR_USERNAME and ACR_PASSWORD")
        info("  Get credentials from: Azure Portal → Container registries → {ACR_NAME} → Access keys")
        return None
    else:
        err(f"Unexpected response: {r.status_code}")
        return None


def test_acr_repositories(auth):
    section("AZURE CONTAINER REGISTRY — 2. Repositories (images)")
    if not auth:
        warn("Skipping — not authenticated")
        return False

    r = acr_request("/acr/v1/_catalog", auth, params={"n": 30})
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:100]}")
        return False

    repos = r.json().get("repositories") or []
    ok(f"Found {len(repos)} image(s) in {ACR_NAME}.azurecr.io")

    if not repos:
        info("  Registry is empty — no images pushed yet")
        return []

    for repo in repos:
        info(f"  • {repo}")

    return repos


def test_acr_tags(auth, repos):
    section("AZURE CONTAINER REGISTRY — 3. Tags & push history")
    if not auth or not repos:
        warn("Skipping — no repos found")
        return False

    for repo in repos[:3]:
        info(f"\n  Image: {ACR_NAME}.azurecr.io/{repo}")

        r = acr_request(f"/acr/v1/{repo}/_tags", auth,
                        params={"orderby": "timedesc", "n": 10})
        if r.status_code != 200:
            err(f"  Failed to get tags: {r.status_code}")
            continue

        tags = r.json().get("tags", [])
        ok(f"  Found {len(tags)} tag(s)")

        for tag in tags:
            tag_name    = tag.get("name")
            last_update = ago(tag.get("lastUpdateTime"))
            digest      = tag.get("digest", "")[:19]
            signed      = tag.get("signed", False)
            info(f"    tag: {tag_name:<20} pushed: {last_update:<12} digest: {digest}...")
            if signed:
                info(f"         signed: yes (content trust enabled)")

    return True


def test_acr_manifests(auth, repos):
    section("AZURE CONTAINER REGISTRY — 4. Manifests (deployment metadata)")
    if not auth or not repos:
        warn("Skipping — no repos found")
        return False

    ok("SDLC-relevant manifest data:")

    for repo in repos[:2]:
        r = acr_request(f"/acr/v1/{repo}/_manifests", auth,
                        params={"orderby": "timedesc", "n": 5})
        if r.status_code != 200:
            continue

        manifests = r.json().get("manifests", [])
        info(f"\n  {repo} — {len(manifests)} manifest(s):")

        for m in manifests:
            digest      = m.get("digest", "")[:22]
            tags        = ", ".join(m.get("tags") or ["<untagged>"])
            created     = ago(m.get("createdTime"))
            last_update = ago(m.get("lastUpdateTime"))
            size        = sizeof(m.get("imageSize"))

            info(f"    digest : {digest}...")
            info(f"    tags   : {tags}")
            info(f"    created: {created}  last used: {last_update}  size: {size}")

    return True


def test_acr_registry_info(auth):
    section("AZURE CONTAINER REGISTRY — 5. Registry properties")
    if not auth:
        warn("Skipping — not authenticated")
        return False

    r = acr_request("/acr/v1/_health", auth)
    if r.status_code == 200:
        ok("Registry health check: OK")
    else:
        info(f"Health endpoint returned {r.status_code} — registry still accessible")

    ok(f"Registry FQDN : {ACR_NAME}.azurecr.io")
    ok(f"Login server  : {ACR_NAME}.azurecr.io")
    info("  To pull an image: docker pull {ACR_NAME}.azurecr.io/<image>:<tag>")
    info("  To push an image: docker push {ACR_NAME}.azurecr.io/<image>:<tag>")
    return True


# ═════════════════════════════════════════════
# MAIN
# ═════════════════════════════════════════════

def main():
    print("\n" + "═"*57)
    print("  Docker Connection Test")
    print("  Docker Hub + Azure Container Registry")
    print(f"  Time : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═"*57)

    results = {}

    # ── Docker Hub ───────────────────────────
    header("[ DOCKER HUB ]")
    hub_token = test_dockerhub_auth()
    results["hub_auth"] = hub_token is not None

    if hub_token:
        results["hub_account"]  = test_dockerhub_account(hub_token)
        repos = test_dockerhub_repos(hub_token)
        results["hub_repos"]    = bool(repos) if repos is not False else False
        results["hub_tags"]     = test_dockerhub_tags(hub_token, repos if repos else [])
        results["hub_activity"] = test_dockerhub_activity(hub_token, repos if repos else [])
    else:
        for k in ["hub_account", "hub_repos", "hub_tags", "hub_activity"]:
            results[k] = False

    # ── Azure Container Registry ─────────────
    header("[ AZURE CONTAINER REGISTRY ]")
    acr_auth = test_acr_auth()
    results["acr_auth"] = acr_auth is not None

    if acr_auth:
        acr_repos = test_acr_repositories(acr_auth)
        results["acr_repos"]     = acr_repos is not False
        results["acr_tags"]      = test_acr_tags(acr_auth, acr_repos if acr_repos else [])
        results["acr_manifests"] = test_acr_manifests(acr_auth, acr_repos if acr_repos else [])
        results["acr_info"]      = test_acr_registry_info(acr_auth)
    else:
        for k in ["acr_repos", "acr_tags", "acr_manifests", "acr_info"]:
            results[k] = False

    # ── Summary ──────────────────────────────
    section("SUMMARY")

    hub_tests = {k: v for k, v in results.items() if k.startswith("hub")}
    acr_tests = {k: v for k, v in results.items() if k.startswith("acr")}

    print("  Docker Hub:")
    for name, passed in hub_tests.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"    {status}  {name.replace('hub_', '')}")

    print("\n  Azure Container Registry:")
    for name, passed in acr_tests.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"    {status}  {name.replace('acr_', '')}")

    passed = sum(1 for v in results.values() if v)
    total  = len(results)
    print(f"\n  {passed}/{total} tests passed")

    hub_ok = results.get("hub_auth")
    acr_ok = results.get("acr_auth")

    if hub_ok and acr_ok:
        print("\n  Both Docker Hub and ACR connected successfully.")
        print("  Ready to move on to Microsoft Teams.\n")
    elif hub_ok:
        print("\n  Docker Hub connected. ACR needs credentials.")
        print("  Get them from: Azure Portal → Container registries → Access keys\n")
    elif acr_ok:
        print("\n  ACR connected. Docker Hub needs credentials.\n")
    else:
        print("\n  Both need credentials — check your .env file.\n")


if __name__ == "__main__":
    main()