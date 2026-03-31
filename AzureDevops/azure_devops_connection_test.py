"""
Azure DevOps Connection Test
=============================
Tests connection to Azure DevOps — Repos, Pipelines, Boards, and Work Items.

Folder: AgenticSDLC-Chat/AzureDevOps/

Setup:
  Create a .env file in the same folder with:
    AZURE_DEVOPS_TOKEN=your_pat_here
    AZURE_DEVOPS_ORG=your-org-name          (from dev.azure.com/THIS-PART)
    AZURE_DEVOPS_PROJECT=your-project-name

Install dependencies:
  pip install requests python-dotenv

Run:
  python azure_devops_connection_test.py
"""

import os
import sys
import base64
from datetime import datetime

try:
    import requests
except ImportError:
    print("ERROR: 'requests' not installed. Run: pip install requests python-dotenv")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("WARNING: python-dotenv not installed. Using system env vars.\n")

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
TOKEN   = os.getenv("AZURE_DEVOPS_TOKEN")
ORG     = os.getenv("AZURE_DEVOPS_ORG")
PROJECT = os.getenv("AZURE_DEVOPS_PROJECT")

BASE    = f"https://dev.azure.com/{ORG}"
BASE_VS = f"https://vsaex.dev.azure.com/{ORG}"

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def auth_header():
    if not TOKEN:
        return {}
    encoded = base64.b64encode(f":{TOKEN}".encode()).decode()
    return {"Authorization": f"Basic {encoded}",
            "Content-Type": "application/json"}


def get(url, params=None):
    p = {"api-version": "7.1"}
    if params:
        p.update(params)
    return requests.get(url, headers=auth_header(), params=p, timeout=10)


def post(url, body, params=None):
    p = {"api-version": "7.1"}
    if params:
        p.update(params)
    return requests.post(url, headers=auth_header(), params=p,
                         json=body, timeout=10)


def section(title):
    print(f"\n{'─'*57}")
    print(f"  {title}")
    print(f"{'─'*57}")


def ok(msg):   print(f"  ✓  {msg}")
def warn(msg): print(f"  ⚠  {msg}")
def err(msg):  print(f"  ✗  {msg}")
def info(msg): print(f"     {msg}")


def ago(iso):
    if not iso:
        return "unknown"
    try:
        iso = iso.split(".")[0].replace("Z", "")
        dt  = datetime.fromisoformat(iso)
        diff = datetime.utcnow() - dt
        days = diff.days
        if days == 0:
            h = diff.seconds // 3600
            return f"{h}h ago" if h else "just now"
        return f"{days}d ago"
    except Exception:
        return iso[:10]


# ─────────────────────────────────────────────
# TESTS
# ─────────────────────────────────────────────

def test_config():
    section("0. Configuration check")
    ok_flag = True
    if not TOKEN:
        err("AZURE_DEVOPS_TOKEN not found in .env")
        ok_flag = False
    else:
        ok("AZURE_DEVOPS_TOKEN found")

    if not ORG:
        err("AZURE_DEVOPS_ORG not found in .env")
        ok_flag = False
    else:
        ok(f"Organisation : {ORG}")

    if not PROJECT:
        err("AZURE_DEVOPS_PROJECT not found in .env")
        ok_flag = False
    else:
        ok(f"Project      : {PROJECT}")

    if not ok_flag:
        print("\n  Fix your .env before continuing.\n")
        sys.exit(1)
    return True


def test_auth():
    section("1. Authentication & profile")
    r = get(f"https://app.vssps.visualstudio.com/_apis/profile/profiles/me")
    if r.status_code == 200:
        d = r.json()
        ok(f"Authenticated as: {d.get('displayName', '?')}")
        ok(f"Email           : {d.get('emailAddress', '?')}")
        return True
    else:
        err(f"Auth failed: {r.status_code} — {r.text[:120]}")
        err("Check your PAT token and org name in .env")
        return False


