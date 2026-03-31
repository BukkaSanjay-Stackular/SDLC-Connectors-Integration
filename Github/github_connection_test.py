import os
import json
import sys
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
    print("WARNING: 'python-dotenv' not installed. Run: pip install python-dotenv")
    print("         Falling back to system environment variables.\n")

# ─────────────────────────────────────────────
# CONFIG — change REPO if needed
# ─────────────────────────────────────────────
TOKEN = os.getenv("GITHUB_TOKEN")
REPO  = "BukkaSanjay-Stackular/SDLC-Agentic-Workflow"

BASE_URL = "https://api.github.com"

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def headers():
    h = {"Accept": "application/vnd.github.v3+json"}
    if TOKEN:
        h["Authorization"] = f"token {TOKEN}"
    return h


def get(path, params=None):
    url = f"{BASE_URL}{path}"
    resp = requests.get(url, headers=headers(), params=params, timeout=10)
    return resp


def section(title):
    print(f"\n{'─'*55}")
    print(f"  {title}")
    print(f"{'─'*55}")


def ok(msg):   print(f"  ✓  {msg}")
def warn(msg): print(f"  ⚠  {msg}")
def err(msg):  print(f"  ✗  {msg}")
def info(msg): print(f"     {msg}")


def ago(iso):
    if not iso:
        return "unknown"
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    diff = datetime.now(dt.tzinfo) - dt
    days = diff.days
    if days == 0:
        hours = diff.seconds // 3600
        return f"{hours}h ago" if hours else "just now"
    return f"{days}d ago"


# ─────────────────────────────────────────────
# TESTS
# ─────────────────────────────────────────────

def test_auth():
    section("1. Authentication")
    if not TOKEN:
        warn("No GITHUB_TOKEN found in .env — running unauthenticated (60 req/hr limit)")
        return True

    r = get("/user")
    if r.status_code == 200:
        u = r.json()
        ok(f"Authenticated as: {u.get('login')} ({u.get('name', 'no name')})")
        ok(f"Account type: {u.get('type')}")
        info(f"Rate limit remaining: {r.headers.get('X-RateLimit-Remaining', '?')}/5000")
        return True
    else:
        err(f"Auth failed: {r.status_code} — {r.json().get('message')}")
        return False


def test_repo():
    section("2. Repository info")
    r = get(f"/repos/{REPO}")
    if r.status_code == 404:
        err(f"Repo not found: {REPO}")
        err("Check that your token has access to this repo")
        return False
    if r.status_code != 200:
        err(f"Failed: {r.status_code} — {r.json().get('message')}")
        return False

    d = r.json()
    ok(f"Repo: {d['full_name']}")
    info(f"Description : {d.get('description') or 'none'}")
    info(f"Default branch: {d['default_branch']}")
    info(f"Visibility  : {'Private' if d['private'] else 'Public'}")
    info(f"Stars       : {d['stargazers_count']}")
    info(f"Language    : {d.get('language') or 'not set'}")
    info(f"Last push   : {ago(d.get('pushed_at'))}")
    info(f"Open issues : {d['open_issues_count']}")
    return True


def test_branches():
    section("3. Branches")
    r = get(f"/repos/{REPO}/branches", params={"per_page": 10})
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    branches = r.json()
    ok(f"Found {len(branches)} branch(es)")
    for b in branches:
        protected = " [protected]" if b.get("protected") else ""
        info(f"  • {b['name']}{protected}")
    return True


def test_commits():
    section("4. Recent commits")
    r = get(f"/repos/{REPO}/commits", params={"per_page": 5})
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    commits = r.json()
    ok(f"Fetched {len(commits)} recent commit(s)")
    for c in commits:
        sha   = c["sha"][:7]
        msg   = c["commit"]["message"].split("\n")[0][:60]
        author = c["commit"]["author"]["name"]
        date   = ago(c["commit"]["author"]["date"])
        info(f"  [{sha}] {msg}")
        info(f"           by {author} · {date}")
    return True


def test_pull_requests():
    section("5. Pull requests")
    # Open PRs
    r_open = get(f"/repos/{REPO}/pulls", params={"state": "open", "per_page": 5})
    # Merged/closed PRs
    r_closed = get(f"/repos/{REPO}/pulls", params={"state": "closed", "per_page": 5})

    if r_open.status_code != 200:
        err(f"Failed: {r_open.status_code}")
        return False

    open_prs   = r_open.json()
    closed_prs = r_closed.json() if r_closed.status_code == 200 else []
    merged_prs = [p for p in closed_prs if p.get("merged_at")]

    ok(f"Open PRs   : {len(open_prs)}")
    ok(f"Merged PRs : {len(merged_prs)} (of last {len(closed_prs)} closed)")

    for pr in open_prs[:3]:
        info(f"  #{pr['number']} {pr['title'][:55]}")
        info(f"           by {pr['user']['login']} · opened {ago(pr['created_at'])}")

    if not open_prs:
        info("  No open PRs right now")
    return True


