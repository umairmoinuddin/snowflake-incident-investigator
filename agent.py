"""Only the two scoped measurements are available to the SDK agent."""

import asyncio
import json
import tempfile
from claude_agent_sdk import (
    ClaudeAgentOptions,
    ResultMessage,
    create_sdk_mcp_server,
    query,
    tool,
)


def tools_for(case):
    def build(name, description):
        @tool(name, description, {})
        async def read(args):
            if args:
                raise ValueError("No tool arguments permitted")
            return {"content": [{"type": "text", "text": json.dumps(case.read(name))}]}

        return read

    return [
        build("freshness", "Read source and report ages in minutes for this case."),
        build("quality", "Read the number of extra rows beyond distinct IDs."),
    ]


def options(case, directory):
    tools = tools_for(case)
    return ClaudeAgentOptions(
        cwd=directory,
        setting_sources=[],
        tools=[],
        skills=[],
        strict_mcp_config=True,
        mcp_servers={"incident": create_sdk_mcp_server(name="incident", tools=tools)},
        allowed_tools=["mcp__incident__" + t.name for t in tools],
        permission_mode="dontAsk",
        max_turns=5,
        max_budget_usd=0.25,
        extra_args={"no-session-persistence": None},
        system_prompt="""Use both evidence tools. Return exactly one label and no other text.
Missing, negative or inconsistent metrics require REVIEW. Source age cannot exceed report age.
Ages over 15 minutes are late. Extra rows with lateness require REVIEW.
Extra rows alone mean DUPLICATES. Otherwise late source means SOURCE,
late report alone means REPORT and neither means HEALTHY. Never perform remediation.""",
    )


async def investigate(case):
    async def messages():
        yield {
            "type": "user",
            "message": {
                "role": "user",
                "content": "Investigate the current reporting snapshot.",
            },
        }

    try:
        with tempfile.TemporaryDirectory() as directory:
            async with asyncio.timeout(90):
                async for message in query(
                    prompt=messages(), options=options(case, directory)
                ):
                    if isinstance(message, ResultMessage):
                        usage = message.usage or {}
                        case.usage = dict(
                            turns=message.num_turns,
                            duration_ms=message.duration_ms,
                            cost_usd=message.total_cost_usd,
                            **{
                                key: usage.get(key)
                                for key in (
                                    "input_tokens",
                                    "output_tokens",
                                    "cache_read_input_tokens",
                                    "cache_creation_input_tokens",
                                )
                            },
                        )
                        if message.is_error or message.subtype != "success":
                            break
                        return case.conclude((message.result or "").strip())
    except Exception as error:
        # Keep transport errors, credentials and model output out of the report.
        return dict(case.conclude(None), failure=type(error).__name__)
    return dict(case.conclude(None), failure="No successful result")
