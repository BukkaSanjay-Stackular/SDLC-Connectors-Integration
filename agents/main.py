"""
SDLC Agentic Workflow - Main CLI Entry Point

A multi-agent system that provides unified project health insights by
connecting GitHub, Azure DevOps, Docker Hub, and Azure Container Registry.

Usage:
    python main.py

Features:
    - Intelligent question routing via supervisor agent
    - Parallel-capable specialist agents for code, planning, and deployment
    - Unified synthesis layer for cross-system insights
    - User-type-specific language (developer, PM, tech lead)
    - LangGraph-based orchestration for reliable DAG execution
"""

import os
import sys
from typing import Optional
from pathlib import Path

# Ensure we can import the agents
agents_dir = Path(__file__).parent / "agents"
sys.path.insert(0, str(agents_dir))

from agents.graph import SDLCMultiAgentGraph
from agents.supervisor_agent import SupervisorAgent
from dotenv import load_dotenv

load_dotenv()


def print_header():
    """Print application header."""
    print("\n" + "=" * 70)
    print("   SDLC AGENTIC WORKFLOW - Multi-Agent Project Intelligence")
    print("=" * 70)
    print("\nConnected Systems:")
    print("  [GitHub]      BukkaSanjay-Stackular/SDLC-Agentic-Workflow")
    print("  [Azure]       VedPawar0302/SDLC-Agentic-Workflow")
    print("  [Docker]      sanjaystackular (Hub) + sdlcagenticregistry (ACR)")
    print("\n" + "=" * 70 + "\n")


def print_usage():
    """Print usage instructions."""
    print("\nUsage Examples:")
    print("  - 'What PRs are open?'              -> GitHub focus")
    print("  - 'What's in the sprint?'           -> Azure focus")
    print("  - 'Are we deployed?'                -> Docker focus")
    print("  - 'Full project health report'      -> Synthesized view")
    print("  - 'Are we blocked?'                 -> Cross-system analysis")
    print("  - 'help'                            -> Show this message")
    print("  - 'exit' or 'quit'                  -> Exit the program")
    print()


def get_user_type() -> str:
    """
    Get user type preference.
    
    Returns:
        One of: 'developer', 'pm', 'tech_lead'
    """
    print("\nWhat's your role?")
    print("  1. Developer (code-focused insights)")
    print("  2. PM/Product (planning and progress insights)")
    print("  3. Tech Lead (architecture and risk insights)")
    
    while True:
        choice = input("\nEnter choice (1-3): ").strip()
        if choice == "1":
            return "developer"
        elif choice == "2":
            return "pm"
        elif choice == "3":
            return "tech_lead"
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")


def run_interactive_mode():
    """Run in interactive question-answer mode."""
    print_header()
    
    # Get user type
    user_type = get_user_type()
    print(f"\n[OK] User type set to: {user_type}")
    
    # Initialize graph
    print("[INIT] Initializing multi-agent orchestration...")
    try:
        graph = SDLCMultiAgentGraph()
        print("[OK] Multi-agent system ready")
    except Exception as e:
        print(f"[ERROR] Failed to initialize: {str(e)}")
        print("\nCommon issues:")
        print("  - Make sure .env has OPENROUTER_API_KEY")
        print("  - Verify GitHub token, Azure PAT, Docker credentials")
        return
    
    # Print usage
    print_usage()
    
    # Interactive loop
    while True:
        try:
            question = input("Ask me anything about your project > ").strip()
            
            if not question:
                continue
            
            if question.lower() in ["exit", "quit", "bye"]:
                print("\n[EXIT] Thank you for using SDLC Agentic Workflow. Goodbye!")
                break
            
            if question.lower() == "help":
                print_usage()
                continue
            
            # Process question
            print(f"\n[PROCESSING] '{question}'")
            print("-" * 70)
            
            result = graph.invoke(question, user_type=user_type)
            
            print(f"\n[ANSWER]")
            print(result['answer'])
            
            print(f"\n[METADATA]")
            print(f"  Agents used: {', '.join(result['metadata']['agents_called'])}")
            print(f"  Classification: {result['metadata']['classification']['reasoning']}")
            print("-" * 70)
        
        except KeyboardInterrupt:
            print("\n\n[EXIT] Interrupted. Goodbye!")
            break
        except Exception as e:
            print(f"\n[ERROR] {str(e)}")
            print("Please try again with a different question.\n")


def run_batch_mode():
    """Run with predefined questions for demonstration."""
    print_header()
    
    print("[INIT] Running in batch mode with demonstration questions...")
    
    # Initialize graph
    try:
        graph = SDLCMultiAgentGraph()
        print("[OK] Multi-agent system ready\n")
    except Exception as e:
        print(f"[ERROR] Failed to initialize: {str(e)}")
        return
    
    # Demonstration questions
    demo_questions = [
        ("What's the status of open pull requests?", "developer"),
        ("What's our sprint capacity and blockers?", "pm"),
        ("What are the deployment risks?", "tech_lead"),
    ]
    
    for i, (question, user_type) in enumerate(demo_questions, 1):
        print(f"\n{'='*70}")
        print(f"DEMO {i}/{len(demo_questions)}: {question}")
        print(f"User Type: {user_type}")
        print("="*70)
        
        try:
            result = graph.invoke(question, user_type=user_type)
            
            print(f"\n[ANSWER]\n{result['answer'][:500]}...")
            print(f"\n[METADATA]")
            print(f"  Agents: {', '.join(result['metadata']['agents_called'])}")
            
        except Exception as e:
            print(f"[ERROR] {str(e)}")


def run_question_mode(question: str, user_type: str = "developer"):
    """Run with a single predefined question."""
    try:
        print_header()
        
        print(f"Question: {question}")
        print(f"User Type: {user_type}\n")
        
        # Initialize and run
        graph = SDLCMultiAgentGraph()
        result = graph.invoke(question, user_type=user_type)
        
        print(f"[ANSWER]\n{result['answer']}")
        print(f"\n[METADATA]")
        print(f"  Agents: {', '.join(result['metadata']['agents_called'])}")
        
    except Exception as e:
        print(f"[ERROR] {str(e)}")


def main():
    """Main entry point."""
    # Check for command-line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] in ["-h", "--help"]:
            print(__doc__)
            print("\nCommand-line options:")
            print("  python main.py              -> Interactive mode (default)")
            print("  python main.py --demo       -> Run demonstration")
            print("  python main.py --help       -> Show this help")
            print("  python main.py <question>   -> Ask a specific question")
            return
        
        elif sys.argv[1] == "--demo":
            run_batch_mode()
            return
        
        else:
            # Assume it's a question
            question = " ".join(sys.argv[1:])
            user_type = sys.argv[2] if len(sys.argv) > 2 else "developer"
            run_question_mode(question, user_type)
            return
    
    # Default: interactive mode
    run_interactive_mode()


if __name__ == "__main__":
    main()
