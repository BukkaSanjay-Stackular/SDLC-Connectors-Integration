"""
LangGraph Orchestration - DAG-based workflow for multi-agent SDLC system.

Creates a state machine that routes questions through supervisor to specialists
and synthesizer, implementing the full multi-agent workflow as an acyclic graph.

Graph Structure:
    Query -> Supervisor -> [GitHub | Azure | Docker | Synthesizer] -> Result

Key Features:
    - Intelligent question routing via supervisor
    - Parallel-ready agent execution nodes
    - Stream-based output for real-time results
    - Type-safe state management
"""

import os
import json
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

# Import agents
from agents.supervisor_agent import SupervisorAgent
from agents.github_agent import GitHubAgent
from agents.azure_agent import AzureAgent
from agents.docker_agent import DockerAgent
from agents.synthesizer import SynthesizerAgent

load_dotenv()


class SDLCAgentState(TypedDict):
    """State object for SDLC multi-agent workflow."""
    
    # Input
    question: str
    user_type: str  # "developer", "pm", or "tech_lead"
    
    # Processing
    classification: Optional[Dict[str, Any]]
    agents_to_call: List[str]
    
    # Intermediate results
    github_result: Optional[Dict[str, Any]]
    azure_result: Optional[Dict[str, Any]]
    docker_result: Optional[Dict[str, Any]]
    synthesis_result: Optional[Dict[str, Any]]
    
    # Final output
    final_answer: str
    metadata: Dict[str, Any]