def test_issues():
    section("6. Issues")
    r = get(f"/repos/{REPO}/issues", params={"state": "open", "per_page": 5})
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    # GitHub issues endpoint includes PRs — filter them out
    issues = [i for i in r.json() if "pull_request" not in i]
    ok(f"Open issues: {len(issues)}")
    for i in issues[:3]:
        labels = ", ".join(l["name"] for l in i.get("labels", []))
        info(f"  #{i['number']} {i['title'][:55]}")
        if labels:
            info(f"           labels: {labels}")
    if not issues:
        info("  No open issues right now")
    return True


def test_file_tree():
    section("7. File tree (root)")
    r = get(f"/repos/{REPO}/contents/")
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    items = r.json()
    ok(f"Root contains {len(items)} item(s)")
    for item in items[:15]:
        icon = "📁" if item["type"] == "dir" else "📄"
        info(f"  {icon} {item['name']}")
    if len(items) > 15:
        info(f"  ... and {len(items)-15} more")
    return True


def test_languages():
    section("8. Languages")
    r = get(f"/repos/{REPO}/languages")
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    langs = r.json()
    if not langs:
        info("  No language data yet (repo may be empty)")
        return True

    total = sum(langs.values())
    ok(f"Detected {len(langs)} language(s)")
    for lang, bytes_ in sorted(langs.items(), key=lambda x: -x[1]):
        pct = round(bytes_ / total * 100, 1)
        bar = "█" * int(pct / 5)
        info(f"  {lang:<20} {bar:<20} {pct}%")
    return True


def test_workflows():
    section("9. GitHub Actions workflows")
    r = get(f"/repos/{REPO}/actions/workflows")
    if r.status_code == 404:
        info("  No workflows found (Actions may not be set up yet)")
        return True
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    data = r.json()
    workflows = data.get("workflows", [])
    ok(f"Found {len(workflows)} workflow(s)")
    for wf in workflows:
        info(f"  • {wf['name']} — state: {wf['state']}")

    # Latest run for each workflow
    if workflows:
        info("\n  Latest runs:")
        for wf in workflows[:3]:
            r2 = get(f"/repos/{REPO}/actions/workflows/{wf['id']}/runs",
                     params={"per_page": 1})
            if r2.status_code == 200:
                runs = r2.json().get("workflow_runs", [])
                if runs:
                    run = runs[0]
                    status     = run["status"]
                    conclusion = run.get("conclusion") or "in progress"
                    info(f"  [{wf['name']}] {status} / {conclusion} · {ago(run['updated_at'])}")
    return True


def test_contributors():
    section("10. Contributors")
    r = get(f"/repos/{REPO}/contributors", params={"per_page": 5})
    if r.status_code != 200:
        err(f"Failed: {r.status_code}")
        return False

    contribs = r.json()
    ok(f"Top {len(contribs)} contributor(s)")
    for c in contribs:
        info(f"  {c['login']:<25} {c['contributions']} commits")
    return True


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    print("\n" + "═"*55)
    print("  GitHub Connection Test")
    print(f"  Repo : {REPO}")
    print(f"  Time : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═"*55)

    results = {}
    tests = [
        ("auth",         test_auth),
        ("repo",         test_repo),
        ("branches",     test_branches),
        ("commits",      test_commits),
        ("pull_requests",test_pull_requests),
        ("issues",       test_issues),
        ("file_tree",    test_file_tree),
        ("languages",    test_languages),
        ("workflows",    test_workflows),
        ("contributors", test_contributors),
    ]

    for name, fn in tests:
        try:
            results[name] = fn()
        except Exception as e:
            err(f"Unexpected error in {name}: {e}")
            results[name] = False

    # ── Summary ──────────────────────────────
    section("SUMMARY")
    passed = sum(1 for v in results.values() if v)
    total  = len(results)

    for name, passed_ in results.items():
        status = "✓ PASS" if passed_ else "✗ FAIL"
        print(f"  {status}  {name}")

    print(f"\n  {passed}/{total} tests passed")

    if passed == total:
        print("\n  GitHub connection is fully working.")
        print("  Ready to move on to Azure DevOps.\n")
    else:
        failed = [k for k, v in results.items() if not v]
        print(f"\n  Fix these before moving on: {', '.join(failed)}\n")


if __name__ == "__main__":
    main()