"""Retrieve store information as document chunks from a Vertex AI Search app.

Adapted from Google's search sample:
https://cloud.google.com/generative-ai-app-builder/docs/samples/genappbuilder-search

This version uses discoveryengine_v1 request classes for explicit field types.
It requests chunks so the root agent receives source text rather than a summary.
Query expansion and spell correction help match customer questions.
"""

import os
from google.api_core.client_options import ClientOptions
from google.cloud import discoveryengine_v1 as discoveryengine


def search(
    project_id: str,
    location: str,
    engine_id: str,
    search_query: str,
) -> list[str]:
    """
    Searches the Vertex AI Search datastore for relevant content.

    Args:
        project_id: The Google Cloud project ID
        location: The search location ("global", "us", or "eu")
        engine_id: The Vertex AI Search app ID, not the data store ID
        search_query: The search query string

    Returns:
        A list of relevant content chunks from the search results
    """
    # For more information, refer to:
    # https://cloud.google.com/generative-ai-app-builder/docs/locations#specify_a_multi-region_for_your_data_store
    client_options = (
        ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com")
        if location != "global"
        else None
    )

    # Create a client
    client = discoveryengine.SearchServiceClient(client_options=client_options)

    # The full resource name of the search app serving config
    serving_config = f"projects/{project_id}/locations/{location}/collections/default_collection/engines/{engine_id}/servingConfigs/default_config"

    content_search_spec = discoveryengine.SearchRequest.ContentSearchSpec(
        search_result_mode=(
            discoveryengine.SearchRequest.ContentSearchSpec.SearchResultMode.CHUNKS
        )
    )
    request = discoveryengine.SearchRequest(
        serving_config=serving_config,
        query=search_query,
        page_size=10,
        content_search_spec=content_search_spec,
        query_expansion_spec=discoveryengine.SearchRequest.QueryExpansionSpec(
            condition=discoveryengine.SearchRequest.QueryExpansionSpec.Condition.AUTO
        ),
        spell_correction_spec=discoveryengine.SearchRequest.SpellCorrectionSpec(
            mode=discoveryengine.SearchRequest.SpellCorrectionSpec.Mode.AUTO
        ),
    )

    page_result = client.search(request=request)

    # Extract content from search results
    results = []
    for result in page_result:
        if result.chunk and result.chunk.content:
            results.append(result.chunk.content)

    return results


def datastore_search_tool(search_query: str):
    """
    Searches for store information about Betty's Bird Boutique.

    Use this tool to find information about:
    - Store hours and schedule
    - Store location
    - The history of Betty's Bird Boutique
    - Who Betty is
    - Staff information and bios

    Args:
        search_query (str): The question or topic to search for in the store documents
    """
    required_variables = ("DATASTORE_PROJECT_ID", "DATASTORE_ENGINE_ID")
    missing_variables = [name for name in required_variables if not os.environ.get(name)]
    if missing_variables:
        return "Store search is not configured. Set " + ", ".join(missing_variables) + "."
    if not search_query.strip():
        return "Provide a question about the store."

    try:
        results = search(
            project_id=os.environ.get("DATASTORE_PROJECT_ID"),
            engine_id=os.environ.get("DATASTORE_ENGINE_ID"),
            location=os.environ.get("DATASTORE_LOCATION", "global"),
            search_query=search_query,
        )
        if not results:
            return "No information found in store documents."
        return results
    except Exception as e:
        return f"A problem occurred while searching store documents: {e}"
