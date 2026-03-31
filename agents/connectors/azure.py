"""
Azure DevOps API connector — thin wrapper around REST API calls to dev.azure.com.
This module handles authentication, error handling, and returns structured data for agents to consume.

Authentication: Uses Personal Access Token (PAT) with Basic auth (base64 encoded).
Base URL: https://dev.azure.com/{org}
No business logic here — only API calls and error handling.
"""

import os
import requests
import base64
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class AzureDevOpsConnector:
    """
    Connects to Azure DevOps API (dev.azure.com) and fetches project/repo data.
    
    Authentication: Uses Basic auth with PAT from AZURE_DEVOPS_TOKEN env var.
    Base URL: https://dev.azure.com/{org}
    Rate limit: No strict limit, but generally 1800 requests per minute per user
    """
    
    def __init__(self, org: Optional[str] = None, project: Optional[str] = None):
        """
        Initialize Azure DevOps connector with auth token and org/project.
        
        Args:
            org: Organization name (defaults to AZURE_DEVOPS_ORG env var)
            project: Project name (defaults to AZURE_DEVOPS_PROJECT env var)
        """
        self.token = os.getenv("AZURE_DEVOPS_TOKEN")
        if not self.token:
            raise ValueError("AZURE_DEVOPS_TOKEN environment variable not set")
        
        self.org = org or os.getenv("AZURE_DEVOPS_ORG")
        self.project = project or os.getenv("AZURE_DEVOPS_PROJECT")
        
        if not self.org:
            raise ValueError("AZURE_DEVOPS_ORG environment variable not set")
        if not self.project:
            raise ValueError("AZURE_DEVOPS_PROJECT environment variable not set")
        
        self.base_url = f"https://dev.azure.com/{self.org}"
        
        # Create Basic auth header (PAT is username, empty password)
        auth_string = base64.b64encode(f":{self.token}".encode()).decode()
        self.headers = {
            "Authorization": f"Basic {auth_string}",
            "Content-Type": "application/json",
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
                return {"error": "Authentication failed — invalid Azure DevOps token"}
            elif response.status_code == 404:
                return {"error": f"Not found — {context}"}
            elif response.status_code == 403:
                return {"error": "Access denied — check permissions"}
            else:
                error_data = response.json()
                message = error_data.get("message", "Unknown error")
                return {"error": f"Azure DevOps API error: {message}"}
        except Exception:
            return {"error": f"Failed to {context} — HTTP {response.status_code}"}
    
    def get_projects(self) -> Dict[str, Any]:
        """
        Fetch all projects in the organization.
        
        Returns:
            Dictionary with projects list or error
        """
        try:
            url = f"{self.base_url}/_apis/projects"
            response = requests.get(
                url,
                headers=self.headers,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch projects")
            
            data = response.json()
            projects = data.get("value", [])
            
            return {
                "projects": [
                    {
                        "id": p.get("id"),
                        "name": p.get("name"),
                        "description": p.get("description"),
                        "state": p.get("state"),
                        "url": p.get("url"),
                    }
                    for p in projects
                ],
                "count": len(projects),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching projects"}
        except Exception as e:
            return {"error": f"Unexpected error fetching projects: {str(e)}"}
    
    def get_project(self, project_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch a specific project details.
        
        Args:
            project_name: Project name (defaults to configured project)
        
        Returns:
            Dictionary with project data or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/_apis/projects/{proj}"
            response = requests.get(
                url,
                headers=self.headers,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch project {proj}")
            
            p = response.json()
            return {
                "id": p.get("id"),
                "name": p.get("name"),
                "description": p.get("description"),
                "state": p.get("state"),
                "url": p.get("url"),
                "visibility": p.get("visibility"),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching project"}
        except Exception as e:
            return {"error": f"Unexpected error fetching project: {str(e)}"}
    
    def get_repositories(self, project_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch all repositories in a project.
        
        Args:
            project_name: Project name (defaults to configured project)
        
        Returns:
            Dictionary with repositories list or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/{proj}/_apis/git/repositories"
            response = requests.get(
                url,
                headers=self.headers,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch repositories")
            
            data = response.json()
            repos = data.get("value", [])
            
            return {
                "repositories": [
                    {
                        "id": r.get("id"),
                        "name": r.get("name"),
                        "url": r.get("url"),
                        "ssh_url": r.get("sshUrl"),
                        "http_url": r.get("webUrl"),
                        "default_branch": r.get("defaultBranch"),
                        "size": r.get("size"),
                    }
                    for r in repos
                ],
                "count": len(repos),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching repositories"}
        except Exception as e:
            return {"error": f"Unexpected error fetching repositories: {str(e)}"}
    
    def get_pull_requests(
        self,
        repo_name: str,
        state: str = "active",
        project_name: Optional[str] = None,
        per_page: int = 100,
    ) -> Dict[str, Any]:
        """
        Fetch pull requests in a repository.
        
        Args:
            repo_name: Repository name or ID
            state: "active", "all", "completed", "abandoned" (default: active)
            project_name: Project name (defaults to configured project)
            per_page: Pagination size
        
        Returns:
            Dictionary with PRs list or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/{proj}/_apis/git/repositories/{repo_name}/pullrequests"
            
            status_map = {
                "active": "active",
                "completed": "completed",
                "abandoned": "abandoned",
                "all": None,  # All statuses
            }
            
            params = {"api-version": "7.1", "$top": per_page}
            if status_map.get(state):
                params["searchCriteria.status"] = status_map[state]
            
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch PRs from {repo_name}")
            
            data = response.json()
            prs = data.get("value", [])
            
            return {
                "pull_requests": [
                    {
                        "id": pr.get("pullRequestId"),
                        "title": pr.get("title"),
                        "state": pr.get("status"),
                        "author": pr.get("createdBy", {}).get("displayName"),
                        "created_at": pr.get("creationDate"),
                        "updated_at": pr.get("closedDate"),
                        "source_branch": pr.get("sourceRefName"),
                        "target_branch": pr.get("targetRefName"),
                        "url": pr.get("url"),
                        "commit_count": len(pr.get("commits", [])) if pr.get("commits") else 0,
                    }
                    for pr in prs
                ],
                "count": len(prs),
                "state": state,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching PRs"}
        except Exception as e:
            return {"error": f"Unexpected error fetching PRs: {str(e)}"}
    
    def get_commits(
        self,
        repo_name: str,
        branch: str = "main",
        project_name: Optional[str] = None,
        since: Optional[str] = None,
        per_page: int = 100,
    ) -> Dict[str, Any]:
        """
        Fetch commits from a repository branch.
        
        Args:
            repo_name: Repository name or ID
            branch: Branch name (default: main)
            project_name: Project name (defaults to configured project)
            since: ISO 8601 date string to filter commits after this date
            per_page: Pagination size
        
        Returns:
            Dictionary with commits list or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/{proj}/_apis/git/repositories/{repo_name}/commits"
            
            params = {
                "api-version": "7.1",
                "$top": per_page,
                "searchCriteria.itemVersion.version": branch,
            }
            if since:
                params["searchCriteria.fromDate"] = since
            
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch commits from {branch}")
            
            data = response.json()
            commits = data.get("value", [])
            
            return {
                "commits": [
                    {
                        "commit_id": c.get("commitId"),
                        "message": c.get("comment"),
                        "author": c.get("author", {}).get("name"),
                        "author_email": c.get("author", {}).get("email"),
                        "date": c.get("author", {}).get("date"),
                        "url": c.get("url"),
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
    
    def get_work_items(
        self,
        wiql_query: Optional[str] = None,
        project_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Fetch work items using Work Item Query Language (WIQL).
        
        Args:
            wiql_query: Custom WIQL query (if None, fetches all items in current sprint)
            project_name: Project name (defaults to configured project)
        
        Returns:
            Dictionary with work items list or error
        """
        try:
            proj = project_name or self.project
            
            # Default: get work items in current iteration
            if not wiql_query:
                wiql_query = f"""
                    SELECT [System.Id], [System.Title], [System.State], [System.WorkItemType]
                    FROM WorkItems
                    WHERE [System.TeamProject] = '{proj}'
                    AND [System.IterationPath] UNDER @CurrentIteration
                    ORDER BY [System.CreatedDate] DESC
                """
            
            url = f"{self.base_url}/{proj}/_apis/wit/wiql"
            payload = {"query": wiql_query}
            
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch work items")
            
            data = response.json()
            work_items = data.get("workItems", [])
            
            return {
                "work_items": [
                    {
                        "id": wi.get("id"),
                        "url": wi.get("url"),
                    }
                    for wi in work_items
                ],
                "count": len(work_items),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching work items"}
        except Exception as e:
            return {"error": f"Unexpected error fetching work items: {str(e)}"}
    
    def get_work_item_details(
        self,
        work_item_id: int,
        project_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Fetch detailed information about a specific work item.
        
        Args:
            work_item_id: Work item ID
            project_name: Project name (defaults to configured project)
        
        Returns:
            Dictionary with work item details or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/{proj}/_apis/wit/workitems/{work_item_id}"
            
            response = requests.get(
                url,
                headers=self.headers,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch work item {work_item_id}")
            
            wi = response.json()
            fields = wi.get("fields", {})
            
            return {
                "id": wi.get("id"),
                "type": fields.get("System.WorkItemType"),
                "title": fields.get("System.Title"),
                "state": fields.get("System.State"),
                "assigned_to": fields.get("System.AssignedTo", {}).get("displayName"),
                "created_date": fields.get("System.CreatedDate"),
                "changed_date": fields.get("System.ChangedDate"),
                "iteration": fields.get("System.IterationPath"),
                "area": fields.get("System.AreaPath"),
                "description": fields.get("System.Description"),
                "priority": fields.get("Microsoft.VSTS.Common.Priority"),
                "severity": fields.get("Microsoft.VSTS.Common.Severity"),
                "url": wi.get("url"),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching work item"}
        except Exception as e:
            return {"error": f"Unexpected error fetching work item: {str(e)}"}
    
    def get_iterations(self, project_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch all iterations (sprints) in a project.
        
        Args:
            project_name: Project name (defaults to configured project)
        
        Returns:
            Dictionary with iterations list or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/{proj}/_apis/work/teamsettings/iterations"
            
            response = requests.get(
                url,
                headers=self.headers,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch iterations")
            
            data = response.json()
            iterations = data.get("value", [])
            
            return {
                "iterations": [
                    {
                        "id": it.get("id"),
                        "name": it.get("name"),
                        "path": it.get("path"),
                        "start_date": it.get("attributes", {}).get("startDate"),
                        "end_date": it.get("attributes", {}).get("finishDate"),
                    }
                    for it in iterations
                ],
                "count": len(iterations),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching iterations"}
        except Exception as e:
            return {"error": f"Unexpected error fetching iterations: {str(e)}"}
    
    def get_builds(
        self,
        repo_name: str,
        project_name: Optional[str] = None,
        per_page: int = 50,
    ) -> Dict[str, Any]:
        """
        Fetch build definitions and recent builds.
        
        Args:
            repo_name: Repository name
            project_name: Project name (defaults to configured project)
            per_page: Pagination size
        
        Returns:
            Dictionary with builds list or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/{proj}/_apis/build/builds"
            
            response = requests.get(
                url,
                headers=self.headers,
                params={
                    "api-version": "7.1",
                    "$top": per_page,
                    "repositoryName": repo_name,
                    "repositoryType": "TfsGit",
                },
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch builds")
            
            data = response.json()
            builds = data.get("value", [])
            
            return {
                "builds": [
                    {
                        "id": b.get("id"),
                        "number": b.get("buildNumber"),
                        "status": b.get("status"),
                        "result": b.get("result"),
                        "branch": b.get("sourceBranch"),
                        "started": b.get("startTime"),
                        "finished": b.get("finishTime"),
                        "reason": b.get("reason"),
                        "url": b.get("url"),
                    }
                    for b in builds
                ],
                "count": len(builds),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching builds"}
        except Exception as e:
            return {"error": f"Unexpected error fetching builds: {str(e)}"}
    
    def get_teams(self, project_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch all teams in a project.
        
        Args:
            project_name: Project name (defaults to configured project)
        
        Returns:
            Dictionary with teams list or error
        """
        try:
            proj = project_name or self.project
            url = f"{self.base_url}/_apis/projects/{proj}/teams"
            
            response = requests.get(
                url,
                headers=self.headers,
                params={"api-version": "7.1"},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch teams")
            
            data = response.json()
            teams = data.get("value", [])
            
            return {
                "teams": [
                    {
                        "id": t.get("id"),
                        "name": t.get("name"),
                        "description": t.get("description"),
                        "url": t.get("url"),
                    }
                    for t in teams
                ],
                "count": len(teams),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching teams"}
        except Exception as e:
            return {"error": f"Unexpected error fetching teams: {str(e)}"}


if __name__ == "__main__":
    """
    Test block — run locally to verify Azure DevOps connector works.
    
    Usage: python connectors/azure.py
    """
    print("=" * 60)
    print("Testing Azure DevOps Connector")
    print("=" * 60)
    
    try:
        connector = AzureDevOpsConnector()
        
        print(f"\n1. Fetching projects in org: {connector.org}")
        projects = connector.get_projects()
        if "error" not in projects:
            print(f"   ✓ Found {projects.get('count')} projects")
            for p in projects.get("projects", [])[:3]:
                print(f"     - {p.get('name')}: {p.get('state')}")
        else:
            print(f"   ✗ Error: {projects.get('error')}")
        
        print(f"\n2. Fetching project: {connector.project}")
        project = connector.get_project()
        if "error" not in project:
            print(f"   ✓ Name: {project.get('name')}")
            print(f"   ✓ State: {project.get('state')}")
            print(f"   ✓ Visibility: {project.get('visibility')}")
        else:
            print(f"   ✗ Error: {project.get('error')}")
        
        print(f"\n3. Fetching repositories in {connector.project}")
        repos = connector.get_repositories()
        if "error" not in repos:
            print(f"   ✓ Found {repos.get('count')} repositories")
            for r in repos.get("repositories", [])[:3]:
                print(f"     - {r.get('name')} (default: {r.get('default_branch')})")
        else:
            print(f"   ✗ Error: {repos.get('error')}")
        
        # Get first repo name for further tests
        if "error" not in repos and repos.get("count") > 0:
            first_repo = repos.get("repositories", [{}])[0].get("id")
            
            print(f"\n4. Fetching active pull requests")
            prs = connector.get_pull_requests(first_repo, state="active")
            if "error" not in prs:
                print(f"   ✓ Found {prs.get('count')} active PRs")
                for pr in prs.get("pull_requests", [])[:3]:
                    print(f"     - #{pr.get('id')}: {pr.get('title')} ({pr.get('state')})")
            else:
                print(f"   ✗ Error: {prs.get('error')}")
            
            print(f"\n5. Fetching commits from main branch")
            commits = connector.get_commits(first_repo, branch="main")
            if "error" not in commits:
                print(f"   ✓ Found {commits.get('count')} commits")
                for c in commits.get("commits", [])[:3]:
                    print(f"     - {c.get('commit_id')[:7]}: {c.get('message')}")
            else:
                print(f"   ✗ Error: {commits.get('error')}")
        
        print(f"\n6. Fetching work items in current sprint")
        work_items = connector.get_work_items()
        if "error" not in work_items:
            print(f"   ✓ Found {work_items.get('count')} work items")
        else:
            print(f"   ✗ Error: {work_items.get('error')}")
        
        print(f"\n7. Fetching iterations/sprints")
        iterations = connector.get_iterations()
        if "error" not in iterations:
            print(f"   ✓ Found {iterations.get('count')} iterations")
            for it in iterations.get("iterations", [])[:3]:
                print(f"     - {it.get('name')} ({it.get('start_date')} to {it.get('end_date')})")
        else:
            print(f"   ✗ Error: {iterations.get('error')}")
        
        print(f"\n8. Fetching teams")
        teams = connector.get_teams()
        if "error" not in teams:
            print(f"   ✓ Found {teams.get('count')} teams")
            for t in teams.get("teams", [])[:3]:
                print(f"     - {t.get('name')}")
        else:
            print(f"   ✗ Error: {teams.get('error')}")
        
        print("\n" + "=" * 60)
        print("Azure DevOps Connector Tests Complete")
        print("=" * 60)
        
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
