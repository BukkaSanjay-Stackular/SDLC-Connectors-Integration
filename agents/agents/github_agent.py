"""
GitHub specialist agent — fetches GitHub data and uses Claude LLM to analyze it.

This agent:
1. Takes a raw question from the supervisor
2. Uses GitHubConnector to fetch relevant repo data
3. Passes the data to Claude for analysis and synthesis
4. Returns structured insights to the graph

No business logic is hardcoded here — Claude decides what insights to extract,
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

from connectors.github import GitHubConnector


class GitHubAgent:
    """
    GitHub specialist agent - analyzes GitHub repository data with Claude.
    
    Workflow:
    1. Receives a question from the supervisor
    2. Fetches relevant data from GitHub (repos, PRs, commits, contributors)
    3. Passes structured data to Claude for analysis
    4. Returns insights and recommendations
    """
    
    def __init__(
        self,
        owner: str = "BukkaSanjay-Stackular",
        repo: str = "SDLC-Agentic-Workflow",
        model: str = "openai/gpt-4o-mini",
    ):
        """
        Initialize the GitHub agent.
        
        Args:
            owner: GitHub repository owner
            repo: GitHub repository name
            model: OpenAI model to use via OpenRouter
        """
        self.owner = owner
        self.repo = repo
        self.model = model
        
        # Initialize the connector
        self.connector = GitHubConnector()
        
        # Get OpenRouter API key
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable not set")
        
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        
        print(f"[OK] GitHub Agent initialized: {owner}/{repo} (using OpenRouter OpenAI GPT-4o-mini)")



    
    def _fetch_repo_overview(self) -> Dict[str, Any]:
        """
        Fetch basic repository information to provide context.
        
        Returns:
            Dictionary with repo overview data
        """
        repo_info = self.connector.get_repository(self.owner, self.repo)
        if "error" in repo_info:
            return {"error": repo_info.get("error")}
        
        languages = self.connector.get_repo_languages(self.owner, self.repo)
        contributors = self.connector.get_contributors(self.owner, self.repo)
        branches = self.connector.get_branches(self.owner, self.repo)
        
        return {
            "repository_name": repo_info.get("full_name"),
            "description": repo_info.get("description"),
            "language": repo_info.get("language"),
            "stars": repo_info.get("stars"),
            "last_updated": repo_info.get("updated_at"),
            "languages": languages.get("percentages", {}),
            "contributors_count": contributors.get("count", 0),
            "branches_count": branches.get("count", 0),
        }
    
    def _fetch_pull_requests_data(self) -> Dict[str, Any]:
        """
        Fetch open and recent PRs.
        
        Returns:
            Dictionary with PR data
        """
        open_prs = self.connector.get_pull_requests(
            self.owner, self.repo, state="open"
        )
        
        if "error" in open_prs:
            return {"error": open_prs.get("error")}
        
        return {
            "open_prs": open_prs.get("pull_requests", []),
            "open_prs_count": open_prs.get("count", 0),
        }
    
    def _fetch_recent_commits(self, days: int = 7) -> Dict[str, Any]:
        """
        Fetch commits from the last N days.
        
        Args:
            days: Number of days to look back
        
        Returns:
            Dictionary with commit data
        """
        since_date = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        
        commits_data = self.connector.get_commits(
            self.owner,
            self.repo,
            branch="main",
            since=since_date,
        )
        
        if "error" in commits_data:
            return {"error": commits_data.get("error")}
        
        return {
            f"commits_last_{days}_days": commits_data.get("commits", []),
            f"commits_count_last_{days}_days": commits_data.get("count", 0),
        }
    
    def _fetch_issues_data(self) -> Dict[str, Any]:
        """
        Fetch open issues.
        
        Returns:
            Dictionary with issue data
        """
        issues = self.connector.get_issues(self.owner, self.repo, state="open")
        
        if "error" in issues:
            return {"error": issues.get("error")}
        
        return {
            "open_issues": issues.get("issues", []),
            "open_issues_count": issues.get("count", 0),
        }
    
    def _fetch_workflows_data(self) -> Dict[str, Any]:
        """
        Fetch GitHub Actions workflows.
        
        Returns:
            Dictionary with workflow data
        """
        workflows = self.connector.get_workflows(self.owner, self.repo)
        
        if "error" in workflows:
            return {"error": workflows.get("error")}
        
        return {
            "workflows": workflows.get("workflows", []),
            "workflows_count": workflows.get("count", 0),
        }
    
    def analyze_question(self, question: str) -> Dict[str, Any]:
        """
        Analyze a question and fetch relevant GitHub data, then use OpenAI to synthesize insights.
        
        Args:
            question: User question about the GitHub repository
        
        Returns:
            Dictionary with analysis results containing insights and raw data
        """
        print(f"\n[GITHUB] Analyzing: {question}")
        
        # Fetch repo overview (always useful context)
        print("   Fetching repository overview...")
        repo_data = self._fetch_repo_overview()
        
        # Fetch PRs and recent commits (most questions need this)
        print("   Fetching pull requests and commits...")
        pr_data = self._fetch_pull_requests_data()
        recent_commits = self._fetch_recent_commits(days=7)
        
        # Fetch issues and workflows
        print("   Fetching issues and workflows...")
        issues_data = self._fetch_issues_data()
        workflows_data = self._fetch_workflows_data()
        
        # Combine all fetched data
        all_github_data = {
            **repo_data,
            **pr_data,
            **recent_commits,
            **issues_data,
            **workflows_data,
        }
        
        # Check for errors
        for key, value in all_github_data.items():
            if isinstance(value, dict) and "error" in value:
                return {
                    "error": f"Failed to fetch GitHub data: {value.get('error')}",
                    "raw_data": all_github_data,
                }
        
        # Pass to Claude for analysis
        print("   Sending to OpenAI for analysis...")
        analysis = self._analyze_with_claude(question, all_github_data)
        
        return {
            "question": question,
            "agent": "github",
            "analysis": analysis,
            "raw_data": all_github_data,
        }
    
    def _analyze_with_claude(self, question: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Use OpenAI (via OpenRouter) to analyze GitHub data and answer the question.
        
        Args:
            question: User question
            data: Fetched GitHub data
        
        Returns:
            Dictionary with analysis
        """
        system_prompt = """You are a GitHub repository analyst. You have access to detailed GitHub data about a repository.
        
Your task is to:
1. Understand the user's question
2. Analyze the provided GitHub data
3. Extract relevant insights
4. Provide clear, actionable answers
5. Highlight any blockers, risks, or important observations

Always be concise and fact-based. Use the provided data to support your answers."""
        
        # Format the GitHub data into a readable summary
        data_summary = self._format_data_summary(data)
        
        user_message = f"""GitHub Repository Data:
{data_summary}

User Question: {question}

Please analyze this GitHub data and provide a helpful answer to the user's question."""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.openrouter_api_key}",
                "HTTP-Referer": "https://github.com/BukkaSanjay-Stackular/SDLC-Agentic-Workflow",
                "X-OpenRouter-Title": "SDLC Agentic System",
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
                print(f"   DEBUG: Response: {response.text}")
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
            return {"error": "OpenAI analysis timed out"}
        except Exception as e:
            return {
                "error": f"Analysis failed: {str(e)}",
            }
    
    def _format_data_summary(self, data: Dict[str, Any]) -> str:
        """
        Format fetched GitHub data into a readable summary for Claude.
        
        Args:
            data: Raw GitHub data dictionary
        
        Returns:
            Formatted string suitable for Claude
        """
        lines = []
        
        # Repository info
        lines.append("## Repository Overview")
        lines.append(f"Name: {data.get('repository_name', 'N/A')}")
        lines.append(f"Language: {data.get('language', 'N/A')}")
        lines.append(f"Stars: {data.get('stars', 'N/A')}")
        lines.append(f"Contributors: {data.get('contributors_count', 0)}")
        lines.append(f"Last Updated: {data.get('last_updated', 'N/A')}")
        
        # Pull Requests
        lines.append("\n## Pull Requests")
        lines.append(f"Open PRs: {data.get('open_prs_count', 0)}")
        if data.get('open_prs'):
            for pr in data.get('open_prs', [])[:5]:  # First 5 PRs
                lines.append(f"  - #{pr.get('number')}: {pr.get('title')} by {pr.get('author')}")
                lines.append(f"    - Changes: +{pr.get('additions')} -{pr.get('deletions')} ({pr.get('changed_files')} files)")
                lines.append(f"    - Mergeable: {pr.get('mergeable')}, Draft: {pr.get('draft')}")
        
        # Recent Commits
        lines.append("\n## Recent Commits (Last 7 Days)")
        commit_count = data.get('commits_count_last_7_days', 0)
        lines.append(f"Total: {commit_count} commits")
        if data.get('commits_last_7_days'):
            for commit in data.get('commits_last_7_days', [])[:10]:  # First 10 commits
                msg = commit.get('message', '').split('\n')[0][:60]  # First 60 chars of message
                lines.append(f"  - {commit.get('sha', '')[:7]}: {msg} by {commit.get('author')}")
        
        # Issues
        lines.append("\n## Open Issues")
        lines.append(f"Total: {data.get('open_issues_count', 0)}")
        if data.get('open_issues'):
            for issue in data.get('open_issues', [])[:5]:
                lines.append(f"  - #{issue.get('number')}: {issue.get('title')}")
        
        # Workflows
        lines.append("\n## GitHub Actions Workflows")
        lines.append(f"Total: {data.get('workflows_count', 0)}")
        if data.get('workflows'):
            for workflow in data.get('workflows', []):
                lines.append(f"  - {workflow.get('name')} ({workflow.get('state')})")
        
        return "\n".join(lines)