def test_projects():
    section("2. Projects in organisation")
    r = get(f"{BASE}/_apis/projects")
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:120]}")
        return False

    projects = r.json().get("value", [])
    ok(f"Found {len(projects)} project(s)")
    for p in projects:
        visibility = p.get("visibility", "?")
        info(f"  • {p['name']}  [{visibility}]  — {p.get('description','no description')[:50]}")
    return True


def test_repos():
    section("3. Git repositories")
    r = get(f"{BASE}/{PROJECT}/_apis/git/repositories")
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:120]}")
        return False

    repos = r.json().get("value", [])
    ok(f"Found {len(repos)} repo(s) in '{PROJECT}'")
    for repo in repos:
        info(f"  • {repo['name']}  (default branch: {repo.get('defaultBranch','?').replace('refs/heads/','')})")
    return True


def test_commits():
    section("4. Recent commits (first repo)")
    r = get(f"{BASE}/{PROJECT}/_apis/git/repositories")
    if r.status_code != 200 or not r.json().get("value"):
        err("No repos found — skipping commits test")
        return False

    repo_id = r.json()["value"][0]["id"]
    repo_name = r.json()["value"][0]["name"]

    r2 = get(f"{BASE}/{PROJECT}/_apis/git/repositories/{repo_id}/commits",
             params={"$top": "5"})
    if r2.status_code != 200:
        err(f"Failed: {r2.status_code}")
        return False

    commits = r2.json().get("value", [])
    ok(f"Fetched {len(commits)} recent commit(s) from '{repo_name}'")
    for c in commits:
        sha    = c["commitId"][:7]
        msg    = c["comment"].split("\n")[0][:60]
        author = c["author"]["name"]
        date   = ago(c["author"]["date"])
        info(f"  [{sha}] {msg}")
        info(f"           by {author} · {date}")
    return True


def test_pull_requests():
    section("5. Pull requests")
    r = get(f"{BASE}/{PROJECT}/_apis/git/pullrequests",
            params={"searchCriteria.status": "active", "$top": "5"})
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:120]}")
        return False

    prs = r.json().get("value", [])
    ok(f"Active PRs: {len(prs)}")
    for pr in prs:
        info(f"  #{pr['pullRequestId']} {pr['title'][:55]}")
        info(f"           by {pr['createdBy']['displayName']} · {ago(pr['creationDate'])}")

    # Also get completed
    r2 = get(f"{BASE}/{PROJECT}/_apis/git/pullrequests",
             params={"searchCriteria.status": "completed", "$top": "3"})
    if r2.status_code == 200:
        completed = r2.json().get("value", [])
        ok(f"Recently completed PRs: {len(completed)}")

    if not prs:
        info("  No active PRs right now")
    return True


def test_pipelines():
    section("6. Pipelines (build definitions)")
    r = get(f"{BASE}/{PROJECT}/_apis/build/definitions",
            params={"$top": "10"})
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:120]}")
        return False

    pipelines = r.json().get("value", [])
    ok(f"Found {len(pipelines)} pipeline(s)")
    for p in pipelines:
        info(f"  • [{p['id']}] {p['name']}")

    if not pipelines:
        info("  No pipelines defined yet — that's okay")
        return True

    # Latest runs for first pipeline
    first_id = pipelines[0]["id"]
    r2 = get(f"{BASE}/{PROJECT}/_apis/build/builds",
             params={"definitions": str(first_id), "$top": "3"})
    if r2.status_code == 200:
        builds = r2.json().get("value", [])
        if builds:
            info(f"\n  Latest runs for '{pipelines[0]['name']}':")
            for b in builds:
                status     = b.get("status", "?")
                result     = b.get("result", "in progress")
                branch     = b.get("sourceBranch", "?").replace("refs/heads/", "")
                queued     = ago(b.get("queueTime"))
                info(f"  Build #{b['buildNumber']}  {status}/{result}  branch:{branch}  {queued}")
    return True


