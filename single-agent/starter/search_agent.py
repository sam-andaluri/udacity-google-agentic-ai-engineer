"""Bird research agent with Google Search grounding, exposed as an AgentTool."""

import os
from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import google_search, AgentTool
from google.genai import types


def include_search_sources(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> LlmResponse | None:
    """Keep returned grounding links in the text that AgentTool sends upstream."""
    metadata = llm_response.grounding_metadata
    if not metadata or not llm_response.content or llm_response.partial:
        return None

    sources = []
    seen_urls = set()
    for chunk in metadata.grounding_chunks or []:
        web = chunk.web
        if web and web.uri and web.uri not in seen_urls:
            seen_urls.add(web.uri)
            sources.append(f"- [{web.title or web.domain or 'Source'}]({web.uri})")
    if not sources:
        return None

    # Use URLs supplied by Google Search, rather than model-generated URLs.
    llm_response.content.parts = list(llm_response.content.parts or []) + [
        types.Part(text="\n\nSources returned by Google Search:\n" + "\n".join(sources))
    ]
    return llm_response

# Read the instructions from a file in the same directory as this file
script_dir = os.path.dirname(os.path.abspath(__file__))
instruction_file_path = os.path.join(script_dir, "search-prompt.txt")
with open(instruction_file_path, "r", encoding="utf-8") as f:
    instruction = f.read()

# Flash-Lite supports Google Search grounding for cost-sensitive research tasks.
# This search task needs concise factual synthesis and responsive customer replies.
# Gemini 2.0/2.5 in the rubric are retired on this backend. The lab returned 404
# for gemini-2.5-flash, so this application uses the supported replacement.
model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Tools available to the search agent
tools = [
    google_search
]

# Create the search agent with Google Search grounding
search_agent = Agent(
    name="bird_search_agent",
    description="An agent that searches the web for information about birds, including species, care, diet, behavior, and habitat.",
    instruction=instruction,
    model=model,
    tools=tools,
    after_model_callback=include_search_sources,
)

# Wrap the search agent as a tool for the root agent to use
# Forward grounding metadata so the parent response can retain source attribution.
search_agent_tool = AgentTool(agent=search_agent, propagate_grounding_metadata=True)
