"""Offline checks for preserving Google Search grounding links."""

import importlib.util
from pathlib import Path
import unittest

from google.adk.models.llm_response import LlmResponse
from google.genai import types


MODULE_PATH = Path(__file__).resolve().parents[1] / "search_agent.py"
SPEC = importlib.util.spec_from_file_location("bird_search_under_test", MODULE_PATH)
search_agent = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(search_agent)


class SearchSourceTests(unittest.TestCase):
    def test_returned_sources_survive_agent_tool_text_conversion(self):
        source = types.GroundingChunk(
            web=types.GroundingChunkWeb(title="Returned source", uri="https://example.org/birds")
        )
        response = LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text="Bird facts.")]),
            grounding_metadata=types.GroundingMetadata(grounding_chunks=[source, source]),
        )
        updated = search_agent.include_search_sources(None, response)
        text = "\n".join(part.text for part in updated.content.parts if part.text)
        self.assertIn("Bird facts.", text)
        self.assertIn("[Returned source](https://example.org/birds)", text)
        self.assertEqual(text.count("https://example.org/birds"), 1)
        self.assertEqual(len(updated.grounding_metadata.grounding_chunks), 2)

    def test_missing_grounding_does_not_invent_sources(self):
        response = LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text="No sources.")])
        )
        self.assertIsNone(search_agent.include_search_sources(None, response))
        self.assertEqual(response.content.parts[0].text, "No sources.")

    def test_partial_response_is_not_modified(self):
        response = LlmResponse(partial=True)
        self.assertIsNone(search_agent.include_search_sources(None, response))


if __name__ == "__main__":
    unittest.main()
