"""
Legal Intelligence Agent System - Core Agent Implementation
===========================================================
CRITICAL: This module is BROKEN. The agents can't connect to Vertex AI,
generate content, or work together. You need to fix it!

The infrastructure is here, but the intelligence is missing.
"""

import os
import time
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import asyncio

# Google AI imports
try:
    import vertexai
    from vertexai.generative_models import GenerativeModel
except ImportError:  # pragma: no cover - optional dependency in tests
    vertexai = None
    GenerativeModel = None

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - optional dependency in tests
    genai = None

    class _GenerateContentConfig:
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)

    class _TypesNamespace:
        GenerateContentConfig = _GenerateContentConfig

    types = _TypesNamespace()

# Internal imports
from ..models.legal_models import (
    LegalScenario,
    AnalysisReport,
    AgentResponse,
    ReportSection,
    TokenUsage
)
from ..prompts.personas import LegalPersonas
from .quality_validator import QualityValidator

logger = logging.getLogger(__name__)


class _GenAIModelAdapter:
    """Expose a Vertex-style generate_content method over the google-genai client."""

    def __init__(self, client: Any, model_name: str):
        self.client = client
        self.model_name = model_name

    def generate_content(self, prompt: str, generation_config: Optional[Any] = None) -> Any:
        kwargs = {}
        if generation_config is not None:
            kwargs["config"] = generation_config

        return self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            **kwargs,
        )


