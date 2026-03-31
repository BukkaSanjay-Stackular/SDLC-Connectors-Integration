"""
Azure DevOps specialist agent — fetches Azure DevOps data and uses GPT-4o LLM to analyze it.

This agent:
1. Takes a raw question from the supervisor
2. Uses AzureDevOpsConnector to fetch relevant project data
3. Passes the data to GPT-4o via OpenRouter for analysis
4. Returns structured insights to the graph

No business logic is hardcoded here — GPT-4o decides what insights to extract,
what data is relevant, and how to present it.
"""

import os
import sys
import json
import requests
from typing import Dict, Any, Optional
from datetime import datetime, timedelta, timezone

# Add parent directory to path so we can import connectors
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from connectors.azure import AzureDevOpsConnector


class AzureAgent:
    """
    Azure DevOps specialist agent - analyzes Azure DevOps project data with GPT-4o.
    
    Workflow:
    1. Receives a question from the supervisor
    2. Fetches relevant data from Azure DevOps (projects, work items, sprints, builds)
    3. Passes structured data to GPT-4o for analysis
    4. Returns insights and recommendations
    """
    
    def __init__(
        self,
        org: Optional[str] = None,
        project: Optional[str] = None,
        model: str = "openai/gpt-4o-mini",
    ):
        """
        Initialize the Azure DevOps agent.
        
        Args:
            org: Azure DevOps organization (defaults to env var)
            project: Azure DevOps project (defaults to env var)
            model: GPT model to use via OpenRouter
        """
        self.org = org or os.getenv("AZURE_DEVOPS_ORG")
        self.project = project or os.getenv("AZURE_DEVOPS_PROJECT")
        self.model = model
        
        # Initialize the connector
        try:
            self.connector = AzureDevOpsConnector(org=self.org, project=self.project)
        except ValueError as e:
            raise ValueError(f"Failed to initialize Azure connector: {str(e)}")
        
        # Get OpenRouter API key
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable not set")
        
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        
        print(f"[OK] Azure Agent initialized: {self.org}/{self.project} (using OpenRouter GPT-4o-mini)")
    
    def _fetch_project_overview(self) -> Dict[str, Any]:
        """
        Fetch basic project information.
        
        Returns:
            Dictionary with project overview data
        """
        project = self.connector.get_project()
        if "error" in project:
            return {"error": project.get("error")}
        
        repos = self.connector.get_repositories()
        teams = self.connector.get_teams()
        
        return {
            "project_name": project.get("name"),
            "project_state": project.get("state"),
            "visibility": project.get("visibility"),
            "repositories_count": repos.get("count", 0),
            "teams_count": teams.get("count", 0),
        }
    
    def _fetch_work_items_data(self) -> Dict[str, Any]:
        """
        Fetch work items (issues, bugs, tasks).
        
        Returns:
            Dictionary with work item data
        """
        work_items_response = self.connector.get_work_items()
        
        if "error" in work_items_response:
            return {"error": work_items_response.get("error")}
        
        work_items = work_items_response.get("work_items", [])
        
        # Fetch details for each work item
        work_items_details = []
        for wi in work_items[:20]:  # Limit to first 20 for performance
            detail = self.connector.get_work_item_details(wi.get("id"))
            if "error" not in detail:
                work_items_details.append(detail)
        
        return {
            "work_items": work_items_details,
            "work_items_count": len(work_items_details),
        }
    
    def _fetch_iterations_data(self) -> Dict[str, Any]:
        """
        Fetch iterations (sprints) and sprint information.
        
        Returns:
            Dictionary with iteration data
        """
        iterations = self.connector.get_iterations()
        
        if "error" in iterations:
            return {"error": iterations.get("error")}
        
        return {
            "iterations": iterations.get("iterations", []),
            "iterations_count": iterations.get("count", 0),
        }
    
    def _fetch_repositories_data(self) -> Dict[str, Any]:
        """
        Fetch repository information.
        
        Returns:
            Dictionary with repo data
        """
        repos = self.connector.get_repositories()
        
        if "error" in repos:
            return {"error": repos.get("error")}
        
        repo_details = []
        for repo in repos.get("repositories", []):
            repo_info = {
                "name": repo.get("name"),
                "url": repo.get("url"),
                "default_branch": repo.get("default_branch"),
            }
            repo_details.append(repo_info)
        
        return {
            "repositories": repo_details,
            "repositories_count": repos.get("count", 0),
        }
    
    def _fetch_builds_data(self, repo_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch build information.
        
        Args:
            repo_name: Repository name (optional, uses first repo if not provided)
        
        Returns:
            Dictionary with build data
        """
        repos = self.connector.get_repositories()
        
        if "error" in repos or repos.get("count", 0) == 0:
            return {"builds": [], "builds_count": 0}
        
        # Use provided repo or first available
        target_repo = repo_name or repos.get("repositories", [{}])[0].get("name")
        
        if not target_repo:
            return {"builds": [], "builds_count": 0}
        
        builds = self.connector.get_builds(target_repo)
        
        if "error" in builds:
            return {"error": builds.get("error"), "builds": [], "builds_count": 0}
        
        return {
            "builds": builds.get("builds", []),
            "builds_count": builds.get("count", 0),
            "repository": target_repo,
        }
    
    def analyze_question(self, question: str) -> Dict[str, Any]:
        """
        Analyze a question and fetch relevant Azure DevOps data, then use GPT-4o to synthesize insights.
        
        Args:
            question: User question about the Azure DevOps project
        
        Returns:
            Dictionary with analysis results containing insights and raw data
        """
        print(f"\n[AZURE] Analyzing: {question}")
        
        # Fetch project overview
        print("   Fetching project overview...")
        project_data = self._fetch_project_overview()
        
        # Fetch work items and iterations
        print("   Fetching work items and iterations...")
        work_items = self._fetch_work_items_data()
        iterations = self._fetch_iterations_data()
        
        # Fetch repositories and builds
        print("   Fetching repositories and build status...")
        repos = self._fetch_repositories_data()
        builds = self._fetch_builds_data()
        
        # Combine all fetched data
        all_azure_data = {
            **project_data,
            **work_items,
            **iterations,
            **repos,
            **builds,
        }
        
        # Check for critical errors
        for key, value in all_azure_data.items():
            if isinstance(value, dict) and "error" in value:
                return {
                    "error": f"Failed to fetch Azure data: {value.get('error')}",
                    "raw_data": all_azure_data,
                }
        
        # Pass to GPT-4o for analysis
        print("   Sending to GPT-4o for analysis...")
        analysis = self._analyze_with_gpt(question, all_azure_data)
        
        return {
            "question": question,
            "agent": "azure",
            "analysis": analysis,
            "raw_data": all_azure_data,
        }
    
    def _analyze_with_gpt(self, question: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Use GPT-4o (via OpenRouter) to analyze Azure DevOps data and answer the question.
        
        Args:
            question: User question
            data: Fetched Azure DevOps data
        
        Returns:
            Dictionary with GPT-4o's analysis
        """
        system_prompt = """You are an Azure DevOps project manager analyst. You have access to detailed Azure DevOps project data.
        
Your task is to:
1. Understand the user's question about the project
2. Analyze the provided Azure DevOps data (work items, sprints, builds, repos)
3. Extract relevant insights about project health, sprint progress, and blockers
4. Provide clear, actionable answers
5. Highlight any risks, blockers, or important observations

Always be concise and fact-based. Use the provided data to support your answers.
Focus on project management insights like sprint velocity, blockers, and release readiness."""
        
        # Format the Azure data into a readable summary
        data_summary = self._format_data_summary(data)
        
        user_message = f"""Azure DevOps Project Data:
{data_summary}

User Question: {question}

Please analyze this Azure DevOps data and provide a helpful answer to the user's question."""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.openrouter_api_key}",
                "HTTP-Referer": "https://dev.azure.com/{self.org}",
                "X-OpenRouter-Title": "SDLC Agentic System - Azure",
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0,
                "max_tokens": 1024,
            }
            
            response = requests.post(
                self.openrouter_url,
                headers=headers,
                data=json.dumps(payload),
                timeout=30
            )
            
            if response.status_code != 200:
                error_msg = f"OpenRouter API error: {response.status_code}"
                if response.text:
                    error_msg += f" - {response.text[:200]}"
                return {"error": error_msg}
            
            result = response.json()
            
            # Handle different response formats
            if "error" in result:
                return {"error": f"OpenRouter error: {result['error']}"}
            
            analysis_text = result["choices"][0]["message"]["content"]
            
            return {
                "answer": analysis_text,
                "model_used": self.model,
                "confidence": "high",
            }
        except requests.exceptions.Timeout:
            return {"error": "GPT-4o analysis timed out"}
        except Exception as e:
            return {
                "error": f"Analysis failed: {str(e)}",
            }
    
    def _format_data_summary(self, data: Dict[str, Any]) -> str:
        """
        Format fetched Azure DevOps data into a readable summary for GPT-4o.
        
        Args:
            data: Raw Azure DevOps data dictionary
        
        Returns:
            Formatted string suitable for GPT-4o
        """
        lines = []
        
        # Project info
        lines.append("## Project Overview")
        lines.append(f"Name: {data.get('project_name', 'N/A')}")
        lines.append(f"State: {data.get('project_state', 'N/A')}")
        lines.append(f"Visibility: {data.get('visibility', 'N/A')}")
        lines.append(f"Teams: {data.get('teams_count', 0)}")
        lines.append(f"Repositories: {data.get('repositories_count', 0)}")
        
        # Work Items
        lines.append("\n## Work Items (Current Sprint)")
        work_items_count = data.get('work_items_count', 0)
        lines.append(f"Total: {work_items_count} items")
        if data.get('work_items'):
            # Group by state
            states = {}
            for wi in data.get('work_items', []):
                state = wi.get('state', 'Unknown')
                if state not in states:
                    states[state] = []
                states[state].append(wi)
            
            for state, items in states.items():
                lines.append(f"\n  {state}: {len(items)}")
                for item in items[:3]:  # Show first 3 per state
                    priority = item.get('priority', 'N/A')
                    assigned = item.get('assigned_to', 'Unassigned')
                    lines.append(f"    - [{item.get('type', '?')}] {item.get('title', 'N/A')} (P{priority}, {assigned})")
        
        # Iterations
        lines.append("\n## Iterations/Sprints")
        iterations_count = data.get('iterations_count', 0)
        lines.append(f"Total: {iterations_count}")
        if data.get('iterations'):
            for it in data.get('iterations', [])[:5]:
                start = it.get('start_date', 'TBD')
                end = it.get('end_date', 'TBD')
                lines.append(f"  - {it.get('name')}: {start} to {end}")
        
        # Repositories
        lines.append("\n## Repositories")
        lines.append(f"Total: {data.get('repositories_count', 0)}")
        for repo in data.get('repositories', [])[:5]:
            lines.append(f"  - {repo.get('name')} (default: {repo.get('default_branch', 'N/A')})")
        
        # Builds
        lines.append("\n## Build Status")
        lines.append(f"Total recent builds: {data.get('builds_count', 0)}")
        if data.get('builds'):
            success_count = sum(1 for b in data.get('builds', []) if b.get('result') == 'succeeded')
            failed_count = sum(1 for b in data.get('builds', []) if b.get('result') == 'failed')
            lines.append(f"  - Succeeded: {success_count}")
            lines.append(f"  - Failed: {failed_count}")
            
            for build in data.get('builds', [])[:5]:
                lines.append(f"  - Build #{build.get('number')}: {build.get('status')} ({build.get('result')})")
        
        return "\n".join(lines)


