# Jira Agent (MASK)

A MASK-based Jira Agent that exposes Jira capabilities through the A2A (Agent-to-Agent) protocol.

## Features

- **A2A Protocol Support**: Communicate with other agents in the MASK ecosystem
- **MCP Integration**: Uses MCP (Model Context Protocol) for Jira API access
- **Progressive Disclosure**: Skills are loaded on-demand
- **Dual Tracing**: Phoenix + Langfuse observability

## Architecture

```
┌─────────────────────────────────────────────────┐
│              Jira Agent (MASK)                  │
│  ┌─────────────────────────────────────────┐   │
│  │            A2A Server                    │   │
│  │         (Port 10010)                     │   │
│  └─────────────────┬───────────────────────┘   │
│                    │                            │
│  ┌─────────────────▼───────────────────────┐   │
│  │         MASK SimpleAgent                 │   │
│  │    + MCP Tools (mcp-atlassian)          │   │
│  └─────────────────┬───────────────────────┘   │
│                    │                            │
│  ┌─────────────────▼───────────────────────┐   │
│  │        MCP Server Connection             │   │
│  │    (mcp-atlassian @ localhost:9000)     │   │
│  └─────────────────────────────────────────┘   │
└─────────────────────────────────────────────────┘
                     │
                     ▼
            ┌─────────────────┐
            │   Jira Cloud    │
            │   (Atlassian)   │
            └─────────────────┘
```

## Quick Start

### Prerequisites

1. **Jira API Token**: Get from [Atlassian Account Settings](https://id.atlassian.com/manage-profile/security/api-tokens)
2. **MCP Atlassian Server**: Running on localhost:9000
3. **Python 3.10+**

### Installation

```bash
# Clone the repository
git clone https://github.com/colinlee0924/jira-agent-mask.git
cd jira-agent-mask

# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Edit .env with your credentials
```

### Configuration

Edit `.env` file:

```bash
# Jira/Atlassian Configuration
ATLASSIAN_URL=https://your-domain.atlassian.net
ATLASSIAN_EMAIL=your.email@example.com
ATLASSIAN_TOKEN=your-api-token

# LLM Provider
ANTHROPIC_API_KEY=your-anthropic-key

# Observability (optional)
PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006
LANGFUSE_SECRET_KEY=your-langfuse-secret
LANGFUSE_PUBLIC_KEY=your-langfuse-public
LANGFUSE_BASE_URL=http://localhost:3001
TRACING_BACKEND=dual
```

### Running

```bash
# Start the Jira Agent
uv run jira-agent

# Or directly
uv run python -m jira_agent_mask.main
```

The agent will start on port **10010**.

## API Examples

### A2A Message Format

```bash
curl -X POST http://localhost:10010/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "message/send",
    "params": {
      "message": {
        "messageId": "msg-001",
        "role": "user",
        "parts": [{"kind": "text", "text": "List my open Jira tickets"}]
      }
    }
  }'
```

### Example Requests

- "List all open tickets assigned to me"
- "Create a new bug ticket for login issue"
- "Update ticket PROJ-123 status to In Progress"
- "Get details of ticket PROJ-456"
- "Search for tickets with label 'urgent'"

## Integration with Orchestrator

This agent can be discovered and orchestrated by the MASK Orchestrator:

```python
# In Orchestrator
registry = RemoteAgentRegistry()
await registry.discover(["http://localhost:10010"])

# Send task to Jira Agent
result = await registry.send_to("jira-agent-mask", "List my open tickets")
```

## Development

```bash
# Install dev dependencies
uv sync --all-extras

# Run tests
uv run pytest

# Lint
uv run ruff check .

# Type check
uv run mypy src/
```

## License

MIT License - see [LICENSE](LICENSE) for details.
