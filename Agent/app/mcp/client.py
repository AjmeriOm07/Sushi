
import sys
from pathlib import Path
from contextlib import AsyncExitStack
from dataclasses import dataclass

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.mcp.tool_policy import (
    ALL_ALLOWED_TOOLS,
    APPROVAL_REQUIRED_TOOLS,
    AUTHENTICATED_TOOLS,
    FORBIDDEN_TOOLS,
)


AGENT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class CustomerContext:
    customer_id: str
    customer_name: str | None = None
    authenticated: bool = False
    customer_token: str | None = None


class SpreeMCPClient:

    def __init__(self):
        self.session = None
        self.exit_stack = AsyncExitStack()
        self.customer_context: CustomerContext | None = None

    def set_customer_context(self, context: CustomerContext | None):
        self.customer_context = context

    def get_customer_context(self):
        return self.customer_context

    def is_authenticated(self):
        return (
            self.customer_context is not None
            and self.customer_context.authenticated
            and bool(self.customer_context.customer_token)
        )

    async def connect(self):
        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp.spree_server"],
            cwd=str(AGENT_ROOT),
        )

        read_stream, write_stream = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )

        self.session = await self.exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )

        await self.session.initialize()
        print("Connected to Spree MCP server.")

    async def list_tools(self):
        if self.session is None:
            raise RuntimeError("MCP client is not connected.")

        result = await self.session.list_tools()
        return result.tools

    async def get_groq_tools(self, tool_names=None):
        mcp_tools = await self.list_tools()
        groq_tools = []
        selected_names = (
            set(tool_names)
            if tool_names is not None
            else None
        )

        for tool in mcp_tools:
            tool_data = tool.model_dump()
            name = tool_data["name"]

            # Only explicitly registered tools are exposed to the LLM.
            if name not in ALL_ALLOWED_TOOLS:
                continue
            if selected_names is not None and name not in selected_names:
                continue
            if name in AUTHENTICATED_TOOLS and not self.is_authenticated():
                continue

            schema = tool_data["input_schema"].copy()

            if name in AUTHENTICATED_TOOLS:
                properties = schema.get("properties", {}).copy()
                properties.pop("customer_token", None)
                schema["properties"] = properties

                required = schema.get("required", [])
                schema["required"] = [
                    field for field in required
                    if field != "customer_token"
                ]

            groq_tools.append({
                "type": "function",
                "function": {
                    "name": name,
                    "description": tool_data.get("description") or "",
                    "parameters": schema,
                },
            })

        return groq_tools

    async def call_tool(self, tool_name, arguments, approved=False):
        if self.session is None:
            raise RuntimeError("MCP client is not connected.")

        if tool_name in FORBIDDEN_TOOLS:
            raise PermissionError(
                "This action must be completed directly by the customer."
            )

        if tool_name not in ALL_ALLOWED_TOOLS:
            raise PermissionError(
                f"Tool is not authorized: {tool_name}"
            )

        if tool_name in APPROVAL_REQUIRED_TOOLS and not approved:
            raise PermissionError(
                "Customer approval is required for this action."
            )

        if approved and tool_name not in APPROVAL_REQUIRED_TOOLS:
            raise PermissionError(
                "Approval execution is only valid for registered actions."
            )

        arguments = dict(arguments or {})

        if tool_name in AUTHENTICATED_TOOLS:
            if not self.is_authenticated():
                raise PermissionError(
                    "Customer login is required for this operation."
                )

            # Never trust a caller-supplied token.
            arguments.pop("customer_token", None)
            arguments["customer_token"] = (
                self.customer_context.customer_token
            )

        return await self.session.call_tool(
            tool_name,
            arguments=arguments,
        )

    async def close(self):
        await self.exit_stack.aclose()

        self.session = None
        self.customer_context = None

        print("Disconnected from Spree MCP server.")