if __name__ == "__main__":
    """
    Test block — run locally to verify GitHub agent works.
    
    Usage: python agents/github_agent.py
    """
    print("=" * 70)
    print("Testing GitHub Agent")
    print("=" * 70)
    
    try:
        agent = GitHubAgent()
        
        # Test questions
        test_questions = [
            "What pull requests are currently open and need attention?",
            "What changed in the codebase this week?",
            "What is the current state of the repository?",
        ]
        
        for i, question in enumerate(test_questions, 1):
            print(f"\n{'─' * 70}")
            print(f"Question {i}: {question}")
            print('─' * 70)
            
            result = agent.analyze_question(question)
            
            if "error" in result:
                print(f"❌ Error: {result['error']}")
            else:
                analysis = result.get("analysis", {})
                if "error" in analysis:
                    print(f"❌ Analysis Error: {analysis['error']}")
                elif "answer" in analysis:
                    print(f"\n[AI] OpenAI Analysis:")
                    print(analysis["answer"])
                    print(f"\n[DATA] Raw Data Summary:")
                    print(f"  - Open PRs: {result['raw_data'].get('open_prs_count', 0)}")
                    print(f"  - Recent Commits: {result['raw_data'].get('commits_count_last_7_days', 0)}")
                    print(f"  - Open Issues: {result['raw_data'].get('open_issues_count', 0)}")
                else:
                    print(f"[ERROR] Unexpected response: {analysis}")
        
        print("\n" + "=" * 70)
        print("GitHub Agent Tests Complete ✓")
        print("=" * 70)
    
    except Exception as e:
        print(f"[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()
