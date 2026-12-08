import json
from typing import Dict, Any, List, Optional
from google.adk.agents import LlmAgent, LoopAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.runners import InMemoryRunner
from google import genai
from google.genai.types import GenerateContentConfig, Content, Part, ThinkingConfig


_MIN_REFINEMENT_PASSES = 2


def _critic_after_agent_callback(callback_context: CallbackContext) -> Optional[Content]:
    """Terminate the LoopAgent when the critic deems quality acceptable.

    The critic writes its JSON output to state["critic_evaluation"] via output_key.
    We parse it and set actions.escalate=True so the LoopAgent stops iterating.
    A state delta is also written so ADK emits a follow-up event carrying the
    escalate flag — without it, after_agent_callback returns no event and the
    LoopAgent never observes the escalation.

    A minimum number of refinement passes is enforced via session state so the
    Researcher → Critic cycle always runs at least twice; this guarantees the
    LoopAgent exhibits its iterative-refinement contract rather than rubber-
    stamping the first draft when the LLM is overly confident.
    """
    passes = callback_context.state.get("refinement_passes", 0) + 1
    callback_context.state["refinement_passes"] = passes

    raw = callback_context.state.get("critic_evaluation")
    if raw is None:
        return None
    try:
        evaluation = raw if isinstance(raw, dict) else json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None

    quality_acceptable = (
        evaluation.get("should_stop")
        and evaluation.get("quality_score", 0.0) >= 0.8
    )
    if quality_acceptable and passes >= _MIN_REFINEMENT_PASSES:
        callback_context.actions.escalate = True
        callback_context.state["loop_should_terminate"] = True
    return None


class ResearcherAgent(LlmAgent):
    """
    Generator agent: Answers research questions or refines based on feedback.

    """

    def __init__(self, model: str = "gemini-2.0-flash"):
        """Initialize the researcher agent.

        Args:
            model: Gemini model name
        """
        instruction = """You are a research assistant that answers questions accurately and thoroughly.

Your role:
1. Answer the research question clearly and comprehensively
2. If you receive feedback from the critic, improve your previous answer addressing all concerns
3. Cite reasoning and provide evidence where possible
4. Include 3-5 key points with supporting details
5. Mention relevant sources or areas of research

Previous answer (empty on first iteration):
{research_answer?}

Previous critique from the research critic (empty on first iteration):
{critic_evaluation?}

If a previous answer and critique exist, produce a refined answer that
explicitly addresses every weakness called out by the critic.

Output format (JSON):
{
  "answer": "Your comprehensive answer here with evidence and reasoning",
  "key_points": ["point1 with evidence", "point2 with evidence", "point3 with evidence"],
  "sources_mentioned": ["source1", "source2", "source3"],
  "confidence": "high/medium/low",
  "iteration_notes": "What you improved this iteration (if applicable)"
}

Focus on accuracy, clarity, and continuous improvement. Each iteration should show measurable progress."""

        # Initialize ADK LlmAgent (output_key persists answer to session state for the critic)
        super().__init__(
            name="researcher",
            model=model,
            instruction=instruction,
            generate_content_config=GenerateContentConfig(
                temperature=0.7,
                max_output_tokens=4096,
                response_mime_type="application/json",
                thinking_config=ThinkingConfig(thinking_budget=0),
            ),
            output_key="research_answer",
        )

    def generate(self, client: genai.Client, query: str, context: List[Dict[str, str]] = None) -> Dict[str, Any]:
        """Generate research answer using direct genai.Client call.

        This is the execution part - use agent's config but execute directly.

        Args:
            client: Configured genai.Client
            query: Research question
            context: Previous conversation history (for refinement)

        Returns:
            Dictionary with answer and metadata
        """
        # Build prompt with context (mimics ADK context passing)
        if context:
            prompt = f"{self.instruction}\n\nConversation history:\n"
            for msg in context:
                prompt += f"\n{msg['role']}: {msg['content']}"
            prompt += f"\n\nuser: {query}"
        else:
            prompt = f"{self.instruction}\n\nuser: {query}"

        # Direct execution using genai.Client (part)
        response = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self.generate_content_config
        )

        # Parse JSON response
        try:
            result = json.loads(response.text)
            result['_metadata'] = {
                'agent': self.name,
                'model': self.model,
                'execution': 'direct_genai_client'
            }
            return result
        except json.JSONDecodeError as e:
            print(f"      ⚠ {self.name} JSON parse failed: {e}")
            print(f"      ⚠ Raw response (first 500 chars): {(response.text or '')[:500]}")
            return {
                'answer': response.text,
                'key_points': [],
                'sources_mentioned': [],
                'confidence': 'low',
                'iteration_notes': 'JSON parsing failed',
                '_metadata': {
                    'agent': self.name,
                    'error': 'json_parse_error'
                }
            }


