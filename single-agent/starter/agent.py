"""Customer service agent with product, store-document, and bird-search tools."""

import os
from google.adk.agents import Agent
from google.adk.sessions import InMemorySessionService
from toolbox_core import ToolboxSyncClient

# Import the datastore search tool
from .datastore import datastore_search_tool

# Import the search agent tool
from .search_agent import search_agent_tool

# Available for a programmatic Runner. ADK Web manages its own session service.
session_service = InMemorySessionService()

# Read the instructions from a file in the same directory as this agent.py file
script_dir = os.path.dirname(os.path.abspath(__file__))
instruction_file_path = os.path.join(script_dir, "agent-prompt.txt")
with open(instruction_file_path, "r", encoding="utf-8") as f:
    instruction = f.read()

# Flash-Lite is intended for cost-sensitive tasks and supports function calling.
# The recorded conversation exercises its tool routing and follow-up responses.
model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Set up the MCP Toolbox client for database access
toolbox_url = os.environ.get("TOOLBOX_URL", "http://127.0.0.1:5000")
print(f"Connecting to Toolbox at {toolbox_url}")
db_client = ToolboxSyncClient(toolbox_url)

# Set up the tools that we will be using for the root agent
tools = [
    # Database tool for product pricing (via MCP Toolbox)
    db_client.load_tool("get_product_price"),

    # Datastore search tool for store information (Vertex AI Search)
    datastore_search_tool,

    # Web search agent tool for general bird questions (Google Search)
    search_agent_tool,
]

# Create our root agent
root_agent = Agent(
    name="betty_bird_boutique_agent",
    description=(
        "A customer service agent for Betty's Bird Boutique that answers "
        "questions about birds, store information, and product prices."
    ),
    instruction=instruction,
    model=model,
    tools=tools,
)