class SDLCMultiAgentGraph:
    """LangGraph-based orchestration for SDLC multi-agent system."""
    
    def __init__(self):
        """Initialize graph with all agents."""
        self.supervisor = SupervisorAgent()
        self.github_agent = GitHubAgent()
        self.azure_agent = AzureAgent()
        self.docker_agent = DockerAgent()
        
        # Build the graph
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph DAG."""
        workflow = StateGraph(SDLCAgentState)
        
        # Define nodes
        workflow.add_node("supervisor", self._supervisor_node)
        workflow.add_node("github_agent", self._github_agent_node)
        workflow.add_node("azure_agent", self._azure_agent_node)
        workflow.add_node("docker_agent", self._docker_agent_node)
        workflow.add_node("synthesizer", self._synthesizer_node)
        workflow.add_node("compose_answer", self._compose_answer_node)
        
        # Define edges
        workflow.add_edge(START, "supervisor")
        
        # Conditional edges from supervisor based on agents to call
        workflow.add_conditional_edges(
            "supervisor",
            self._route_from_supervisor,
            {
                "github": "github_agent",
                "azure": "azure_agent",
                "docker": "docker_agent",
                "synthesizer": "synthesizer",
                "compose": "compose_answer",
            }
        )
        
        # All agent nodes route to compose_answer
        workflow.add_edge("github_agent", "compose_answer")
        workflow.add_edge("azure_agent", "compose_answer")
        workflow.add_edge("docker_agent", "compose_answer")
        workflow.add_edge("synthesizer", "compose_answer")
        
        # Final node routes to END
        workflow.add_edge("compose_answer", END)
        
        # Compile the graph
        return workflow.compile()
    
    def _supervisor_node(self, state: SDLCAgentState) -> Dict[str, Any]:
        """Supervisor node - classify question and determine which agents to call."""
        print(f"\n[GRAPH] Starting supervisor node for: {state['question'][:60]}...")
        
        classification = self.supervisor.classify_question(state['question'])
        
        return {
            "classification": classification,
            "agents_to_call": classification['agents'],
        }
    
    def _route_from_supervisor(self, state: SDLCAgentState) -> str:
        """Route decision based on agents to call."""
        agents = state['agents_to_call']
        
        if not agents or "synthesizer" in agents:
            return "synthesizer"
        
        # Route to first agent (in a real system, could parallelize)
        if "github" in agents:
            return "github"
        elif "azure" in agents:
            return "azure"
        elif "docker" in agents:
            return "docker"
        else:
            return "compose"
    
    def _github_agent_node(self, state: SDLCAgentState) -> Dict[str, Any]:
        """GitHub agent node."""
        print("[GRAPH] >> GitHub agent node")
        try:
            result = self.github_agent.analyze_question(state['question'])
            return {"github_result": result}
        except Exception as e:
            return {"github_result": {"error": str(e)}}
    
    def _azure_agent_node(self, state: SDLCAgentState) -> Dict[str, Any]:
        """Azure agent node."""
        print("[GRAPH] >> Azure agent node")
        try:
            result = self.azure_agent.analyze_question(state['question'])
            return {"azure_result": result}
        except Exception as e:
            return {"azure_result": {"error": str(e)}}
    
    def _docker_agent_node(self, state: SDLCAgentState) -> Dict[str, Any]:
        """Docker agent node."""
        print("[GRAPH] >> Docker agent node")
        try:
            result = self.docker_agent.analyze_question(state['question'])
            return {"docker_result": result}
        except Exception as e:
            return {"docker_result": {"error": str(e)}}
    
    def _synthesizer_node(self, state: SDLCAgentState) -> Dict[str, Any]:
        """Synthesizer node - calls all agents and synthesizes."""
        print("[GRAPH] >> Synthesizer node")
        try:
            synthesizer = SynthesizerAgent(user_type=state['user_type'])
            result = synthesizer.synthesize(state['question'])
            return {"synthesis_result": result}
        except Exception as e:
            return {"synthesis_result": {"error": str(e)}}
    
    def _compose_answer_node(self, state: SDLCAgentState) -> Dict[str, Any]:
        """Compose final answer from available results."""
        print("[GRAPH] >> Composing answer from results")
        
        # Prefer synthesis result if available
        if state.get('synthesis_result'):
            result = state['synthesis_result']
            if "answer" in result:
                final_answer = result['answer']
            elif "error" in result:
                final_answer = f"Error from synthesizer: {result['error']}"
            else:
                final_answer = str(result)
        else:
            # Compose from individual agent results
            answers = []
            
            if state.get('github_result'):
                result = state['github_result']
                if "answer" in result:
                    answers.append(f"[GitHub] {result['answer'][:300]}")
                elif "error" not in result:
                    answers.append(f"[GitHub] {str(result)[:300]}")
            
            if state.get('azure_result'):
                result = state['azure_result']
                if "answer" in result:
                    answers.append(f"[Azure] {result['answer'][:300]}")
                elif "error" not in result:
                    answers.append(f"[Azure] {str(result)[:300]}")
            
            if state.get('docker_result'):
                result = state['docker_result']
                if "answer" in result:
                    answers.append(f"[Docker] {result['answer'][:300]}")
                elif "error" not in result:
                    answers.append(f"[Docker] {str(result)[:300]}")
            
            final_answer = "\n\n".join(answers) if answers else "No results available"
        
        return {
            "final_answer": final_answer,
            "metadata": {
                "agents_called": state['agents_to_call'],
                "classification": state.get('classification', {}),
                "user_type": state['user_type'],
            }
        }
    
    def invoke(self, question: str, user_type: str = "developer") -> Dict[str, Any]:
        """
        Execute the graph with a question.
        
        Args:
            question: User's question
            user_type: Type of user for tailored responses
            
        Returns:
            Dict with final_answer and metadata
        """
        initial_state = {
            "question": question,
            "user_type": user_type,
            "classification": None,
            "agents_to_call": [],
            "github_result": None,
            "azure_result": None,
            "docker_result": None,
            "synthesis_result": None,
            "final_answer": "",
            "metadata": {},
        }
        
        print(f"\n{'='*70}")
        print(f"[GRAPH] Executing workflow for: {question}")
        print(f"{'='*70}")
        
        result = self.graph.invoke(initial_state)
        
        return {
            "question": question,
            "answer": result['final_answer'],
            "metadata": result['metadata'],
        }
    
    def stream(self, question: str, user_type: str = "developer"):
        """
        Stream graph execution for real-time output.
        
        Args:
            question: User's question
            user_type: Type of user for tailored responses
            
        Yields:
            Intermediate states as they are processed
        """
        initial_state = {
            "question": question,
            "user_type": user_type,
            "classification": None,
            "agents_to_call": [],
            "github_result": None,
            "azure_result": None,
            "docker_result": None,
            "synthesis_result": None,
            "final_answer": "",
            "metadata": {},
        }
        
        print(f"\n{'='*70}")
        print(f"[GRAPH-STREAM] Streaming workflow for: {question}")
        print(f"{'='*70}")
        
        for output in self.graph.stream(initial_state):
            yield output


def main():
    """Test the LangGraph orchestration."""
    graph = SDLCMultiAgentGraph()
    
    # Test questions
    test_questions = [
        "What's the status of open PRs?",
        "What's in the current sprint?",
        "Do we have Docker images?",
    ]
    
    for question in test_questions:
        print(f"\n{'='*70}")
        print(f"[TEST] Question: {question}")
        print(f"{'='*70}")
        
        result = graph.invoke(question, user_type="developer")
        
        print(f"\n[ANSWER] {result['answer'][:500]}...")
        print(f"[METADATA] Agents Called: {result['metadata']['agents_called']}")


if __name__ == "__main__":
    main()
