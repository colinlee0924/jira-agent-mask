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

    This agent uses MASK's SimpleAgent as base, which automatically sets up
    SkillMiddleware for Progressive Disclosure support. MCP tools are passed
    as additional_tools and are always visible (not subject to Progressive
    Disclosure).
    """

    def __init__(
        self,
        config_dir: str = "config",
        tier: ModelTier = ModelTier.THINKING,
        mcp_tools: Optional[List[BaseTool]] = None,
    ):
        """Initialize the Jira Agent.

        Args:
            config_dir: Path to configuration directory.
            tier: Model capability tier to use.
            mcp_tools: MCP tools loaded from mcp_servers.json.
        """
        # Load prompts from config/prompts/
        prompts = load_prompts(config_dir)
        system_prompt = prompts.get("system", "You are a Jira Agent.")

        # Initialize LLM
        factory = LLMFactory()
        model = factory.get_model(tier=tier)

        # Initialize skill registry (supports future skill extensions)
        registry = SkillRegistry()

        # Discover skills from skills directory if it exists
        skills_dir = Path(__file__).parent / "skills"
        if skills_dir.exists():
            registry.discover_from_directory(skills_dir)

        super().__init__(
            model=model,
            skill_registry=registry,
            system_prompt=system_prompt,
            stateless=True,
            additional_tools=mcp_tools or [],
        )


async def create_agent_async(
    config_dir: str = "config",
    tier: ModelTier = ModelTier.THINKING,
) -> JiraAgent:
    """Create agent asynchronously with MCP tools.

    Args:
        config_dir: Path to configuration directory.
        tier: Model capability tier.

    Returns:
        Configured JiraAgent instance.
    """
    # Load MCP tools from config/mcp_servers.json
    mcp_tools = await load_mcp_tools_for_agent(config_dir)
    return JiraAgent(config_dir=config_dir, tier=tier, mcp_tools=mcp_tools)


def create_agent(
    config_dir: str = "config",
    tier: ModelTier = ModelTier.THINKING,
) -> JiraAgent:
    """Create agent synchronously.

    Args:
        config_dir: Path to configuration directory.
        tier: Model capability tier.

    Returns:
        Configured JiraAgent instance.
    """
    return asyncio.run(create_agent_async(config_dir, tier))