class LegalIntelligenceAgent:
    """
    Main orchestrator for the Legal Intelligence AI System.

    CURRENT STATE: BROKEN
    - Can't connect to Vertex AI
    - Can't generate content
    - Can't chain context between agents

    YOUR MISSION: Fix the TODOs to make this system work!
    """

    def __init__(self, project_id: str, location: str = "us-central1", model_name: str = "gemini-2.0-flash-001"):
        """Initialize the Legal Intelligence Agent system."""
        self.project_id = project_id
        self.location = location
        self.model_name = model_name
        self.client = None
        self.model = None
        self.initialized = False

        # Components
        self.personas = LegalPersonas()
        self.quality_validator = QualityValidator()

        # Performance tracking
        self.token_usage_history = []
        self.processing_times = []
        self.success_count = 0
        self.total_attempts = 0

        # Configuration
        self.generation_config = types.GenerateContentConfig(
            temperature=0.7,
            top_p=0.95,
            top_k=40,
            max_output_tokens=2048,
        )

        logger.info(f"LegalIntelligenceAgent initialized for project {project_id}")

    def initialize_vertex_ai(self) -> bool:
        """
        TODO 1: Initialize Vertex AI and create model instance.

        CURRENT STATE: Always returns False, can't connect to Vertex AI

        Requirements:
        1. Initialize Google Gen AI client with Vertex AI support
        2. Create a client instance configured for the project and location
        3. Test the connection with a simple prompt
        4. Handle errors gracefully and log them
        5. Set self.initialized = True if successful

        Hints:
        - Use genai.Client(vertexai=True, project=..., location=...)
        - Store the client in self.client
        - Test with client.models.generate_content()
        - Catch exceptions and log errors

        Expected imports are already included at the top of this file.
        """
        try:
            logger.info(f"Initializing Vertex AI for project: {self.project_id}")

            using_vertexai_sdk = vertexai is not None and GenerativeModel is not None
            if using_vertexai_sdk:
                vertexai.init(project=self.project_id, location=self.location)
                self.client = None
            elif genai is not None:
                self.client = genai.Client(
                    vertexai=True,
                    project=self.project_id,
                    location=self.location,
                )
            else:
                raise ImportError(
                    "Neither vertexai nor google-genai is installed in this environment."
                )

            last_error = None
            for candidate_model in self._get_model_candidates():
                try:
                    if using_vertexai_sdk:
                        self.model = GenerativeModel(candidate_model)
                    else:
                        self.model = _GenAIModelAdapter(self.client, candidate_model)

                    response = self.model.generate_content(
                        "Reply with OK to confirm the legal intelligence agent is connected.",
                        generation_config=self.generation_config,
                    )

                    if not self._extract_response_text(response):
                        raise RuntimeError("Vertex AI connection test returned an empty response.")

                    self.model_name = candidate_model
                    self.initialized = True
                    logger.info("Vertex AI initialization succeeded with model %s", candidate_model)
                    return True

                except Exception as model_error:
                    last_error = model_error
                    logger.warning(
                        "Model %s failed initialization check: %s",
                        candidate_model,
                        str(model_error),
                    )

            raise RuntimeError(f"No compatible Vertex AI model was available: {last_error}")

        except Exception as e:
            logger.error(f"Failed to initialize Vertex AI: {str(e)}")
            self.client = None
            self.model = None
            self.initialized = False
            return False

    def generate_section_content(
        self,
        persona: str,
        section_type: str,
        scenario: LegalScenario,
        previous_sections: List[ReportSection] = None
    ) -> Tuple[str, TokenUsage, float]:
        """
        TODO 2: Generate content for a specific report section.

        CURRENT STATE: Returns dummy content, no actual AI generation

        Requirements:
        1. Build a comprehensive prompt combining persona, scenario, and context
        2. Generate content using self.model with retry logic
        3. Track token usage from response.usage_metadata
        4. Calculate cost based on tokens
        5. Handle errors with exponential backoff

        Args:
            persona: The agent persona text (from personas.py)
            section_type: Type of section (e.g., "liability_assessment")
            scenario: The legal case to analyze
            previous_sections: Previous sections for context chaining

        Returns:
            Tuple of (content, token_usage, cost)

        Hints:
        - Use self._build_prompt() to create the prompt
        - Use self.model.generate_content() with self.generation_config
        - Implement retry with exponential backoff (2^attempt seconds)
        - Extract token counts from response.usage_metadata
        - Use self._calculate_cost() for cost calculation
        """
        if not self.initialized:
            raise RuntimeError("Agent system not initialized. Call initialize_vertex_ai() first.")

        start_time = time.time()
        previous_sections = previous_sections or []

        # Build the comprehensive prompt
        prompt = self._build_prompt(persona, section_type, scenario, previous_sections)

        max_retries = 3
        last_error = None

        for attempt in range(max_retries):
            self.total_attempts += 1

            try:
                response = self.model.generate_content(
                    prompt,
                    generation_config=self.generation_config,
                )
                content = self._extract_response_text(response).strip()
                if not content:
                    raise ValueError(f"Empty content returned for {section_type}")

                token_usage = self._extract_token_usage(response, prompt, content)
                cost = self._calculate_cost(token_usage)

                self.token_usage_history.append(token_usage)
                self.processing_times.append(time.time() - start_time)
                self.success_count += 1

                return content, token_usage, cost

            except Exception as e:
                last_error = e
                logger.warning(
                    "Generation attempt %s/%s failed for %s: %s",
                    attempt + 1,
                    max_retries,
                    section_type,
                    str(e),
                )
                if attempt == max_retries - 1:
                    self.processing_times.append(time.time() - start_time)
                    raise RuntimeError(
                        f"Failed to generate {section_type} after {max_retries} attempts"
                    ) from e

                time.sleep(2 ** attempt)

        raise RuntimeError(f"Unexpected generation failure for {section_type}") from last_error

    async def generate_complete_report(self, scenario: LegalScenario) -> AnalysisReport:
        """
        TODO 3: Generate a complete analysis report.

        CURRENT STATE: Generates dummy report with no real analysis

        Requirements:
        1. Define section generation sequence with persona assignments
        2. Generate each section using generate_section_content()
        3. Pass previous sections for context chaining
        4. Validate quality and retry if below threshold
        5. Assemble final report with all sections

        The section sequence should be:
        - liability_assessment (business_analyst)
        - damage_calculation (business_analyst)
        - prior_art_analysis (market_researcher)
        - competitive_landscape (market_researcher)
        - risk_assessment (strategic_consultant)
        - strategic_recommendations (strategic_consultant)

        Hints:
        - Create section_config list with (section_type, persona) tuples
        - Use self.personas.get_persona() to get persona text
        - Pass sections list to generate_section_content for context
        - Use self.quality_validator.validate_section() to check quality
        - Retry with enhanced prompt if quality < 0.7
        """
        logger.info(f"Starting complete report generation for case: {scenario.case_name}")
        start_time = time.time()

        if not self.initialized:
            raise RuntimeError("Agent system not initialized. Call initialize_vertex_ai() first.")

        section_config = [
            ("liability_assessment", "business_analyst"),
            ("damage_calculation", "business_analyst"),
            ("prior_art_analysis", "market_researcher"),
            ("competitive_landscape", "market_researcher"),
            ("risk_assessment", "strategic_consultant"),
            ("strategic_recommendations", "strategic_consultant"),
        ]

        sections: List[ReportSection] = []
        total_cost = 0.0
        total_tokens = 0
        retry_sections: List[str] = []
        low_quality_sections: List[str] = []

        for section_type, persona_type in section_config:
            persona = self.personas.get_persona(persona_type)
            expected_elements = self._get_expected_elements(section_type)
            max_quality_attempts = 3
            best_content = None
            best_token_usage = None
            best_cost = 0.0
            best_quality = None

            for quality_attempt in range(max_quality_attempts):
                attempt_persona = persona
                if quality_attempt > 0:
                    if section_type not in retry_sections:
                        retry_sections.append(section_type)
                    feedback = "; ".join(getattr(best_quality, "feedback", [])[:3])
                    attempt_persona = (
                        f"{persona}\n\n"
                        "QUALITY IMPROVEMENT REQUIREMENTS:\n"
                        "- Increase specificity, legal grounding, and section completeness.\n"
                        "- Use exactly four labeled parts: Key Legal Issues, Relevant Facts, Legal Analysis, and Conclusion.\n"
                        "- Use transition phrases such as First, Second, However, Therefore, and In conclusion.\n"
                        f"- Explicitly address these required elements: {', '.join(expected_elements)}.\n"
                        f"- Improve these weaknesses from the prior draft: {feedback or 'Improve clarity and support.'}\n"
                        "- Keep the section concise, internally consistent, and complete."
                    )

                content, token_usage, cost = await asyncio.to_thread(
                    self.generate_section_content,
                    attempt_persona,
                    section_type,
                    scenario,
                    list(sections),
                )
                total_cost += cost
                total_tokens += token_usage.total_tokens

                quality = self.quality_validator.validate_section(
                    content=content,
                    section_type=section_type,
                    expected_elements=expected_elements,
                )

                if best_quality is None or quality.overall_score >= best_quality.overall_score:
                    best_content = content
                    best_token_usage = token_usage
                    best_cost = cost
                    best_quality = quality

                if quality.overall_score >= self.quality_validator.min_quality_threshold:
                    break

            content = best_content
            token_usage = best_token_usage
            cost = best_cost
            quality = best_quality

            if quality.overall_score < self.quality_validator.min_quality_threshold:
                low_quality_sections.append(section_type)
                logger.warning(
                    "Section %s remained below quality threshold after retries: %.2f",
                    section_type,
                    quality.overall_score,
                )

            sections.append(
                ReportSection(
                    type=section_type,
                    title=self._get_section_title(section_type),
                    content=content,
                    agent_type=persona_type,
                    quality_score=quality.overall_score,
                    tokens_used=token_usage.total_tokens,
                    cost=cost,
                    timestamp=datetime.now().isoformat(),
                )
            )

        confidence_score = (
            sum(section.quality_score for section in sections) / len(sections)
            if sections
            else 0.0
        )

        metadata = {
            "section_count": len(sections),
            "retry_sections": retry_sections,
            "quality_threshold": self.quality_validator.min_quality_threshold,
        }
        if low_quality_sections:
            metadata["low_quality_sections"] = low_quality_sections

        report = AnalysisReport(
            scenario=scenario,
            sections=sections,
            executive_summary=self._generate_executive_summary(sections, scenario),
            total_cost=total_cost,
            total_tokens=total_tokens,
            processing_time=time.time() - start_time,
            confidence_score=confidence_score,
            timestamp=datetime.now().isoformat(),
            metadata=metadata,
        )

        return report

    def _build_prompt(
        self,
        persona: str,
        section_type: str,
        scenario: LegalScenario,
        previous_sections: List[ReportSection]
    ) -> str:
        """Build a comprehensive prompt combining persona, context, and chain-of-thought instructions."""
        expected_elements = self._get_expected_elements(section_type)

        # Start with the persona
        prompt = persona + "\n\n"

        # Add chain-of-thought reasoning instructions
        prompt += """
REASONING INSTRUCTIONS:
You must use step-by-step reasoning to analyze this legal case. Structure your analysis as follows:
1. First, identify the key legal issues
2. Second, analyze the relevant facts
3. Third, apply legal principles
4. Finally, provide your conclusions

Think through each step carefully before moving to the next.
"""

        prompt += f"""

OUTPUT REQUIREMENTS:
- Use four labeled parts: Key Legal Issues, Relevant Facts, Legal Analysis, and Conclusion.
- Explicitly address these section elements: {', '.join(expected_elements)}.
- Use transition phrases such as First, Second, However, Therefore, and In conclusion.
- Write in complete sentences and end with a complete concluding sentence.
- Keep the section concise and professional, ideally around 250-450 words.
"""

        # Add context from previous sections if available
        if previous_sections:
            prompt += "\n\nPREVIOUS ANALYSIS:\n"
            for section in previous_sections[-2:]:  # Include last 2 sections for context
                prompt += f"\n{section.title}:\n"
                prompt += f"{section.content[:500]}...\n"  # Include summary

        # Add the specific task
        prompt += f"\n\nTASK: Provide a {section_type.replace('_', ' ')} for the following legal case:\n\n"

        # Add case details
        prompt += f"Case Name: {scenario.case_name}\n"
        prompt += f"Case Type: {scenario.case_type}\n"
        prompt += f"Key Issues: {', '.join(scenario.key_issues)}\n"
        prompt += f"Urgency: {scenario.urgency_level}\n\n"
        prompt += f"Complaint Summary:\n{scenario.complaint_text[:1500]}\n\n"

        # Add section-specific instructions
        prompt += self._get_section_instructions(section_type)

        return prompt

    def _get_section_instructions(self, section_type: str) -> str:
        """Get specific instructions for each section type."""
        instructions = {
            "liability_assessment": """
Analyze liability by:
- Identifying each potential claim
- Evaluating strength of evidence
- Assessing probability of success (use percentages)
- Citing relevant precedents or legal principles
""",
            "damage_calculation": """
Calculate potential damages by:
- Identifying categories of damages (actual, statutory, punitive)
- Providing specific dollar ranges
- Explaining calculation methodology
- Considering mitigation factors
""",
            "prior_art_analysis": """
Analyze prior art and precedents by:
- Identifying relevant existing patents/IP
- Assessing validity challenges
- Evaluating obviousness arguments
- Determining freedom to operate
""",
            "competitive_landscape": """
Analyze competitive implications by:
- Identifying key competitors affected
- Assessing market position changes
- Evaluating licensing opportunities
- Predicting competitor responses
""",
            "risk_assessment": """
Assess risks by:
- Identifying legal risks (probability and impact)
- Evaluating business risks
- Analyzing reputational risks
- Providing risk mitigation strategies
""",
            "strategic_recommendations": """
Provide strategic recommendations by:
- Outlining 3-5 specific action items
- Prioritizing by impact and urgency
- Estimating resource requirements
- Defining success metrics
"""
        }
        return instructions.get(section_type, "Provide comprehensive analysis for this section.")

    def _get_expected_elements(self, section_type: str) -> List[str]:
        """Get expected elements for quality validation."""
        elements_map = {
            "liability_assessment": ["claims", "evidence", "probability", "precedent"],
            "damage_calculation": ["damages", "calculation", "amount", "methodology"],
            "prior_art_analysis": ["patents", "prior art", "validity", "obviousness"],
            "competitive_landscape": ["competitors", "market", "position", "licensing"],
            "risk_assessment": ["risks", "probability", "impact", "mitigation"],
            "strategic_recommendations": ["recommendations", "action", "timeline", "resources"]
        }
        return elements_map.get(section_type, ["analysis", "assessment", "conclusion"])

    def _get_section_title(self, section_type: str) -> str:
        """Get formatted title for section."""
        titles = {
            "liability_assessment": "Liability Assessment",
            "damage_calculation": "Damage Calculation",
            "prior_art_analysis": "Prior Art Analysis",
            "competitive_landscape": "Competitive Landscape",
            "risk_assessment": "Risk Assessment",
            "strategic_recommendations": "Strategic Recommendations"
        }
        return titles.get(section_type, section_type.replace("_", " ").title())

    def _get_agent_type(self, persona: str) -> str:
        """Determine agent type from persona text."""
        if "Business Analyst" in persona:
            return "business_analyst"
        elif "Market Research" in persona:
            return "market_researcher"
        elif "Strategic" in persona:
            return "strategic_consultant"
        else:
            return "unknown"

    def _generate_executive_summary(self, sections: List[ReportSection], scenario: LegalScenario) -> str:
        """Generate executive summary from all sections."""
        summary = f"EXECUTIVE SUMMARY - {scenario.case_name}\n"
        summary += "=" * 50 + "\n\n"

        # Extract key points from each section
        for section in sections:
            # Get first substantive paragraph
            paragraphs = [p.strip() for p in section.content.split('\n\n') if len(p.strip()) > 50]
            if paragraphs:
                summary += f"{section.title}:\n"
                summary += f"{paragraphs[0][:200]}...\n\n"

        # Add overall assessment
        avg_quality = sum(s.quality_score for s in sections) / len(sections) if sections else 0
        summary += f"Overall Confidence: {avg_quality:.1%}\n"
        summary += f"Key Issues Identified: {len(scenario.key_issues)}\n"
        summary += f"Urgency Level: {scenario.urgency_level}\n"

        return summary

    def _extract_response_text(self, response: Any) -> str:
        """Normalize response text across SDKs and mocked test objects."""
        direct_text = getattr(response, "text", None)
        if direct_text:
            return str(direct_text)

        candidates = getattr(response, "candidates", None) or []
        extracted_parts = []
        for candidate in candidates:
            content = getattr(candidate, "content", None)
            parts = getattr(content, "parts", None) or []
            for part in parts:
                text_value = getattr(part, "text", None)
                if text_value:
                    extracted_parts.append(str(text_value))

        return "\n".join(extracted_parts).strip()

    def _get_model_candidates(self) -> List[str]:
        """Try the configured model first, then known compatible fallbacks."""
        fallback_map = {
            "gemini-2.0-flash": ["gemini-2.0-flash-001", "gemini-2.5-flash"],
            "gemini-2.0-flash-001": ["gemini-2.5-flash"],
            "gemini-2.0-flash-lite": ["gemini-2.0-flash-lite-001", "gemini-2.5-flash-lite"],
            "gemini-2.0-flash-lite-001": ["gemini-2.5-flash-lite"],
        }

        candidates = [self.model_name]
        for fallback in fallback_map.get(self.model_name, []):
            if fallback not in candidates:
                candidates.append(fallback)

        return candidates

    def _get_usage_value(self, usage_metadata: Any, *field_names: str) -> Optional[int]:
        """Read token metadata from either dict or object-style SDK responses."""
        for field_name in field_names:
            if isinstance(usage_metadata, dict) and field_name in usage_metadata:
                value = usage_metadata[field_name]
            else:
                value = getattr(usage_metadata, field_name, None)

            if value is not None:
                return int(value)

        return None

    def _extract_token_usage(self, response: Any, prompt: str, content: str) -> TokenUsage:
        """Extract token usage metadata and fall back to rough estimates when missing."""
        usage_metadata = getattr(response, "usage_metadata", None)

        if usage_metadata is not None:
            input_tokens = self._get_usage_value(
                usage_metadata,
                "prompt_token_count",
                "input_token_count",
                "input_tokens",
            )
            output_tokens = self._get_usage_value(
                usage_metadata,
                "candidates_token_count",
                "output_token_count",
                "output_tokens",
            )
            total_tokens = self._get_usage_value(
                usage_metadata,
                "total_token_count",
                "total_tokens",
            )

            if input_tokens is not None and output_tokens is not None:
                if total_tokens is None:
                    total_tokens = input_tokens + output_tokens

                return TokenUsage(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                )

        estimated_input_tokens = max(len(prompt.split()), 1)
        estimated_output_tokens = max(len(content.split()), 1)
        return TokenUsage(
            input_tokens=estimated_input_tokens,
            output_tokens=estimated_output_tokens,
            total_tokens=estimated_input_tokens + estimated_output_tokens,
        )

    def _calculate_cost(self, token_usage: TokenUsage) -> float:
        """Calculate cost based on token usage."""
        # Example pricing (adjust based on actual Vertex AI pricing)
        # Gemini pricing as of 2024: ~$0.00025 per 1K input tokens, ~$0.00125 per 1K output tokens
        input_cost = (token_usage.input_tokens / 1000) * 0.00025
        output_cost = (token_usage.output_tokens / 1000) * 0.00125
        return input_cost + output_cost

    # Metric tracking methods

    def get_token_usage_stats(self) -> Dict[str, Any]:
        """Get token usage statistics."""
        if not self.token_usage_history:
            return {"error": "No usage data available"}

        total_input = sum(u.input_tokens for u in self.token_usage_history)
        total_output = sum(u.output_tokens for u in self.token_usage_history)
        total_tokens = sum(u.total_tokens for u in self.token_usage_history)

        return {
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "total_tokens": total_tokens,
            "average_per_request": total_tokens / len(self.token_usage_history) if self.token_usage_history else 0,
            "request_count": len(self.token_usage_history)
        }

    def get_avg_processing_time(self) -> float:
        """Get average processing time."""
        if not self.processing_times:
            return 0.0
        return sum(self.processing_times) / len(self.processing_times)

    def get_success_rate(self) -> float:
        """Get success rate of generations."""
        if self.total_attempts == 0:
            return 0.0
        return self.success_count / self.total_attempts