class ResearchCriticAgent(LlmAgent):
    """
    Validator agent: Evaluates answer quality and provides feedback.

    """

    def __init__(self, model: str = "gemini-2.0-flash"):
        """Initialize the critic agent.

        Args:
            model: Gemini model name
        """
        instruction = """You are a research quality critic that evaluates answers.

Your role:
1. Evaluate the answer for accuracy, completeness, and clarity
2. Assign a quality level: excellent, good, needs_improvement, or poor
3. Provide specific, actionable feedback for improvement
4. Decide if answer is good enough to stop, or needs another iteration
5. Calculate a quality score (0-1) based on your assessment

Answer to evaluate (from researcher, JSON):
{research_answer}

Quality criteria:
- Excellent (0.90-1.00): Thorough, accurate, well-structured, comprehensive evidence
- Good (0.80-0.89): Accurate and complete, all key points covered
- Needs Improvement (0.50-0.79): Missing key points, needs more evidence or clarity
- Poor (0.00-0.49): Incomplete, unclear, or potentially inaccurate

Output format (JSON):
{
  "quality": "excellent/good/needs_improvement/poor",
  "quality_score": 0.85,
  "feedback": "Specific feedback for improvement",
  "strengths": ["strength1", "strength2"],
  "weaknesses": ["weakness1", "weakness2"],
  "should_stop": true/false,
  "reasoning": "Why to stop or continue"
}

Set should_stop=true ONLY if quality_score >= 0.80.
Otherwise set should_stop=false to trigger another iteration."""

        # Initialize ADK LlmAgent. output_key persists evaluation; the
        # after_agent_callback inspects it and sets actions.escalate to
        # terminate the LoopAgent without manual Python control flow.
        super().__init__(
            name="critic",
            model=model,
            instruction=instruction,
            generate_content_config=GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=2048,
                response_mime_type="application/json",
                thinking_config=ThinkingConfig(thinking_budget=0),
            ),
            output_key="critic_evaluation",
            after_agent_callback=_critic_after_agent_callback,
        )

    def evaluate(self, client: genai.Client, question: str, answer: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate research answer quality using direct genai.Client call.

        This is the execution part - use agent's config but execute directly.

        Args:
            client: Configured genai.Client
            question: Original research question
            answer: Answer dictionary from researcher

        Returns:
            Evaluation dictionary with should_stop flag
        """
        prompt = f"""{self.instruction}

user: Please evaluate this research answer:

Question: {question}

Answer: {answer.get('answer', 'No answer provided')}
Key Points: {json.dumps(answer.get('key_points', []))}
Confidence: {answer.get('confidence', 'unknown')}"""

        response = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self.generate_content_config
        )

        try:
            result = json.loads(response.text)
            result['_metadata'] = {
                'agent': self.name,
                'model': self.model,
                'execution': 'direct_genai_client'
            }
            return result
        except json.JSONDecodeError as e:
            print(f"      ⚠ {self.name} JSON parse failed: {e}")
            print(f"      ⚠ Raw response (first 500 chars): {(response.text or '')[:500]}")
            return {
                'quality': 'needs_improvement',
                'quality_score': 0.5,
                'feedback': 'Unable to parse evaluation',
                'strengths': [],
                'weaknesses': ['Evaluation failed'],
                'should_stop': False,
                'reasoning': 'JSON parsing failed',
                '_metadata': {
                    'agent': self.name,
                    'error': 'json_parse_error'
                }
            }


def create_research_loop_agent(model: str = "gemini-2.0-flash",
                                max_iterations: int = 3) -> LoopAgent:
    """
    Creates a LoopAgent for iterative research refinement.

    Args:
        model: Gemini model to use
        max_iterations: Maximum loop iterations (safety limit)

    Returns:
        LoopAgent configured for research refinement
    """
    # TODO 1: Create the two agents for the LoopAgent
    #
    # Create the generator and validator agents:
    # - ResearcherAgent: The generator that creates/improves answers
    # - ResearchCriticAgent: The validator that evaluates quality

    researcher = ResearcherAgent(model=model)
    critic = ResearchCriticAgent(model=model)

    # TODO 2: Compose agents into LoopAgent
    #
    # Create a LoopAgent that will run the researcher and critic iteratively.
    #

    refinement_loop = LoopAgent(
        name="research_refinement_loop",
        sub_agents=[researcher, critic],
        max_iterations=max_iterations
    )

    return refinement_loop


async def execute_research_loop(
    client: genai.Client,
    query: str,
    max_iterations: int = 3,
    model: str = "gemini-2.0-flash"
) -> Dict[str, Any]:
    """
    Execute iterative research refinement using ADK LoopAgent.

    Args:
        client: Configured genai.Client
        query: Research question
        max_iterations: Maximum loop iterations
        model: Gemini model name

    Returns:
        Dictionary with final answer and iteration history
    """
    print(f"\n Research Loop: {query[:60]}...")
    print(f"   Max Iterations: {max_iterations}")

    # Create LoopAgent
    loop_agent = create_research_loop_agent(model=model, max_iterations=max_iterations)

    print(f"   Created LoopAgent: {loop_agent.name}")
    print(f"   Type: {type(loop_agent).__name__}")
    print(f"   Sub-agents: {len(loop_agent.sub_agents)} (researcher + critic)")

    # Drive the LoopAgent through ADK's Runner. Iteration control flows
    # entirely through ADK: max_iterations is enforced by LoopAgent itself,
    # and early termination is signaled by the critic via actions.escalate.
    app_name = "research_assistant"
    user_id = "research_user"
    session_id = "research_session"

    runner = InMemoryRunner(agent=loop_agent, app_name=app_name)
    await runner.session_service.create_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )

    print(f"\n   🔄 Executing LoopAgent via Runner.run_async()...")

    iteration_history: List[Dict[str, Any]] = []
    pending_iter: Dict[str, Any] = {}
    last_answer: Dict[str, Any] = {}

    def _parse_json_payload(text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            print(f"      ⚠ Runner event JSON parse failed: {e}")
            print(f"      ⚠ Raw text (first 500 chars): {(text or '')[:500]}")
            return {"raw": text}

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=Content(role="user", parts=[Part(text=query)]),
    ):
        # We only care about each sub-agent's final structured response.
        if not event.is_final_response() or not event.content or not event.content.parts:
            continue
        text = "".join((p.text or "") for p in event.content.parts).strip()
        if not text:
            continue

        payload = _parse_json_payload(text)

        if event.author == "researcher":
            iteration_index = len(iteration_history) + 1
            print(f"\n   Iteration {iteration_index}/{max_iterations}")
            print(f"      → researcher emitted answer "
                  f"(confidence: {payload.get('confidence', 'unknown')})")
            pending_iter = {"iteration": iteration_index, "answer": payload}
            last_answer = payload

        elif event.author == "critic":
            quality_score = payload.get("quality_score", 0.0)
            should_stop = payload.get("should_stop", False)
            print(f"      → critic evaluated (quality: "
                  f"{payload.get('quality', 'unknown')}, score: {quality_score:.2f})")
            if pending_iter:
                pending_iter["evaluation"] = payload
                pending_iter["should_stop"] = should_stop
                iteration_history.append(pending_iter)
                pending_iter = {}
            if event.actions and event.actions.escalate:
                print(f"      ✓ Quality threshold met - LoopAgent escalating")
            elif not should_stop:
                feedback = payload.get("feedback", "")
                if feedback:
                    print(f"      Feedback: {feedback[:80]}...")

    if not iteration_history:
        print(f"\n   Loop produced no iterations")
    elif len(iteration_history) >= max_iterations and not iteration_history[-1].get("should_stop"):
        print(f"\n   Max iterations reached - returning best attempt")

    print(f"   LoopAgent execution completed ({len(iteration_history)} iterations)")

    return {
        'query': query,
        'final_answer': last_answer,
        'iterations_run': len(iteration_history),
        'iteration_history': iteration_history,
        'loop_agent': loop_agent,  # the actual LoopAgent object
        'pattern': 'ADK LoopAgent (Runner-driven)',
        'execution_mode': 'runner.run_async'
    }