def test_work_items():
    section("7. Work items (Azure Boards)")
    # Use WIQL to get recent work items
    wiql = {
        "query": f"""
            SELECT [System.Id], [System.Title], [System.State],
                   [System.WorkItemType], [System.AssignedTo]
            FROM WorkItems
            WHERE [System.TeamProject] = '{PROJECT}'
            AND [System.State] <> 'Closed'
            ORDER BY [System.ChangedDate] DESC
        """
    }
    r = post(f"{BASE}/{PROJECT}/_apis/wit/wiql",
             body=wiql,
             params={"$top": "10", "api-version": "7.1"})

    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:120]}")
        return False

    items = r.json().get("workItems", [])
    ok(f"Found {len(items)} active work item(s)")

    if not items:
        info("  No open work items — board may be empty")
        return True

    # Fetch details for up to 5
    ids = ",".join(str(i["id"]) for i in items[:5])
    r2  = get(f"{BASE}/{PROJECT}/_apis/wit/workitems",
              params={"ids": ids,
                      "fields": "System.Id,System.Title,System.State,System.WorkItemType,System.AssignedTo"})
    if r2.status_code == 200:
        for wi in r2.json().get("value", []):
            f      = wi["fields"]
            wtype  = f.get("System.WorkItemType", "?")
            title  = f.get("System.Title", "?")[:55]
            state  = f.get("System.State", "?")
            assignee = f.get("System.AssignedTo", {})
            name   = assignee.get("displayName", "unassigned") if isinstance(assignee, dict) else "unassigned"
            info(f"  [{wtype}] #{wi['id']} {title}")
            info(f"           state: {state}  assigned: {name}")
    return True


def test_sprints():
    section("8. Current sprint / iterations")
    r = get(f"{BASE}/{PROJECT}/_apis/work/teamsettings/iterations",
            params={"$timeframe": "current"})
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.text[:100]}")
        return False

    iterations = r.json().get("value", [])
    ok(f"Found {len(iterations)} current iteration(s)")
    for it in iterations:
        attrs = it.get("attributes", {})
        start = attrs.get("startDate", "?")[:10] if attrs.get("startDate") else "not set"
        end   = attrs.get("finishDate", "?")[:10] if attrs.get("finishDate") else "not set"
        info(f"  • {it['name']}  {start} → {end}")

    if not iterations:
        info("  No current sprint found — iterations may not be configured")
    return True


def test_teams():
    section("9. Teams in project")
    r = get(f"{BASE}/_apis/projects/{PROJECT}/teams")
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    teams = r.json().get("value", [])
    ok(f"Found {len(teams)} team(s)")
    for t in teams:
        info(f"  • {t['name']}  — {t.get('description','no description')[:50]}")
    return True


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    print("\n" + "═"*57)
    print("  Azure DevOps Connection Test")
    print(f"  Time : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═"*57)

    test_config()  # exits if config missing

    results = {}
    tests = [
        ("auth",         test_auth),
        ("projects",     test_projects),
        ("repos",        test_repos),
        ("commits",      test_commits),
        ("pull_requests",test_pull_requests),
        ("pipelines",    test_pipelines),
        ("work_items",   test_work_items),
        ("sprints",      test_sprints),
        ("teams",        test_teams),
    ]

    for name, fn in tests:
        try:
            results[name] = fn()
        except Exception as e:
            err(f"Unexpected error in {name}: {e}")
            results[name] = False

    section("SUMMARY")
    passed = sum(1 for v in results.values() if v)
    total  = len(results)

    for name, p in results.items():
        status = "✓ PASS" if p else "✗ FAIL"
        print(f"  {status}  {name}")

    print(f"\n  {passed}/{total} tests passed")

    if passed == total:
        print("\n  Azure DevOps is fully connected.")
        print("  Ready to move on to Docker / ACR.\n")
    else:
        failed = [k for k, v in results.items() if not v]
        print(f"\n  Fix these before moving on: {', '.join(failed)}\n")


if __name__ == "__main__":
    main()