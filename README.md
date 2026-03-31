# SDLC Agentic Workflow - Multi-Agent Project Intelligence System

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/downloads/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Latest-brightgreen)](https://langchain-ai.github.io/langgraph/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

## 🎯 Overview

**SDLC Agentic Workflow** is a production-ready multi-agent system that provides unified software development lifecycle (SDLC) intelligence by orchestrating specialist agents connected to:

- **GitHub** - Code repositories, pull requests, commits, workflows
- **Azure DevOps** - Sprint planning, work items, builds, releases
- **Docker Hub & ACR** - Container images, deployment readiness
- **OpenRouter API (GPT-4o-mini)** - Intelligent analysis and synthesis

The system intelligently routes questions to appropriate specialists, identifies cross-system relationships, and synthesizes unified insights tailored to different user roles (Developer, PM, Tech Lead).

---

## 🏗️ Architecture

### System Layers

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interface                            │
│               (Interactive CLI / Question API)               │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│              LangGraph Orchestration                         │
│         (DAG-based execution & state management)             │
└───┬──────────────┬──────────────┬──────────────┬────────────┘
    │              │              │              │
    ▼              ▼              ▼              ▼
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────────┐
│Supervisor│  │ GitHub   │  │  Azure   │  │Synthesizer    │
│  Agent   │  │  Agent   │  │  Agent   │  │  Agent        │
│(GPT-4o)  │  │(GPT-4o)  │  │(GPT-4o)  │  │ (GPT-4o)      │
└────┬─────┘  └────┬─────┘  └────┬─────┘  └───┬───────────┘
     │             │             │            │
     └─────┬───────┴─────┬───────┴────────────┘
           │             │
     ┌─────▼─────┐ ┌─────▼──────────────┐
     │Connectors │ │Cross-System        │
     │(REST APIs)│ │Relationship        │
     └───────────┘ │Detection           │
                   └────────────────────┘
           │             │              │
     ┌─────▼──────┐ ┌──▼───────┐ ┌─────▼────────┐
     │  GitHub    │ │  Azure   │ │  Docker Hub  │
     │  REST API  │ │DevOps API│ │   & ACR      │
     └────────────┘ └──────────┘ └──────────────┘
```

### Question Routing Logic

```
User Question
    ↓
[Supervisor Agent - GPT-4o Classification]
    ├─ Keyword Analysis
    ├─ Semantic Understanding
    └─ Confidence Scoring
    ↓
Decision Tree:
    ├─ "What PRs..." → GitHub Agent
    ├─ "What sprint..." → Azure Agent
    ├─ "Docker/Deploy..." → Docker Agent
    └─ "Status/Health/Full..." → Synthesizer (All Agents)
    ↓
[Result Synthesis & Formatting]
    ├─ Cross-System Relationship Detection
    ├─ User-Role-Specific Language Tailoring
    └─ Unified Answer Generation
```

---

## 📁 Project Structure

```
SDLC-Connectors-Integration/
│
├── connectors/                          # API wrapper layer
│   ├── github.py                       # GitHub REST API client
│   ├── azure.py                        # Azure DevOps REST API client
│   └── docker.py                       # Docker Hub & ACR API clients
│
├── agents/                              # Multi-agent implementation
│   ├── __init__.py
│   ├── github_agent.py                 # GitHub specialist (code analysis)
│   ├── azure_agent.py                  # Azure specialist (planning analysis)
│   ├── docker_agent.py                 # Docker specialist (deployment analysis)
│   ├── synthesizer.py                  # Synthesizer (unified analysis)
│   ├── supervisor_agent.py             # Router (question classification)
│   ├── graph.py                        # LangGraph orchestration
│   └── test_graph.py                   # Integration tests
│
├── main.py                              # CLI entry point
├── .env.example                         # Configuration template
├── .gitignore
├── pyproject.toml                       # Python project config
├── README.md                            # This file
└── SYSTEM_DOCUMENTATION.md              # Detailed technical docs

```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- `uv` package manager
- API credentials for: GitHub, Azure DevOps, Docker, OpenRouter

### Installation

1. **Clone the repository**
   ```bash
   git clone git@github.com:BukkaSanjay-Stackular/SDLC-Connectors-Integration.git
   cd SDLC-Connectors-Integration
   ```

2. **Create environment file**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

3. **Install dependencies**
   ```bash
   uv sync
   # or
   uv add langgraph langchain requests python-dotenv
   ```

4. **Run the system**
   ```bash
   python main.py                    # Interactive mode
   python main.py --demo             # Run demonstrations
   python main.py --help             # Show help
   ```

---

## ⚙️ Configuration

### Required Environment Variables

Create a `.env` file with:

```env
# GitHub Configuration
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
GITHUB_REPO_OWNER=BukkaSanjay-Stackular
GITHUB_REPO_NAME=SDLC-Agentic-Workflow

# Azure DevOps Configuration
AZURE_DEVOPS_ORG=VedPawar0302
AZURE_DEVOPS_PROJECT=SDLC-Agentic-Workflow
AZURE_DEVOPS_PAT=xxxxxxxxxxxxxxxxxxxx

# Docker Configuration
DOCKER_USERNAME=your_docker_username
DOCKER_PASSWORD=your_docker_token

# Azure Container Registry
ACR_REGISTRY=sdlcagenticregistry.azurecr.io
ACR_USERNAME=your_acr_username
ACR_PASSWORD=your_acr_password

# OpenRouter (LLM Provider)
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxx
```

### Getting Credentials

**GitHub Token**: https://github.com/settings/tokens
- Scope: `repo`, `workflow`

**Azure DevOps PAT**: https://dev.azure.com/ → User Settings → Personal access tokens
- Scope: `Work Items Read`, `Build Read`

**Docker Token**: https://hub.docker.com/settings/security
- Create Access Token

**ACR Credentials**: Azure Portal → Container Registry → Access Keys

**OpenRouter Key**: https://openrouter.ai/keys

---

## 💡 Usage Examples

### Interactive Mode

```bash
python main.py
```

**Sample Questions:**
- "What's the status of open pull requests?"
- "What's in the current sprint?"
- "Do we have Docker images ready?"
- "Give me a full project health report"
- "What's blocking us?"
- "Show me recent commits and work items"

### Demo Mode

```bash
python main.py --demo
```

Runs three demonstration scenarios:
1. Developer perspective: PR status analysis
2. PM perspective: Sprint capacity review
3. Tech lead perspective: Deployment risk assessment

### Single Question

```bash
python main.py "What's the project status?" developer
```

### Programmatic Usage

```python
from agents.graph import SDLCMultiAgentGraph

graph = SDLCMultiAgentGraph()
result = graph.invoke(
    question="What PRs are open?",
    user_type="developer"
)

print(result['answer'])
print(result['metadata']['agents_called'])
```

---

## 🧠 Component Deep Dive

### 1. Connectors Layer

**Purpose**: Thin REST API wrappers with error handling

#### `connectors/github.py`
- 8 methods for GitHub REST API v3
- Methods: `get_repository()`, `get_branches()`, `get_commits()`, `get_pull_requests()`, `get_issues()`, `get_contributors()`, `get_repo_languages()`, `get_workflows()`
- Authentication: Bearer token
- Error handling: Auth (401), Not found (404), Rate limit (403)

#### `connectors/azure.py`
- 10 methods for Azure DevOps REST API
- Methods: `get_projects()`, `get_repositories()`, `get_pull_requests()`, `get_commits()`, `get_work_items()`, `get_iterations()`, `get_builds()`, etc.
- Authentication: Basic auth with PAT (base64 encoded)
- Error handling: Connection, timeout, API errors

#### `connectors/docker.py`
- `DockerHubConnector`: Docker Hub v2 API with JWT auth
- `AzureContainerRegistryConnector`: ACR with Docker V2 API
- Methods: `get_repositories()`, `get_tags()`, `get_manifest()`, `get_image_attributes()`
- Authentication: JWT token for Hub, Basic auth for ACR

### 2. Specialist Agents

**Purpose**: Domain-specific analysis combining data fetch + GPT-4o synthesis

#### `agents/github_agent.py` - Code & CI/CD Analysis
```
Query → Fetch:
  ├─ Repository metadata (stars, forks, contributors)
  ├─ Pull requests (open/closed)
  ├─ Recent commits (last 7 days)
  ├─ Open issues
  └─ CI/CD workflows
     ↓
  GPT-4o Analysis: Code health, blockers, activity assessment
     ↓
  Output: Developer-focused insights
```

#### `agents/azure_agent.py` - Planning & Progress Analysis
```
Query → Fetch:
  ├─ Project overview & teams
  ├─ Work items in current sprint
  ├─ Sprint iterations
  ├─ Repositories
  └─ Recent builds
     ↓
  GPT-4o Analysis: Sprint progress, capacity, risks
     ↓
  Output: PM-focused insights
```

#### `agents/docker_agent.py` - Deployment Analysis
```
Query → Fetch:
  ├─ Docker Hub repositories & tags
  ├─ Azure Container Registry images
  └─ Image metadata
     ↓
  GPT-4o Analysis: Deployment readiness, freshness, gaps
     ↓
  Output: DevOps-focused insights
```

### 3. Synthesizer Agent

**Purpose**: Orchestrates all specialists + identifies cross-system relationships

```
Query → Call All Agents Parallel:
  ├── GitHub Agent (code data)
  ├── Azure Agent (planning data)
  └── Docker Agent (deployment data)
       ↓
     Identify Cross-System Relationships:
       ├─ PRs without work items
       ├─ Work items without PR progress
       ├─ Code without deployment pipeline
       └─ Inactivity patterns
       ↓
     GPT-4o Synthesis:
       ├─ Integrate all insights
       ├─ Tailor language for user type
       └─ Provide holistic recommendations
       ↓
     Output: Unified health report
```

### 4. Supervisor Agent

**Purpose**: Intelligent question routing

```
Query → GPT-4o Classification:
  ├─ Parse question keywords
  ├─ Understand semantic intent
  └─ Determine relevant agent(s)
       ↓
  Routing Decision:
    ├─ Technology keywords → Agent match
    ├─ Multi-system → Synthesizer
    └─ Confidence scoring
       ↓
  Output: Agent selection + reasoning
```

### 5. LangGraph Orchestration

**Purpose**: DAG-based workflow execution

```
Graph Structure:
  START
    ↓
  [supervisor_node]       - Classify question
    ↓
  [Conditional Router]    - Select agent(s)
    ├→ [github_agent_node]   (if code-related)
    ├→ [azure_agent_node]    (if planning-related)
    ├→ [docker_agent_node]   (if deployment-related)
    └→ [synthesizer_node]    (if multi-system)
    ↓
  [compose_answer_node]   - Merge results
    ↓
  END

State Management (TypedDict):
  Input: question, user_type
  Processing: classification, agents_to_call
  Results: github_result, azure_result, docker_result, synthesis_result
  Output: final_answer, metadata
```

---

## 🔄 Workflow Examples

### Example 1: Developer asking about PRs

```
Question: "What's the status of open pull requests?"

Flow:
  1. Supervisor classifies → GitHub + Synthesizer
  2. GitHub Agent:
     - Fetches 1 open PR (#3) "Remote mcp server" - not mergeable
     - Fetches 0 commits in last 7 days
     - Detects code stagnation
  3. Synthesizer:
     - Calls all 3 agents for context
     - Identifies: "PR without progress"
     - Synthesizes: Developer-focused explanation
  4. Output:
     - Shows PR status
     - Highlights blockers
     - Recommends actions
```

### Example 2: PM asking about sprint

```
Question: "What's our sprint capacity and blockers?"

Flow:
  1. Supervisor classifies → Azure + Synthesizer
  2. Azure Agent:
     - Fetches 1 sprint defined
     - Finds 0 work items assigned
     - Detects planning gap
  3. Synthesizer:
     - Calls all 3 agents
     - Cross-system analysis
     - Synthesizes: PM-focused timeline view
  4. Output:
     - Sprint capacity: 0 items
     - Blockers: No team assignments
     - Recommendations: Plan sprint
```

### Example 3: Tech Lead asking about risks

```
Question: "What are the deployment risks?"

Flow:
  1. Supervisor classifies → Docker + Synthesizer
  2. Docker Agent:
     - Finds 0 Docker Hub repos
     - Finds 0 ACR images
     - Detects deployment gap
  3. Synthesizer:
     - Analyzes code (GitHub) + planning (Azure)
     - Identifies: No CI/CD pipeline
     - Synthesizes: Architecture risk view
  4. Output:
     - Risk: No deployable artifacts
     - Root cause: No CI/CD
     - Recommendations: Set up pipeline
```

---

## 📊 Features

### Intelligent Routing
- [x] GPT-4o powered question classification
- [x] Keyword-based fallback matching  
- [x] Confidence scoring
- [x] Multi-agent orchestration when needed

### Cross-System Intelligence
- [x] Relationship detection (orphaned PRs, untracked work)
- [x] Inactivity pattern spotlighting
- [x] Deployment gap identification
- [x] Multi-perspective synthesis

### User Customization
- [x] Developer perspective (code-focused)
- [x] PM perspective (progress-focused)
- [x] Tech Lead perspective (architecture-focused)

### Production Ready
- [x] Error handling & fallbacks
- [x] Type hints throughout
- [x] Comprehensive logging
- [x] State management
- [x] Timeout handling

---

## 🧪 Testing

### Run Integration Tests

```bash
python agents/test_graph.py
```

### Test Individual Agents

```bash
# GitHub agent
python agents/github_agent.py

# Azure agent
python agents/azure_agent.py

# Docker agent
python agents/docker_agent.py

# Synthesizer
python agents/synthesizer.py

# Supervisor
python agents/supervisor_agent.py
```

---

## 📈 Performance

| Operation | Duration |
|-----------|----------|
| Single agent query (GitHub/Azure/Docker) | 3-5 seconds |
| Full 3-agent synthesis | 20-30 seconds |
| LangGraph orchestration | <2 seconds |
| GPT-4o analysis per agent | 10-15 seconds |
| **Total E2E (question to answer)** | **25-35 seconds** |

---

## 🔐 Security Considerations

- ✅ API keys stored in `.env` (never committed)
- ✅ No credentials in code or logs
- ✅ HTTPS for all API calls
- ✅ Bearer token authentication
- ✅ Rate limiting handled
- ✅ Timeout protection

---

## 🛣️ Roadmap

### Phase 2 - Enhanced Features
- [ ] Result caching to reduce API calls
- [ ] Streaming output for real-time responses
- [ ] Conversation history persistence
- [ ] Multi-repo/project support
- [ ] Webhook-based real-time updates
- [ ] Custom prompt templates

### Phase 3 - Intelligence Layer
- [ ] Trend analysis over time
- [ ] Predictive blockers identification
- [ ] Team assignment recommendations
- [ ] Sprint capacity forecasting
- [ ] Automated action suggestions

### Phase 4 - Integration
- [ ] Web dashboard for visualization
- [ ] Slack/Teams notifications
- [ ] GitHub Actions callbacks
- [ ] Database persistence
- [ ] REST API server mode

---

## 🤝 Contributing

Contributions welcome! Areas for enhancement:

1. **New Connectors**: GitLab, Jira, Datadog
2. **Analysis Improvements**: Custom prompts, specialized models
3. **Performance**: Caching, parallel execution
4. **Integration**: Missing tool integrations
5. **Documentation**: Additional examples, guides

---

## 📝 License

MIT License - See LICENSE file

---

## 📞 Support

For issues, questions, or suggestions:
1. Check [SYSTEM_DOCUMENTATION.md](SYSTEM_DOCUMENTATION.md) for detailed technical info
2. Review example questions in usage section
3. Check error messages and logs
4. Verify .env configuration

---

## 🎓 Key Concepts

### LangGraph
- **Purpose**: DAG-based workflow orchestration
- **Benefits**: Deterministic, state-managed, composable
- **Usage**: Routes questions through supervisor to specialists

### TypedDict State
- **Purpose**: Type-safe state management
- **Structure**: Input → Processing → Output
- **Benefits**: IDE hints, runtime validation

### GPT-4o Mini
- **Model**: OpenAI's GPT-4o-mini via OpenRouter
- **Cost**: ~$0.15 per 1M tokens
- **Use**: Intelligent analysis, synthesis, classification

### Multi-Agent Pattern
- **Architecture**: Specialist + Synthesizer + Supervisor
- **Pattern**: Divide & conquer, then synthesize
- **Benefits**: Focused expertise, unified insights

---

## 🎯 Use Cases

1. **Daily Standup**: "Full project health report" - One-stop status dashboard
2. **Sprint Planning**: "What blockers should we address?" - Risk identification
3. **Release Review**: "Deployment readiness?" - Confidence for release
4. **Code Review**: "Recent commits and PR status?" - Activity tracking
5. **Cross-team Sync**: "What's blocking other teams?" - Dependency discovery

---

## 📚 Additional Resources

- [OpenRouter Documentation](https://openrouter.ai/docs)
- [GitHub REST API](https://docs.github.com/en/rest)
- [Azure DevOps REST API](https://learn.microsoft.com/en-us/rest/api/azure/devops/)
- [Docker Registry API](https://docs.docker.com/registry/spec/api/)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)

---

**Built with ❤️ for SDLC Intelligence**

*Last Updated: March 31, 2026*
