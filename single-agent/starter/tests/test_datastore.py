"""Offline regressions for store-search configuration and returned content."""

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch


MODULE_PATH = Path(__file__).resolve().parents[1] / "datastore.py"
SPEC = importlib.util.spec_from_file_location("store_search_under_test", MODULE_PATH)
datastore = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(datastore)


class DatastoreTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "DATASTORE_PROJECT_ID": "test-project",
                "DATASTORE_ENGINE_ID": "test-search-app",
                "DATASTORE_LOCATION": "global",
            },
            clear=True,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client_patch = patch.object(datastore.discoveryengine, "SearchServiceClient")
        self.client_factory = self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        self.client = self.client_factory.return_value

    def test_missing_configuration_does_not_call_google(self):
        del os.environ["DATASTORE_PROJECT_ID"]
        result = datastore.datastore_search_tool("Thursday hours")
        self.assertIn("DATASTORE_PROJECT_ID", result)
        self.client_factory.assert_not_called()

    def test_blank_query_does_not_call_google(self):
        self.assertEqual(
            datastore.datastore_search_tool("  "), "Provide a question about the store."
        )
        self.client_factory.assert_not_called()

    def test_search_returns_only_nonempty_chunks_from_app(self):
        self.client.search.return_value = [
            SimpleNamespace(chunk=SimpleNamespace(content="Thursday: 9am - 5pm")),
            SimpleNamespace(chunk=None),
            SimpleNamespace(chunk=SimpleNamespace(content="")),
        ]
        self.assertEqual(
            datastore.datastore_search_tool("Thursday hours"), ["Thursday: 9am - 5pm"]
        )
        request = self.client.search.call_args.kwargs["request"]
        self.assertIsInstance(request, datastore.discoveryengine.SearchRequest)
        self.assertEqual(
            request.serving_config,
            "projects/test-project/locations/global/collections/default_collection/"
            "engines/test-search-app/servingConfigs/default_config",
        )
        self.assertEqual(request.query, "Thursday hours")
        self.assertEqual(
            request.content_search_spec.search_result_mode,
            datastore.discoveryengine.SearchRequest.ContentSearchSpec.SearchResultMode.CHUNKS,
        )
        self.assertEqual(
            request.query_expansion_spec.condition,
            datastore.discoveryengine.SearchRequest.QueryExpansionSpec.Condition.AUTO,
        )
        self.assertEqual(
            request.spell_correction_spec.mode,
            datastore.discoveryengine.SearchRequest.SpellCorrectionSpec.Mode.AUTO,
        )
        self.client_factory.assert_called_once_with(client_options=None)

    def test_empty_search_does_not_invent_store_information(self):
        self.client.search.return_value = []
        self.assertEqual(
            datastore.datastore_search_tool("Unknown store policy"),
            "No information found in store documents.",
        )

    def test_search_error_is_reported(self):
        self.client.search.side_effect = RuntimeError("search unavailable")
        self.assertIn(
            "search unavailable", datastore.datastore_search_tool("Thursday hours")
        )

    def test_regional_search_uses_matching_endpoint(self):
        self.client.search.return_value = []
        datastore.search("test-project", "us", "test-search-app", "hours")
        options = self.client_factory.call_args.kwargs["client_options"]
        self.assertEqual(options.api_endpoint, "us-discoveryengine.googleapis.com")


if __name__ == "__main__":
    unittest.main()
