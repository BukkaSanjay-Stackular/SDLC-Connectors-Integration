"""
Docker specialist agent — fetches Docker Hub and ACR image data and uses GPT-4o to analyze it.

This agent:
1. Takes a raw question from the supervisor
2. Uses DockerHubConnector and AzureContainerRegistryConnector to fetch image data
3. Passes the data to GPT-4o via OpenRouter for analysis
4. Returns insights about deployments and image health

No business logic is hardcoded here — GPT-4o decides what insights to extract,
what data is relevant, and how to present it.
"""

import os
import sys
import json
import requests
from typing import Dict, Any, Optional
from datetime import datetime, timezone

# Add parent directory to path so we can import connectors
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from connectors.docker import DockerHubConnector, AzureContainerRegistryConnector


class DockerAgent:
    """
    Docker specialist agent - analyzes Docker Hub and ACR image data with GPT-4o.
    
    Workflow:
    1. Receives a question from the supervisor
    2. Fetches relevant data from Docker Hub and ACR (repos, tags, manifests)
    3. Passes structured data to GPT-4o for analysis
    4. Returns insights about deployments and image health
    """
    
    def __init__(
        self,
        dockerhub_namespace: str = "sanjaystackular",
        model: str = "openai/gpt-4o-mini",
    ):
        """
        Initialize the Docker agent.
        
        Args:
            dockerhub_namespace: Docker Hub namespace (username or organization)
            model: GPT model to use via OpenRouter
        """
        self.dockerhub_namespace = dockerhub_namespace
        self.model = model
        
        # Initialize the connectors
        try:
            self.hub_connector = DockerHubConnector()
            self.acr_connector = AzureContainerRegistryConnector()
        except ValueError as e:
            raise ValueError(f"Failed to initialize Docker connectors: {str(e)}")
        
        # Get OpenRouter API key
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable not set")
        
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        
        print(f"[OK] Docker Agent initialized: Docker Hub ({dockerhub_namespace}) + ACR (using OpenRouter GPT-4o-mini)")
    
    def _fetch_docker_hub_data(self) -> Dict[str, Any]:
        """
        Fetch Docker Hub repositories and tags.
        
        Returns:
            Dictionary with Docker Hub data
        """
        repos = self.hub_connector.get_repositories(self.dockerhub_namespace, per_page=50)
        
        if "error" in repos:
            return {"error": repos.get("error")}
        
        repo_details = []
        for repo in repos.get("repositories", []):
            repo_name = repo.get("name")
            
            # Fetch tags for this repo
            tags_response = self.hub_connector.get_tags(
                self.dockerhub_namespace, 
                repo_name,
                per_page=20
            )
            
            if "error" not in tags_response:
                tags = tags_response.get("tags", [])
            else:
                tags = []
            
            repo_details.append({
                "name": repo_name,
                "description": repo.get("description"),
                "pull_count": repo.get("pull_count"),
                "star_count": repo.get("star_count"),
                "is_private": repo.get("is_private"),
                "last_updated": repo.get("last_updated"),
                "tags": tags[:10],  # Last 10 tags
                "tags_count": len(tags),
            })
        
        return {
            "namespace": self.dockerhub_namespace,
            "repositories": repo_details,
            "repositories_count": repos.get("count", 0),
        }
    
    def _fetch_acr_data(self) -> Dict[str, Any]:
        """
        Fetch Azure Container Registry images and tags.
        
        Returns:
            Dictionary with ACR data
        """
        repos = self.acr_connector.get_repositories()
        
        if "error" in repos:
            return {"error": repos.get("error")}
        
        repo_details = []
        for repo in repos.get("repositories", []):
            repo_name = repo.get("name")
            
            # Fetch tags for this repo
            tags_response = self.acr_connector.get_tags(repo_name)
            
            if "error" not in tags_response:
                tags = tags_response.get("tags", [])
            else:
                tags = []
            
            repo_details.append({
                "name": repo_name,
                "full_name": repo.get("full_name"),
                "tags": tags[:10],  # Last 10 tags
                "tags_count": len(tags),
            })
        
        return {
            "registry": self.acr_connector.registry_name,
            "repositories": repo_details,
            "repositories_count": repos.get("count", 0),
        }
    
    def analyze_question(self, question: str) -> Dict[str, Any]:
        """
        Analyze a question and fetch relevant Docker data, then use GPT-4o to synthesize insights.
        
        Args:
            question: User question about Docker images and deployments
        
        Returns:
            Dictionary with analysis results containing insights and raw data
        """
        print(f"\n[DOCKER] Analyzing: {question}")
        
        # Fetch Docker Hub data
        print("   Fetching Docker Hub repositories and tags...")
        dockerhub_data = self._fetch_docker_hub_data()
        
        # Fetch ACR data
        print("   Fetching Azure Container Registry images...")
        acr_data = self._fetch_acr_data()
        
        # Combine all fetched data
        all_docker_data = {
            "dockerhub": dockerhub_data,
            "acr": acr_data,
        }
        
        # Check for critical errors
        for key, value in all_docker_data.items():
            if isinstance(value, dict) and "error" in value:
                # Don't block on this error, just note it
                print(f"   Warning: {key} error: {value.get('error')}")
        
        # Pass to GPT-4o for analysis
        print("   Sending to GPT-4o for analysis...")
        analysis = self._analyze_with_gpt(question, all_docker_data)
        
        return {
            "question": question,
            "agent": "docker",
            "analysis": analysis,
            "raw_data": all_docker_data,
        }
    
    def _analyze_with_gpt(self, question: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Use GPT-4o (via OpenRouter) to analyze Docker data and answer the question.
        
        Args:
            question: User question
            data: Fetched Docker Hub and ACR data
        
        Returns:
            Dictionary with GPT-4o's analysis
        """
        system_prompt = """You are a DevOps engineer specializing in container registry management and Docker deployments.
You have access to Docker Hub and Azure Container Registry data.
        
Your task is to:
1. Understand the user's question about Docker images and deployments
2. Analyze the provided Docker Hub and ACR data (repos, tags, push history)
3. Extract relevant insights about deployment status, image health, and versions
4. Provide clear, actionable answers
5. Highlight any risks, outdated images, or deployment issues

Always be concise and fact-based. Use the provided data to support your answers.
Focus on container deployment insights like image freshness, availability, and version management."""
        
        # Format the Docker data into a readable summary
        data_summary = self._format_data_summary(data)
        
        user_message = f"""Docker Registry Data:
{data_summary}

User Question: {question}

Please analyze this Docker registry data and provide a helpful answer to the user's question."""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.openrouter_api_key}",
                "HTTP-Referer": "https://hub.docker.com",
                "X-OpenRouter-Title": "SDLC Agentic System - Docker",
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
        Format fetched Docker data into a readable summary for GPT-4o.
        
        Args:
            data: Raw Docker Hub and ACR data dictionary
        
        Returns:
            Formatted string suitable for GPT-4o
        """
        lines = []
        
        # Docker Hub section
        dockerhub = data.get("dockerhub", {})
        if "error" not in dockerhub:
            lines.append("## Docker Hub")
            lines.append(f"Namespace: {dockerhub.get('namespace', 'N/A')}")
            lines.append(f"Repositories: {dockerhub.get('repositories_count', 0)}")
            
            if dockerhub.get('repositories'):
                for repo in dockerhub.get('repositories', [])[:10]:
                    lines.append(f"\n  Repository: {repo.get('name')}")
                    lines.append(f"    - Pulls: {repo.get('pull_count', 0)}")
                    lines.append(f"    - Stars: {repo.get('star_count', 0)}")
                    lines.append(f"    - Private: {repo.get('is_private', False)}")
                    lines.append(f"    - Last Updated: {repo.get('last_updated', 'N/A')}")
                    lines.append(f"    - Tags: {repo.get('tags_count', 0)}")
                    
                    if repo.get('tags'):
                        lines.append(f"      Recent tags:")
                        for tag in repo.get('tags', [])[:5]:
                            push_date = tag.get('last_pushed', 'N/A')
                            lines.append(f"        - {tag.get('name')} (pushed: {push_date})")
        else:
            lines.append(f"## Docker Hub: Error - {dockerhub.get('error')}")
        
        # ACR section
        acr = data.get("acr", {})
        if "error" not in acr:
            lines.append("\n## Azure Container Registry")
            lines.append(f"Registry: {acr.get('registry', 'N/A')}")
            lines.append(f"Repositories: {acr.get('repositories_count', 0)}")
            
            if acr.get('repositories'):
                for repo in acr.get('repositories', []):
                    lines.append(f"\n  Repository: {repo.get('name')}")
                    lines.append(f"    - Full Name: {repo.get('full_name', 'N/A')}")
                    lines.append(f"    - Tags: {repo.get('tags_count', 0)}")
                    
                    if repo.get('tags'):
                        lines.append(f"      Available tags:")
                        for tag in repo.get('tags', [])[:5]:
                            lines.append(f"        - {tag}")
            else:
                lines.append("  (No repositories)")
        else:
            lines.append(f"## Azure Container Registry: Error - {acr.get('error')}")
        
        return "\n".join(lines)


if __name__ == "__main__":
    """
    Test block — run locally to verify Docker agent works.
    
    Usage: python agents/docker_agent.py
    """
    print("=" * 70)
    print("Testing Docker Agent")
    print("=" * 70)
    
    try:
        agent = DockerAgent()
        
        # Test questions
        test_questions = [
            "What Docker images are available in our registries?",
            "When were the Docker images last updated?",
            "What images are deployed in Azure Container Registry?",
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
                    dh_count = result['raw_data'].get('dockerhub', {}).get('repositories_count', 0)
                    acr_count = result['raw_data'].get('acr', {}).get('repositories_count', 0)
                    print(f"  - Docker Hub Repositories: {dh_count}")
                    print(f"  - ACR Repositories: {acr_count}")
                else:
                    print(f"[ERROR] Unexpected response: {analysis}")
        
        print("\n" + "=" * 70)
        print("Docker Agent Tests Complete")
        print("=" * 70)
    
    except Exception as e:
        print(f"[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()
