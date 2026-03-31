"""
Supervisor Agent - Intelligent router that delegates questions to specialist agents.

Routes questions to appropriate specialist agents (GitHub, Azure, Docker) or
synthesizer based on question content and context.

Example:
    "What PRs are open?" → GitHub Agent
    "What's in the current sprint?" → Azure Agent
    "Do we have Docker images?" → Docker Agent
    "Give me a full project health report" → Synthesizer Agent
"""

import os
import sys
import json
import requests
from typing import Dict, Any, List

# Add parent directory to path so we can import agents
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.github_agent import GitHubAgent
from agents.azure_agent import AzureAgent
from agents.docker_agent import DockerAgent
from agents.synthesizer import SynthesizerAgent

from dotenv import load_dotenv

load_dotenv()


class SupervisorAgent:
    """Routes questions to appropriate specialist agents."""

    def __init__(self):
        """Initialize supervisor with all specialist agents."""
        self.github_agent = GitHubAgent()
        self.azure_agent = AzureAgent()
        self.docker_agent = DockerAgent()
        
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        
        # Keywords for question classification
        self.github_keywords = ["github", "pr", "pull request", "commit", "branch", "workflow", "ci/cd", "action", "code review"]
        self.azure_keywords = ["azure", "devops", "sprint", "work item", "iteration", "backlog", "agile", "build", "release"]
        self.docker_keywords = ["docker", "image", "container", "registry", "deploy", "registry", "acr", "hub"]
        self.synthesis_keywords = ["health", "status", "overview", "cross", "all", "full", "report", "summary", "blockers"]

    def classify_question(self, question: str) -> Dict[str, Any]:
        """
        Classify question to determine which agents to call.
        Uses GPT-4o to enhance classification accuracy.
        
        Args:
            question: User's question
            
        Returns:
            Dict with agents_to_call and confidence scores
        """
        question_lower = question.lower()
        
        # Calculate keyword-based scores
        scores = {
            "github": self._score_keywords(question_lower, self.github_keywords),
            "azure": self._score_keywords(question_lower, self.azure_keywords),
            "docker": self._score_keywords(question_lower, self.docker_keywords),
            "synthesizer": self._score_keywords(question_lower, self.synthesis_keywords),
        }
        
        # Use GPT-4o for nuanced classification
        system_prompt = """You are a question classifier for a multi-agent SDLC system.
Classify which agents should be called based on the user's question.

Available agents:
- github: Analyzes GitHub repositories, PRs, commits, code activity
- azure: Analyzes Azure DevOps projects, sprints, work items, builds
- docker: Analyzes Docker registries, image deployment readiness
- synthesizer: Synthesizes unified answers from all three systems

Rules:
1. If multiple systems are relevant, list them all
2. If asking for "health", "status", "full report" → always include "synthesizer"
3. Be specific about which agents match the question intent
4. Return JSON with "agents" list and "reasoning"

Question: {question}

Respond ONLY with valid JSON (no markdown, no explanation):
{{"agents": ["agent1", "agent2"], "reasoning": "why these agents"}}"""
        
        try:
            payload = {
                "model": "openai/gpt-4o-mini",
                "temperature": 0,
                "messages": [
                    {"role": "user", "content": system_prompt.format(question=question)}
                ],
            }
            
            response = requests.post(
                self.openrouter_url,
                headers={"Authorization": f"Bearer {self.openrouter_api_key}"},
                data=json.dumps(payload),
                timeout=30,
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result["choices"][0]["message"]["content"].strip()
                classification = json.loads(content)
                agents = classification.get("agents", [])
                reasoning = classification.get("reasoning", "")
                
                # If no agents matched, fall back to keyword scores
                if not agents:
                    agents = self._get_top_agents(scores)
                    reasoning = "Fallback to keyword matching"
                
                # Ensure we have at least one agent
                if not agents:
                    agents = ["synthesizer"]
                    reasoning = "Default to synthesizer for general questions"
                
                return {
                    "agents": agents,
                    "reasoning": reasoning,
                    "scores": scores,
                }
            else:
                # Fallback to keyword-based classification
                return {
                    "agents": self._get_top_agents(scores),
                    "reasoning": "GPT-4o classification failed, using keyword matching",
                    "scores": scores,
                }
        
        except Exception as e:
            # Fallback to keyword-based classification
            return {
                "agents": self._get_top_agents(scores),
                "reasoning": f"Classification error: {str(e)}, using keyword matching",
                "scores": scores,
            }

    def _score_keywords(self, question: str, keywords: List[str]) -> float:
        """Score question based on keyword presence."""
        score = 0
        for keyword in keywords:
            if keyword in question:
                score += 1
        return score

    def _get_top_agents(self, scores: Dict[str, float]) -> List[str]:
        """Get top scoring agents."""
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_agents = [agent for agent, score in sorted_scores if score > 0]
        
        # Ensure at least synthesizer is returned
        if not top_agents:
            top_agents = ["synthesizer"]
        
        return top_agents

    def route_question(self, question: str, user_type: str = "developer") -> Dict[str, Any]:
        """
        Route question to appropriate agents and return combined results.
        
        Args:
            question: User's question
            user_type: Type of user (developer, pm, tech_lead)
            
        Returns:
            Dict with routing info and agent results
        """
        # Classify the question
        classification = self.classify_question(question)
        agents_to_call = classification["agents"]
        
        print(f"\n[SUPERVISOR] Classifying question: {question[:80]}...")
        print(f"[SUPERVISOR] Routing to agents: {', '.join(agents_to_call)}")
        print(f"[SUPERVISOR] Reasoning: {classification['reasoning']}")
        
        # Call appropriate agents
        results = {}
        
        if "github" in agents_to_call:
            print("[SUPERVISOR] Querying GitHub Agent...")
            try:
                results["github"] = self.github_agent.analyze_question(question)
            except Exception as e:
                results["github"] = {"error": f"GitHub agent failed: {str(e)}"}
        
        if "azure" in agents_to_call:
            print("[SUPERVISOR] Querying Azure Agent...")
            try:
                results["azure"] = self.azure_agent.analyze_question(question)
            except Exception as e:
                results["azure"] = {"error": f"Azure agent failed: {str(e)}"}
        
        if "docker" in agents_to_call:
            print("[SUPERVISOR] Querying Docker Agent...")
            try:
                results["docker"] = self.docker_agent.analyze_question(question)
            except Exception as e:
                results["docker"] = {"error": f"Docker agent failed: {str(e)}"}
        
        # If synthesizer was requested or multiple agents called, synthesize
        if "synthesizer" in agents_to_call or len(results) > 1:
            print("[SUPERVISOR] Synthesizing results from all agents...")
            try:
                synthesizer = SynthesizerAgent(user_type=user_type)
                synthesis = synthesizer.synthesize(question)
                results["synthesis"] = synthesis
            except Exception as e:
                results["synthesis"] = {"error": f"Synthesizer failed: {str(e)}"}
        
        return {
            "question": question,
            "classification": classification,
            "agents_called": agents_to_call,
            "results": results,
        }


def main():
    """Test supervisor agent routing."""
    supervisor = SupervisorAgent()
    
    # Test questions
    test_questions = [
        "What's the status of open PRs?",
        "What's in the current sprint?",
        "Do we have Docker images ready?",
        "Give me a full project health report.",
        "Are we blocked on anything?",
        "Show me recent commits and work items.",
    ]
    
    for i, question in enumerate(test_questions, 1):
        print(f"\n{'='*70}")
        print(f"TEST {i}: {question}")
        print(f"{'='*70}")
        
        result = supervisor.route_question(question, user_type="developer")
        
        print(f"\n[RESULT] Classification Confidence: {result['classification']['scores']}")
        print(f"[RESULT] Synthesis Available: {'synthesis' in result['results']}")
        
        # Show synthesis if available
        if "synthesis" in result["results"]:
            synthesis = result["results"]["synthesis"]
            if "answer" in synthesis:
                print(f"\n[SYNTHESIS]\n{synthesis['answer'][:500]}...")


if __name__ == "__main__":
    main()