if __name__ == "__main__":
    """
    Test block — run locally to verify Azure agent works.
    
    Usage: python agents/azure_agent.py
    """
    print("=" * 70)
    print("Testing Azure DevOps Agent")
    print("=" * 70)
    
    try:
        agent = AzureAgent()
        
        # Test questions
        test_questions = [
            "What work items are currently in progress in our sprint?",
            "What is the status of our builds and deployments?",
            "Are we on track for the current release?",
        ]
        
        for i, question in enumerate(test_questions, 1):
            print(f"\n{'-' * 70}")
            print(f"Question {i}: {question}")
            print('-' * 70)
            
            result = agent.analyze_question(question)
            
            if "error" in result:
                print(f"[ERROR] Error: {result['error']}")
            else:
                analysis = result.get("analysis", {})
                if "error" in analysis:
                    print(f"[ERROR] Analysis Error: {analysis['error']}")
                elif "answer" in analysis:
                    print(f"\n[AI] Analysis:")
                    print(analysis["answer"])
                    print(f"\n[DATA] Raw Data Summary:")
                    print(f"  - Work Items: {result['raw_data'].get('work_items_count', 0)}")
                    print(f"  - Iterations: {result['raw_data'].get('iterations_count', 0)}")
                    print(f"  - Repositories: {result['raw_data'].get('repositories_count', 0)}")
                    print(f"  - Recent Builds: {result['raw_data'].get('builds_count', 0)}")
                else:
                    print(f"[ERROR] Unexpected response: {analysis}")
        
        print("\n" + "=" * 70)
        print("Azure Agent Tests Complete")
        print("=" * 70)
    
    except Exception as e:
        print(f"[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()
