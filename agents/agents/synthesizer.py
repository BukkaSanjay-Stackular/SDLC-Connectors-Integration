"""
Synthesizer agent — combines outputs from all specialist agents into one unified answer.

This agent:
1. Receives outputs from GitHub, Azure, and Docker agents
2. Identifies cross-system relationships and implications
3. Uses GPT-4o to synthesize into one coherent, high-level answer
4. Tailors language to user type (developer, PM, or tech lead)
5. Provides holistic project health insights

This is the "intelligent combiner" that makes sense of all the data.
"""

import os
import sys
import json
import requests
from typing import Dict, Any, List, Optional

# Add parent directory to path so we can import agents
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.github_agent import GitHubAgent
from agents.azure_agent import AzureAgent
from agents.docker_agent import DockerAgent


class SynthesizerAgent:
    """
    Synthesizer agent - combines insights from all specialist agents with GPT-4o.
    
    Workflow:
    1. Receives a question from the supervisor
    2. Calls GitHub, Azure, and Docker agents in parallel
    3. Analyzes relationships between outputs (e.g., "PR has no corresponding work item")
    4. Uses GPT-4o to synthesize into one coherent answer
    5. Returns unified insights with cross-system context
    """
    
    def __init__(
        self,
        user_type: str = "developer",  # "developer" | "pm" | "tech_lead"
        model: str = "openai/gpt-4o-mini",
    ):
        """
        Initialize the Synthesizer agent.
        
        Args:
            user_type: Type of user to tailor language for
            model: GPT model to use via OpenRouter
        """
        self.user_type = user_type
        self.model = model
        
        # Initialize all specialist agents
        try:
            self.github = GitHubAgent()
            self.azure = AzureAgent()
            self.docker = DockerAgent()
        except Exception as e:
            raise ValueError(f"Failed to initialize specialist agents: {str(e)}")
        
        # Get OpenRouter API key
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable not set")
        
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        
        print(f"[OK] Synthesizer Agent initialized (user_type: {user_type})")
    
    def synthesize(self, question: str) -> Dict[str, Any]:
        """
        Synthesize a unified answer from all specialist agents.
        
        Args:
            question: User question about the entire SDLC system
        
        Returns:
            Dictionary with synthesized answer and individual agent insights
        """
        print(f"\n[SYNTHESIZER] Analyzing: {question}")
        print("   Calling specialist agents...")
        
        # Call all three agents
        github_result = self.github.analyze_question(question)
        azure_result = self.azure.analyze_question(question)
        docker_result = self.docker.analyze_question(question)
        
        # Analyze cross-system relationships
        print("   Analyzing cross-system relationships...")
        relationships = self._identify_relationships(
            github_result,
            azure_result,
            docker_result
        )
        
        # Synthesize all inputs
        print("   Synthesizing unified answer with GPT-4o...")
        synthesis = self._synthesize_with_gpt(
            question,
            github_result,
            azure_result,
            docker_result,
            relationships
        )
        
        return {
            "question": question,
            "user_type": self.user_type,
            "synthesis": synthesis,
            "specialist_results": {
                "github": github_result,
                "azure": azure_result,
                "docker": docker_result,
            },
            "relationships": relationships,
        }
    
    def _identify_relationships(
        self,
        github_result: Dict[str, Any],
        azure_result: Dict[str, Any],
        docker_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Identify and flag cross-system relationships and issues.
        
        Args:
            github_result: GitHub agent output
            azure_result: Azure agent output
            docker_result: Docker agent output
        
        Returns:
            Dictionary with identified relationships
        """
        relationships = {
            "issues": [],
            "connections": [],
            "recommendations": [],
        }
        
        # Extract data from each agent
        gh_data = github_result.get("raw_data", {})
        az_data = azure_result.get("raw_data", {})
        dh_data = docker_result.get("raw_data", {})
        
        # Check for open PRs without corresponding work items
        open_prs = gh_data.get("open_prs_count", 0)
        work_items = az_data.get("work_items_count", 0)
        if open_prs > 0 and work_items == 0:
            relationships["issues"].append(
                "Open pull requests in GitHub but no corresponding work items in Azure DevOps"
            )
            relationships["recommendations"].append(
                "Create work items for open PRs or close unplanned PRs"
            )
        
        # Check if there are deployable images
        dockerhub_repos = dh_data.get("dockerhub", {}).get("repositories_count", 0)
        acr_repos = dh_data.get("acr", {}).get("repositories_count", 0)
        if open_prs == 0 and (dockerhub_repos == 0 and acr_repos == 0):
            relationships["issues"].append(
                "No open PRs and no Docker images - potential deployment gap"
            )
        
        # Check for inactivity across all systems
        gh_commits = gh_data.get("commits_count_last_7_days", 0)
        if gh_commits == 0 and open_prs == 0 and work_items == 0:
            relationships["issues"].append(
                "Complete inactivity: no commits, PRs, or work items in last 7 days"
            )
            relationships["recommendations"].append(
                "Review sprint planning and team capacity allocation"
            )
        
        # Check build status
        builds = az_data.get("builds_count", 0)
        if open_prs > 0 and builds == 0:
            relationships["issues"].append(
                "Open PRs but no recent builds - need to validate build pipeline"
            )
        
        return relationships
    
    def _synthesize_with_gpt(
        self,
        question: str,
        github_result: Dict[str, Any],
        azure_result: Dict[str, Any],
        docker_result: Dict[str, Any],
        relationships: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Use GPT-4o to synthesize all agent outputs into one coherent answer.
        
        Args:
            question: Original user question
            github_result: GitHub agent output
            azure_result: Azure agent output
            docker_result: Docker agent output
            relationships: Cross-system relationships
        
        Returns:
            Dictionary with synthesized answer
        """
        # Determine language style based on user type
        user_context = self._get_user_context()
        
        system_prompt = f"""You are a senior technical advisor for an SDLC (Software Development Lifecycle) team.
You have access to comprehensive data from all systems: GitHub (code), Azure DevOps (work tracking), and Docker (deployment).

Your task is to:
1. Synthesize data from multiple sources into ONE coherent, high-level answer
2. Highlight cross-system issues and dependencies (e.g., "PRs blocked by work items")
3. Provide actionable recommendations
4. Focus on what matters: blockers, risks, and next steps
5. Use language appropriate for your audience: {self.user_type}

{user_context}

Always be direct and concise. Avoid redundancy. Use the data to tell a story about project health."""
        
        # Format the specialist outputs
        github_summary = self._format_agent_summary("GitHub", github_result)
        azure_summary = self._format_agent_summary("Azure DevOps", azure_result)
        docker_summary = self._format_agent_summary("Docker", docker_result)
        
        relationships_summary = self._format_relationships(relationships)
        
        user_message = f"""SPECIALIST AGENT OUTPUTS:

{github_summary}

{azure_summary}

{docker_summary}

CROSS-SYSTEM ANALYSIS:
{relationships_summary}

ORIGINAL USER QUESTION: {question}

Please synthesize these outputs into ONE unified, intelligent answer that:
1. Directly addresses the question
2. Shows connections between GitHub, Azure, and Docker data
3. Highlights blockers and risks
4. Provides actionable next steps
5. Is written for a {self.user_type} audience"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.openrouter_api_key}",
                "HTTP-Referer": "https://github.com",
                "X-OpenRouter-Title": "SDLC Agentic System - Synthesizer",
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0,
                "max_tokens": 1500,
            }
            
            response = requests.post(
                self.openrouter_url,
                headers=headers,
                data=json.dumps(payload),
                timeout=45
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
            
            synthesis_text = result["choices"][0]["message"]["content"]
            
            return {
                "answer": synthesis_text,
                "model_used": self.model,
                "confidence": "high",
            }
        except requests.exceptions.Timeout:
            return {"error": "GPT-4o synthesis timed out"}
        except Exception as e:
            return {
                "error": f"Synthesis failed: {str(e)}",
            }
    
    def _get_user_context(self) -> str:
        """Get user-specific guidance for GPT-4o."""
        contexts = {
            "developer": """For a DEVELOPER audience:
- Focus on code changes, PR details, and technical blockers
- Explain what changed and why
- Provide specific files/commits/branches
- Be technical but concise""",
            "pm": """For a PROJECT MANAGER audience:
- Focus on progress, deadlines, and blockers
- Show work item status and sprint velocity
- Highlight risks and delays
- Use business language, not technical jargon""",
            "tech_lead": """For a TECH LEAD audience:
- Focus on system health, architecture, and deployment readiness
- Show technical risks and decisions needed
- Connect code to deployments
- Balance technical detail with business impact""",
        }
        return contexts.get(self.user_type, contexts["developer"])
    
    def _format_agent_summary(self, agent_name: str, result: Dict[str, Any]) -> str:
        """Format an agent's output into a summary."""
        lines = [f"## {agent_name} Analysis"]
        
        analysis = result.get("analysis", {})
        if "error" in analysis:
            lines.append(f"ERROR: {analysis['error']}")
        elif "answer" in analysis:
            lines.append(analysis["answer"])
        else:
            lines.append("No analysis available")
        
        return "\n".join(lines)
    
    def _format_relationships(self, relationships: Dict[str, Any]) -> str:
        """Format cross-system relationships."""
        lines = []
        
        if relationships.get("issues"):
            lines.append("CROSS-SYSTEM ISSUES:")
            for issue in relationships["issues"]:
                lines.append(f"  ⚠️ {issue}")
        
        if relationships.get("connections"):
            lines.append("\nCONNECTIONS:")
            for conn in relationships["connections"]:
                lines.append(f"  -> {conn}")
        
        if relationships.get("recommendations"):
            lines.append("\nRECOMMENDATIONS:")
            for rec in relationships["recommendations"]:
                lines.append(f"  ✓ {rec}")
        
        return "\n".join(lines) if lines else "No cross-system issues identified."


if __name__ == "__main__":
    """
    Test block — run locally to verify Synthesizer works.
    
    Usage: python agents/synthesizer.py
    """
    print("=" * 70)
    print("Testing Synthesizer Agent")
    print("=" * 70)
    
    try:
        # Test with different user types
        for user_type in ["developer", "pm", "tech_lead"]:
            print(f"\n\n{'=' * 70}")
            print(f"Synthesizer - User Type: {user_type}")
            print("=" * 70)
            
            synthesizer = SynthesizerAgent(user_type=user_type)
            
            # Single comprehensive question
            question = "Give me a full project health report"
            
            print(f"\nQuestion: {question}")
            print('-' * 70)
            
            result = synthesizer.synthesize(question)
            
            synthesis = result.get("synthesis", {})
            if "error" in synthesis:
                print(f"[ERROR] Synthesis Error: {synthesis['error']}")
            elif "answer" in synthesis:
                print(f"\n[UNIFIED ANSWER]:")
                print(synthesis["answer"])
                
                # Show relationships
                relationships = result.get("relationships", {})
                if relationships.get("issues"):
                    print(f"\n[CROSS-SYSTEM ISSUES]:")
                    for issue in relationships["issues"]:
                        print(f"  - {issue}")
            else:
                print(f"[ERROR] Unexpected response: {synthesis}")
        
        print("\n\n" + "=" * 70)
        print("Synthesizer Agent Tests Complete")
        print("=" * 70)
    
    except Exception as e:
        print(f"[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()
