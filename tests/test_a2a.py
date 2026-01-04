"""A2A Integration Test for jira-agent-mask.

Usage:
    1. Start the agent server: uv run jira-agent
    2. Run this test: python tests/test_a2a.py

Prerequisites:
    - Agent server running on http://localhost:10010
    - Phoenix running on http://localhost:6006 (for observability)
    - MCP Atlassian server running on http://localhost:9000
"""

import asyncio
import logging
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, A2AClient
from a2a.types import MessageSendParams, SendMessageRequest


async def main() -> None:
    """Send test messages to jira-agent-mask."""
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

    base_url = "http://localhost:10010"

    async with httpx.AsyncClient() as httpx_client:
        # Initialize resolver and get agent card
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url,
        )

        try:
            agent_card = await resolver.get_agent_card()
            logger.info(f"Agent card fetched: {agent_card.name}")
        except Exception as e:
            logger.error(f"Failed to fetch agent card: {e}")
            logger.error("Make sure the agent server is running!")
            raise

        # Initialize client
        client = A2AClient(httpx_client=httpx_client, agent_card=agent_card)

        # Test questions
        test_questions = [
            "What Jira tools do you have available?",
            "List my open Jira tickets",
        ]

        # Use same contextId for all messages in this session
        context_id = uuid4().hex

        logger.info("\n" + "=" * 60)
        logger.info("jira-agent-mask A2A Test")
        logger.info(f"Session (contextId): {context_id}")
        logger.info("=" * 60)

        for i, question in enumerate(test_questions, 1):
            logger.info(f"\n--- Test {i}/{len(test_questions)} ---")
            logger.info(f"Question: {question}")

            # Prepare request with contextId for session grouping
            send_message_payload = {
                "message": {
                    "role": "user",
                    "parts": [{"kind": "text", "text": question}],
                    "messageId": uuid4().hex,
                    "contextId": context_id,
                },
            }

            request = SendMessageRequest(
                id=str(uuid4()), params=MessageSendParams(**send_message_payload)
            )

            try:
                response = await client.send_message(request)

                # Extract response text
                if hasattr(response, "message") and response.message:
                    result_text = response.message.parts[0].text
                elif hasattr(response, "data") and response.data:
                    result_text = str(response.data)
                else:
                    result_text = str(response.model_dump())

                logger.info(f"Response: {result_text[:500]}...")
                logger.info("Request successful")
            except Exception as e:
                logger.error(f"Request failed: {e}", exc_info=True)

        logger.info("\n" + "=" * 60)
        logger.info("Test Complete!")
        logger.info("=" * 60)
        logger.info("\nCheck Phoenix UI (http://localhost:6006):")
        logger.info("  - Project: jira-agent-mask")
        logger.info("  - Trace structure: Agent -> model -> ChatAnthropic")
        logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
