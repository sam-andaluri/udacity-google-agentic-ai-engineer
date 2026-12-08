"""Load only this department's fixed MCP Toolbox tools."""
import os
from functools import lru_cache
from toolbox_core import ToolboxSyncClient

@lru_cache(maxsize=1)
def client():
    return ToolboxSyncClient(os.getenv("DEPOSIT_TOOLBOX_URL", os.getenv("TOOLBOX_URL", "http://127.0.0.1:5001")))

@lru_cache(maxsize=16)
def tool(name):
    return client().load_tool(name)
