# AI Research Assistant with Multi-Agent Workflows

A hands-on project demonstrating **agentic AI workflow patterns** using **Google's Agent Development Kit (ADK)**.

## Custom Research Query

**Query Used:** "How does retrieval-augmented generation reduce hallucinations in enterprise search systems?"

This query was chosen to explore the intersection of RAG architectures and LLM reliability, a topic relevant to modern AI system design.

## Workflow Observations

### Performance Summary
- **Domain Classification:** computer_science (0.98 confidence)
- **Sources Found:** 25 total sources (10 web, 8 arXiv, 7 scholar), 10 top sources aggregated
- **Research Iterations:** 2 iterations of the LoopAgent refinement cycle
- **Quality Score:** 0.90 (high) achieved after 2 Researcher → Critic cycles
- **Credibility Score:** 0.98
- **Coherence Score:** 0.90

### Agent Workflow Behavior
1. **LoopAgent Pattern:** The research refinement loop executed 2 iterations before the critic determined quality was acceptable. The `_MIN_REFINEMENT_PASSES = 2` mechanism ensured the LoopAgent demonstrated its iterative nature rather than accepting the first draft.

2. **ParallelAgent Pattern:** All three search agents (web_search, arxiv_search, scholar_search) ran concurrently via asyncio.gather, demonstrating the fan-out pattern. Results were then aggregated by the SourceAggregatorAgent (fan-in).

3. **SequentialAgent Pattern:** The 7-stage workflow executed in sequence: Domain Classification → Source Gathering → Research Refinement → Fact Checking → Synthesis → Citation Generation → Performance Evaluation.

4. **Callback-Based Termination:** The ResearchCriticAgent uses an `after_agent_callback` that sets `actions.escalate = True` when quality thresholds are met, allowing proper ADK-native loop termination.

### Key Insights
- The iterative refinement significantly improved answer quality between iterations
- Parallel source gathering reduced overall latency by running searches concurrently
- The critic's feedback loop ensured comprehensive coverage of the research topic

### Implementation Notes: ThinkingConfig and JSON Truncation

**ThinkingConfig Setting:** All LlmAgent instances use `ThinkingConfig(thinking_budget=0)` in their `GenerateContentConfig`. This disables the model's internal "thinking" tokens, which is important when using `response_mime_type="application/json"` because thinking tokens can interfere with structured JSON output.

```python
generate_content_config=GenerateContentConfig(
    temperature=0.7,
    max_output_tokens=4096,
    response_mime_type="application/json",
    thinking_config=ThinkingConfig(thinking_budget=0),
)
```

**JSON Truncation Fix:** Early implementations used lower `max_output_tokens` values (512-1024), which caused JSON responses to be truncated mid-output. This resulted in `json.JSONDecodeError` exceptions and fallback to default values (e.g., 0 sources found, 0.5 confidence scores). Increasing `max_output_tokens` to 4096 for all agents resolved these parsing failures and ensured complete structured responses.

## Testing Your Implementation

### Run the Complete Workflow

```bash
python main.py
```

### Test with Custom Research Queries

```bash
export RESEARCH_QUERY="How does retrieval-augmented generation reduce hallucinations in enterprise search systems?"
python main.py
```

Or edit the `queries` list in `main.py` to add your own research topics.

### Expected Output

If your implementation is correct, you should see:

1. All 7 stages execute successfully
2. LoopAgent, ParallelAgent, and SequentialAgent objects created
3. Multiple iterations of the Researcher → Critic loop with quality scores
4. LLM output from Gemini
5. Performance evaluation metrics displayed
6. A generated `research_report.md` file with comprehensive findings
