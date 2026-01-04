# Jira Agent 建置指南

本文檔記錄 `jira-agent-mask` 的完整建置過程，供未來開發者參考。

## 概述

`jira-agent-mask` 是一個基於 MASK Kernel 的 Jira Agent，整合了：
- **MASK Kernel**: 提供 Agent 基礎架構和 A2A 協議支援
- **MCP (Model Context Protocol)**: 透過 mcp-atlassian 連接 Jira API
- **Dual Tracing**: 同時支援 Phoenix 和 Langfuse 可觀測性

## 專案結構

```
jira-agent-mask/
├── config/
│   ├── mcp_servers.json          # MCP 伺服器配置
│   └── prompts/
│       └── system.md             # Agent 系統提示
├── src/jira_agent_mask/
│   ├── __init__.py               # 模組入口
│   ├── agent.py                  # Agent 實作
│   └── main.py                   # A2A Server 啟動點
├── tests/
│   └── test_a2a.py               # A2A 整合測試
├── .env.example                  # 環境變數範本
├── .gitignore
├── pyproject.toml                # Python 專案配置
└── README.md
```

## 建置步驟

### Step 1: 建立專案目錄

```bash
mkdir -p jira-agent-mask/config/prompts
mkdir -p jira-agent-mask/src/jira_agent_mask/skills
mkdir -p jira-agent-mask/tests
cd jira-agent-mask
```

### Step 2: 建立 pyproject.toml

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "jira-agent-mask"
version = "0.1.0"
description = "MASK-based Jira Agent with A2A protocol support"
requires-python = ">=3.10"

dependencies = [
    # 引用 mask-kernel 並啟用 phoenix, anthropic, mcp 三個 extras
    "mask-kernel[phoenix,anthropic,mcp] @ git+https://github.com/colinlee0924/mask-kernel.git",
    "python-dotenv>=1.0.0",
    "httpx>=0.27.0",
]

[project.scripts]
jira-agent = "jira_agent_mask.main:main"

[tool.hatch.metadata]
allow-direct-references = true

[tool.hatch.build.targets.wheel]
packages = ["src/jira_agent_mask"]
```

**重點說明**:
- `mask-kernel[phoenix,anthropic,mcp]` 啟用三個功能：
  - `phoenix`: Phoenix 可觀測性
  - `anthropic`: Anthropic LLM 支援
  - `mcp`: MCP 工具整合
- `allow-direct-references = true` 允許 Git URL 依賴

### Step 3: 配置 MCP 伺服器

建立 `config/mcp_servers.json`:

```json
{
  "mcpServers": {
    "mcp-atlassian": {
      "type": "streamable-http",
      "url": "http://localhost:9000/mcp/"
    }
  }
}
```

**重點說明**:
- `type: streamable-http` 表示透過 HTTP 連接 MCP Server
- MCP Atlassian Server 需要預先啟動在 localhost:9000

### Step 4: 撰寫 System Prompt

建立 `config/prompts/system.md`:

```markdown
# Jira Agent

You are a Jira Agent powered by MASK. You have access to Jira tools via MCP.

## Capabilities
- List and search Jira issues
- Create new issues (bug, story, task)
- Update issue status, assignee, labels
- Add comments to issues
- Get issue details and transitions

## Guidelines
- Always confirm before making changes
- Use clear, actionable responses
- Report issue keys (e.g., PROJ-123) in responses
```

### Step 5: 實作 Agent

建立 `src/jira_agent_mask/agent.py`:

```python
"""Agent implementation using MASK kernel with MCP integration."""

import asyncio
from pathlib import Path
from typing import List, Optional

from langchain_core.tools import BaseTool

from mask.agent import SimpleAgent, load_prompts
from mask.core import SkillRegistry
from mask.mcp import load_mcp_tools_for_agent
from mask.models import LLMFactory, ModelTier


class JiraAgent(SimpleAgent):
    """Jira Agent with MCP integration.

    設計原則：
    1. 繼承 SimpleAgent，自動獲得 SkillMiddleware 支援
    2. MCP tools 透過 additional_tools 傳入，永遠可見
    3. skills/ 目錄的 skills 會走 Progressive Disclosure
    """

    def __init__(
        self,
        config_dir: str = "config",
        tier: ModelTier = ModelTier.THINKING,
        mcp_tools: Optional[List[BaseTool]] = None,
    ):
        # 載入 system prompt
        prompts = load_prompts(config_dir)
        system_prompt = prompts.get("system", "You are a Jira Agent.")

        # 初始化 LLM (透過 LLMFactory 抽象化 provider)
        factory = LLMFactory()
        model = factory.get_model(tier=tier)

        # 初始化 SkillRegistry (支援未來擴充)
        registry = SkillRegistry()

        # 自動發現 skills/ 目錄的 skills
        skills_dir = Path(__file__).parent / "skills"
        if skills_dir.exists():
            registry.discover_from_directory(skills_dir)

        # 呼叫父類別建構子
        # additional_tools (MCP) 不受 Progressive Disclosure 影響
        super().__init__(
            model=model,
            skill_registry=registry,
            system_prompt=system_prompt,
            stateless=True,  # 單次請求無狀態
            additional_tools=mcp_tools or [],
        )


