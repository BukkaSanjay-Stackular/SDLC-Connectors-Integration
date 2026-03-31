"""Quick test of LangGraph orchestration."""
import sys
import os

# Ensure we're in the right directory for imports
agents_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(agents_dir)
sys.path.insert(0, parent_dir)

from agents.graph import SDLCMultiAgentGraph

# Test the graph
graph = SDLCMultiAgentGraph()

# Simple test
print("[TEST] Running LangGraph orchestration test...")
result = graph.invoke("What's the status?", user_type="developer")

print("\n[RESULT]")
print(f"Question: {result['question']}")
print(f"Answer length: {len(result['answer'])} chars")
print(f"Agents called: {result['metadata']['agents_called']}")
print(f"\nAnswer preview:\n{result['answer'][:1500]}...")
