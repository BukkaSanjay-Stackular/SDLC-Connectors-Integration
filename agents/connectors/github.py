"""
GitHub API connector — thin wrapper around REST API calls to api.github.com.
This module handles authentication, error handling, and returns structured data for agents to consume.

No business logic here — only API calls and error handling.
"""

import os
import requests
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class GitHubConnector:
    """
    Connects to GitHub API (api.github.com) and fetches repository data.
    
    Authentication: Uses Bearer token from GITHUB_TOKEN env var.
    Base URL: https://api.github.com
    Rate limit: 5000 requests/hour (authenticated)
    """
    
    def __init__(self):
        """Initialize GitHub connector with auth token."""
        self.token = os.getenv("GITHUB_TOKEN")
        if not self.token:
            raise ValueError("GITHUB_TOKEN environment variable not set")
        
        self.base_url = "https://api.github.com"
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        self.timeout = 10
    
    def _handle_error(self, response: requests.Response, context: str) -> Dict[str, Any]:
        """
        Handle API errors gracefully.
        
        Args:
            response: The response object from requests
            context: Description of what we were trying to do (for error messages)
        
        Returns:
            Dictionary with error information
        """
        try:
            if response.status_code == 401:
                return {"error": "Authentication failed — invalid GitHub token"}
            elif response.status_code == 404:
                return {"error": f"Not found — {context}"}
            elif response.status_code == 403:
                return {"error": "Access denied or rate limited"}
            else:
                error_data = response.json()
                message = error_data.get("message", "Unknown error")
                return {"error": f"GitHub API error: {message}"}
        except Exception:
            return {"error": f"Failed to {context} — HTTP {response.status_code}"}
    
    def get_repository(self, owner: str, repo: str) -> Dict[str, Any]:
        """
        Fetch basic repository information.
        
        Args:
            owner: Repository owner (username or org)
            repo: Repository name
        
        Returns:
            Dictionary with repo data (name, description, stars, forks, language, etc.)
            or error dict if request fails
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}"
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch repository {owner}/{repo}")
            
            data = response.json()
            return {
                "name": data.get("name"),
                "full_name": data.get("full_name"),
                "description": data.get("description"),
                "url": data.get("html_url"),
                "stars": data.get("stargazers_count"),
                "forks": data.get("forks_count"),
                "language": data.get("language"),
                "created_at": data.get("created_at"),
                "updated_at": data.get("updated_at"),
                "is_private": data.get("private"),
                "default_branch": data.get("default_branch"),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out — GitHub API may be slow"}
        except requests.exceptions.ConnectionError:
            return {"error": "Cannot connect to GitHub — check your network"}
        except Exception as e:
            return {"error": f"Unexpected error fetching repository: {str(e)}"}
    
    def get_branches(self, owner: str, repo: str, per_page: int = 100) -> Dict[str, Any]:
        """
        Fetch all branches in the repository.
        
        Args:
            owner: Repository owner
            repo: Repository name
            per_page: Pagination size (max 100)
        
        Returns:
            Dictionary with branches list or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/branches"
            response = requests.get(
                url,
                headers=self.headers,
                params={"per_page": per_page},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch branches")
            
            branches = response.json()
            return {
                "branches": [
                    {
                        "name": b.get("name"),
                        "commit_sha": b.get("commit", {}).get("sha"),
                        "protected": b.get("protected"),
                    }
                    for b in branches
                ],
                "count": len(branches),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching branches"}
        except Exception as e:
            return {"error": f"Unexpected error fetching branches: {str(e)}"}
    
    def get_commits(
        self,
        owner: str,
        repo: str,
        branch: str = "main",
        since: Optional[str] = None,
        per_page: int = 100,
    ) -> Dict[str, Any]:
        """
        Fetch commits from a specific branch.
        
        Args:
            owner: Repository owner
            repo: Repository name
            branch: Branch name (default: main)
            since: ISO 8601 date string to filter commits after this date (e.g., "2024-01-01T00:00:00Z")
            per_page: Pagination size (max 100)
        
        Returns:
            Dictionary with commits list or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/commits"
            params = {"sha": branch, "per_page": per_page}
            if since:
                params["since"] = since
            
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch commits from {branch}")
            
            commits = response.json()
            return {
                "commits": [
                    {
                        "sha": c.get("sha"),
                        "message": c.get("commit", {}).get("message"),
                        "author": c.get("commit", {}).get("author", {}).get("name"),
                        "date": c.get("commit", {}).get("author", {}).get("date"),
                        "url": c.get("html_url"),
                    }
                    for c in commits
                ],
                "count": len(commits),
                "branch": branch,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching commits"}
        except Exception as e:
            return {"error": f"Unexpected error fetching commits: {str(e)}"}
    
    def get_pull_requests(
        self,
        owner: str,
        repo: str,
        state: str = "open",
        per_page: int = 30,
    ) -> Dict[str, Any]:
        """
        Fetch pull requests (open, closed, or all).
        
        Args:
            owner: Repository owner
            repo: Repository name
            state: "open", "closed", or "all" (default: open)
            per_page: Pagination size
        
        Returns:
            Dictionary with PRs list or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/pulls"
            response = requests.get(
                url,
                headers=self.headers,
                params={"state": state, "per_page": per_page},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch {state} pull requests")
            
            prs = response.json()
            return {
                "pull_requests": [
                    {
                        "number": pr.get("number"),
                        "title": pr.get("title"),
                        "state": pr.get("state"),
                        "author": pr.get("user", {}).get("login"),
                        "created_at": pr.get("created_at"),
                        "updated_at": pr.get("updated_at"),
                        "branch": pr.get("head", {}).get("ref"),
                        "target_branch": pr.get("base", {}).get("ref"),
                        "url": pr.get("html_url"),
                        "additions": pr.get("additions"),
                        "deletions": pr.get("deletions"),
                        "changed_files": pr.get("changed_files"),
                        "draft": pr.get("draft"),
                        "mergeable": pr.get("mergeable"),
                    }
                    for pr in prs
                ],
                "count": len(prs),
                "state": state,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching pull requests"}
        except Exception as e:
            return {"error": f"Unexpected error fetching pull requests: {str(e)}"}
    
    def get_issues(
        self,
        owner: str,
        repo: str,
        state: str = "open",
        per_page: int = 30,
    ) -> Dict[str, Any]:
        """
        Fetch issues (open, closed, or all).
        
        Args:
            owner: Repository owner
            repo: Repository name
            state: "open", "closed", or "all" (default: open)
            per_page: Pagination size
        
        Returns:
            Dictionary with issues list or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/issues"
            response = requests.get(
                url,
                headers=self.headers,
                params={"state": state, "per_page": per_page},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch {state} issues")
            
            issues = response.json()
            return {
                "issues": [
                    {
                        "number": issue.get("number"),
                        "title": issue.get("title"),
                        "state": issue.get("state"),
                        "author": issue.get("user", {}).get("login"),
                        "created_at": issue.get("created_at"),
                        "updated_at": issue.get("updated_at"),
                        "labels": [l.get("name") for l in issue.get("labels", [])],
                        "url": issue.get("html_url"),
                    }
                    for issue in issues
                ],
                "count": len(issues),
                "state": state,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching issues"}
        except Exception as e:
            return {"error": f"Unexpected error fetching issues: {str(e)}"}
    
    def get_contributors(self, owner: str, repo: str, per_page: int = 100) -> Dict[str, Any]:
        """
        Fetch repository contributors sorted by contributions.
        
        Args:
            owner: Repository owner
            repo: Repository name
            per_page: Pagination size
        
        Returns:
            Dictionary with contributors list or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/contributors"
            response = requests.get(
                url,
                headers=self.headers,
                params={"per_page": per_page},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch contributors")
            
            contributors = response.json()
            return {
                "contributors": [
                    {
                        "username": c.get("login"),
                        "contributions": c.get("contributions"),
                        "profile_url": c.get("html_url"),
                    }
                    for c in contributors
                ],
                "count": len(contributors),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching contributors"}
        except Exception as e:
            return {"error": f"Unexpected error fetching contributors: {str(e)}"}
    
    def get_repo_languages(self, owner: str, repo: str) -> Dict[str, Any]:
        """
        Fetch programming languages used in the repository (with byte counts).
        
        Args:
            owner: Repository owner
            repo: Repository name
        
        Returns:
            Dictionary with languages and byte counts or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/languages"
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch languages")
            
            languages = response.json()
            total_bytes = sum(languages.values())
            
            return {
                "languages": languages,
                "total_bytes": total_bytes,
                "percentages": {
                    lang: round((bytes / total_bytes * 100), 2)
                    for lang, bytes in languages.items()
                },
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching languages"}
        except Exception as e:
            return {"error": f"Unexpected error fetching languages: {str(e)}"}
    
    def get_workflows(self, owner: str, repo: str) -> Dict[str, Any]:
        """
        Fetch GitHub Actions workflows in the repository.
        
        Args:
            owner: Repository owner
            repo: Repository name
        
        Returns:
            Dictionary with workflows list or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/actions/workflows"
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch workflows")
            
            data = response.json()
            workflows = data.get("workflows", [])
            
            return {
                "workflows": [
                    {
                        "id": w.get("id"),
                        "name": w.get("name"),
                        "path": w.get("path"),
                        "state": w.get("state"),
                        "created_at": w.get("created_at"),
                        "updated_at": w.get("updated_at"),
                    }
                    for w in workflows
                ],
                "count": len(workflows),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching workflows"}
        except Exception as e:
            return {"error": f"Unexpected error fetching workflows: {str(e)}"}
    
    def get_file_content(
        self, owner: str, repo: str, path: str, branch: str = "main"
    ) -> Dict[str, Any]:
        """
        Fetch the contents of a file or directory.
        
        Args:
            owner: Repository owner
            repo: Repository name
            path: File or directory path (e.g., "src/main.py" or "docs")
            branch: Branch name (default: main)
        
        Returns:
            Dictionary with file contents or directory listing, or error
        """
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/contents/{path}"
            response = requests.get(
                url,
                headers=self.headers,
                params={"ref": branch},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch file {path}")
            
            data = response.json()
            
            # If it's a file
            if isinstance(data, dict) and data.get("type") == "file":
                return {
                    "type": "file",
                    "name": data.get("name"),
                    "path": data.get("path"),
                    "size": data.get("size"),
                    "url": data.get("html_url"),
                    "download_url": data.get("download_url"),
                }
            
            # If it's a directory
            elif isinstance(data, list):
                return {
                    "type": "directory",
                    "path": path,
                    "contents": [
                        {
                            "name": item.get("name"),
                            "type": item.get("type"),
                            "path": item.get("path"),
                            "url": item.get("html_url"),
                        }
                        for item in data
                    ],
                    "count": len(data),
                }
            
            return {"error": "Unexpected response format from GitHub"}
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching file"}
        except Exception as e:
            return {"error": f"Unexpected error fetching file: {str(e)}"}


if __name__ == "__main__":
    """
    Test block — run locally to verify GitHub connector works.
    
    Usage: python connectors/github.py
    """
    print("=" * 60)
    print("Testing GitHub Connector")
    print("=" * 60)
    
    try:
        connector = GitHubConnector()
        owner = "BukkaSanjay-Stackular"
        repo = "SDLC-Agentic-Workflow"
        
        print(f"\n1. Fetching repository info: {owner}/{repo}")
        repo_info = connector.get_repository(owner, repo)
        if "error" not in repo_info:
            print(f"   ✓ Name: {repo_info.get('name')}")
            print(f"   ✓ Language: {repo_info.get('language')}")
            print(f"   ✓ Stars: {repo_info.get('stars')}")
        else:
            print(f"   ✗ Error: {repo_info.get('error')}")
        
        print(f"\n2. Fetching branches")
        branches = connector.get_branches(owner, repo)
        if "error" not in branches:
            print(f"   ✓ Found {branches.get('count')} branches")
            for b in branches.get("branches", [])[:3]:
                print(f"     - {b.get('name')}")
        else:
            print(f"   ✗ Error: {branches.get('error')}")
        
        print(f"\n3. Fetching open pull requests")
        prs = connector.get_pull_requests(owner, repo, state="open")
        if "error" not in prs:
            print(f"   ✓ Found {prs.get('count')} open PRs")
            for pr in prs.get("pull_requests", [])[:3]:
                print(f"     - #{pr.get('number')}: {pr.get('title')}")
        else:
            print(f"   ✗ Error: {prs.get('error')}")
        
        print(f"\n4. Fetching languages")
        languages = connector.get_repo_languages(owner, repo)
        if "error" not in languages:
            print(f"   ✓ Found languages:")
            for lang, pct in list(languages.get("percentages", {}).items())[:5]:
                print(f"     - {lang}: {pct}%")
        else:
            print(f"   ✗ Error: {languages.get('error')}")
        
        print(f"\n5. Fetching contributors")
        contributors = connector.get_contributors(owner, repo)
        if "error" not in contributors:
            print(f"   ✓ Found {contributors.get('count')} contributors")
            for c in contributors.get("contributors", [])[:3]:
                print(f"     - {c.get('username')}: {c.get('contributions')} commits")
        else:
            print(f"   ✗ Error: {contributors.get('error')}")
        
        print(f"\n6. Fetching commits from main branch (last 7 days)")
        since_date = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        commits = connector.get_commits(owner, repo, branch="main", since=since_date)
        if "error" not in commits:
            print(f"   ✓ Found {commits.get('count')} commits in last 7 days")
            for c in commits.get("commits", [])[:3]:
                print(f"     - {c.get('sha')[:7]}: {c.get('message').split(chr(10))[0]}")
        else:
            print(f"   ✗ Error: {commits.get('error')}")
        
        print("\n" + "=" * 60)
        print("GitHub Connector Tests Complete")
        print("=" * 60)
        
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