async def create_agent_async(
    config_dir: str = "config",
    tier: ModelTier = ModelTier.THINKING,
) -> JiraAgent:
    """非同步建立 Agent (載入 MCP tools)"""
    mcp_tools = await load_mcp_tools_for_agent(config_dir)
    return JiraAgent(config_dir=config_dir, tier=tier, mcp_tools=mcp_tools)


def create_agent(
    config_dir: str = "config",
    tier: ModelTier = ModelTier.THINKING,
) -> JiraAgent:
    """同步建立 Agent"""
    return asyncio.run(create_agent_async(config_dir, tier))
```

**重點說明**:
- `SimpleAgent` 繼承自 `BaseAgent`，會自動建立 `SkillMiddleware`
- `load_mcp_tools_for_agent()` 從 `config/mcp_servers.json` 載入 MCP tools
- `additional_tools` 傳入的工具永遠可見，不受 Progressive Disclosure 影響

### Step 6: 實作 A2A Server

建立 `src/jira_agent_mask/main.py`:

```python
"""Main entry point for jira-agent-mask A2A server."""

import os
from pathlib import Path
from dotenv import load_dotenv
from mask.a2a import MaskA2AServer
from jira_agent_mask.agent import create_agent

# 載入 .env
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)


def main():
    """啟動 A2A Server"""
    # 設定 Tracing (支援 dual/phoenix/langfuse)
    backend = os.environ.get("TRACING_BACKEND", "dual")

    if backend == "dual":
        from mask.observability import setup_dual_tracing
        print("Using DUAL tracing (Phoenix + Langfuse)...")
        setup_dual_tracing(project_name="jira-agent-mask")
    elif backend == "phoenix":
        from mask.observability import setup_openinference_tracing
        setup_openinference_tracing(
            project_name="jira-agent-mask",
            endpoint=os.environ.get("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006"),
        )

    # 建立 Agent
    agent = create_agent()

    # 建立 A2A Server
    server = MaskA2AServer(
        agent=agent,
        name="jira-agent-mask",
        description="Jira Agent with A2A support, powered by MASK + MCP",
    )

    port = int(os.environ.get("PORT", "10010"))
    print(f"Starting jira-agent-mask on port {port}...")
    server.run(port=port)


if __name__ == "__main__":
    main()
```

### Step 7: 配置環境變數

建立 `.env` (從 `.env.example` 複製):

```bash
# LLM Provider
ANTHROPIC_API_KEY=your-anthropic-key

# Agent Port
PORT=10010

# Tracing
TRACING_BACKEND=dual
PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006
LANGFUSE_SECRET_KEY=your-langfuse-secret
LANGFUSE_PUBLIC_KEY=your-langfuse-public
LANGFUSE_BASE_URL=http://localhost:3001
```

### Step 8: 安裝與執行

```bash
# 安裝依賴
uv sync

# 執行 Agent
uv run jira-agent
```

### Step 9: 測試 A2A

```bash
curl -X POST http://localhost:10010/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "message/send",
    "params": {
      "message": {
        "messageId": "test-1",
        "role": "user",
        "parts": [{"kind": "text", "text": "What tools do you have?"}]
      }
    }
  }'
```

## 關鍵概念

### SkillMiddleware 自動建立

當你傳入 `SkillRegistry` 給 `SimpleAgent` 時，`BaseAgent.__init__()` 會自動建立 `SkillMiddleware`:

```python
# BaseAgent.__init__ 內部 (line 133-137)
self.middleware = middleware or SkillMiddleware(
    self.skill_registry,
    additional_tools=self.additional_tools,  # MCP tools 永遠可見
    verbose=True,
)
```

### MCP Tools vs Skills

| 特性 | MCP Tools | Skills |
|------|-----------|--------|
| 載入方式 | `additional_tools` | `SkillRegistry` |
| 可見性 | 永遠可見 | Progressive Disclosure |
| 用途 | 外部 API (Jira, Slack...) | 內部能力 (Calculator...) |

### A2A Agent Card

Agent Card 可在 `/.well-known/agent.json` 取得：

```bash
curl http://localhost:10010/.well-known/agent.json
```

## 驗證 Traces

1. **Phoenix UI**: http://localhost:6006
   - 檢查 project: `jira-agent-mask`
   - Trace 結構: Agent → model → ChatAnthropic

2. **Langfuse UI**: http://localhost:3001
   - 檢查 traces 是否正確記錄

## Git 提交範例

```bash
git init
git add .
git commit -m "feat: initial Jira Agent with MASK + MCP integration"
gh repo create colinlee0924/jira-agent-mask --public --push
```

## 常見問題

### Q: MCP tools 沒有載入？
A: 確認 `mcp-atlassian` server 已在 localhost:9000 執行

### Q: Traces 沒有出現？
A: 檢查 `.env` 中的 `TRACING_BACKEND` 和對應的 endpoint 設定

### Q: Agent 回應很慢？
A: 可以調整 `ModelTier` 到 `FAST` 使用較快的模型
