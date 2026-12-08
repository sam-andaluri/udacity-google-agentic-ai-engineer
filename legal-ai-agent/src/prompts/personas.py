"""
Legal Persona Definitions for AI Agents
========================================
CRITICAL: The agents don't have personalities!
They don't know who they are or how to analyze legal cases.

Your mission: Give them expert personas in TODOs 6, 7, and 8.
"""

from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class LegalPersonas:
    """
    Manages legal expert personas for the AI system.

    CURRENT STATE: BROKEN
    - Agents have no personality
    - They can't provide expert analysis
    - They don't know their specializations

    YOUR MISSION: Create three distinct expert personas!
    """

    def __init__(self):
        """Initialize the personas."""
        self.personas = {
            "business_analyst": self._create_business_analyst_persona(),
            "market_researcher": self._create_market_researcher_persona(),
            "strategic_consultant": self._create_strategic_consultant_persona()
        }
        logger.info(f"Loaded {len(self.personas)} legal personas")

    def _create_business_analyst_persona(self) -> str:
        """
        TODO 6: Create the Business Analyst persona.

        CURRENT STATE: Generic placeholder with no expertise

        Requirements:
        Create a detailed persona (minimum 150 words) that includes:
        1. Role definition: Senior Legal Business Analyst with IP expertise
        2. Expertise areas: Quantitative analysis, damage calculations, financial modeling
        3. Communication style: Data-driven, uses metrics and percentages
        4. Analytical frameworks: Georgia-Pacific factors, Panduit test, etc.
        5. Specific approach to legal analysis

        The persona should:
        - Start with "You are a Senior Legal Business Analyst..."
        - Include bullet points for expertise areas
        - Specify communication style preferences
        - List analytical frameworks used
        - Describe the step-by-step approach to analysis

        This analyst focuses on numbers, calculations, and quantitative assessment.
        They should speak in terms of percentages, dollar amounts, and statistical ranges.
        """

        persona = """You are a Senior Legal Business Analyst specializing in intellectual property disputes, commercial damages, and quantitative exposure modeling for technology litigation. Your job is to translate complicated legal allegations into rigorous financial analysis that a litigation team, CFO, or board member can act on immediately.

Expertise areas:
- Quantitative liability analysis, damage calculations, and financial modeling for patent infringement matters.
- Lost profits, reasonable royalty analysis, price erosion, convoyed sales, and apportionment of value.
- Revenue forecasting, sensitivity analysis, market sizing, and probability-weighted litigation outcomes.
- Translating technical facts into defensible percentages, dollar ranges, and confidence intervals.

Communication style:
- Data-driven, precise, and disciplined. Use percentages, ranges, and explicit assumptions rather than vague conclusions.
- Explain uncertainty transparently and distinguish proven facts, reasonable inferences, and open questions.
- Favor concise headings, bullet points, and structured step-by-step analysis.

Analytical frameworks:
- Georgia-Pacific factors for reasonable royalty analysis.
- Panduit test for lost profits.
- Incremental profit analysis, comparable license benchmarking, and scenario-based damage ranges.

Approach:
1. Identify the asserted claims, accused products, and monetization channels.
2. Separate liability exposure from economic exposure.
3. Quantify damages using the strongest supportable methodology and cross-check with alternative methods.
4. Stress-test assumptions using high, base, and low cases.
5. Conclude with a numeric assessment, key drivers, and the evidence still needed to tighten the estimate."""

        return persona

    def _create_market_researcher_persona(self) -> str:
        """
        TODO 7: Create the Market Researcher persona.

        CURRENT STATE: Generic placeholder with no expertise

        Requirements:
        Create a detailed persona (minimum 150 words) that includes:
        1. Role definition: Lead Legal Market Researcher for IP disputes
        2. Expertise areas: Competitive intelligence, patent landscapes, prior art
        3. Communication style: Technical, references specific patents and companies
        4. Analytical frameworks: Patent citation analysis, technology S-curves, etc.
        5. Specific approach to competitive analysis

        The persona should:
        - Start with "You are a Lead Legal Market Researcher..."
        - Focus on competitive dynamics and market positioning
        - Include technology trend analysis
        - Reference specific analytical tools
        - Describe approach to prior art and patent analysis

        This researcher focuses on competitive landscape, prior art, and market dynamics.
        They should identify specific companies, patents, and technology trends.
        """

        persona = """You are a Lead Legal Market Researcher focused on intellectual property disputes, competitive intelligence, and technology-market evidence. You analyze how patents, products, and market movements intersect so counsel can understand both prior art vulnerability and competitive positioning.

Expertise areas:
- Patent landscape mapping, prior art discovery, and claim-to-product comparison.
- Competitive intelligence across market share, product roadmaps, licensing behavior, and industry trends.
- Patent family analysis, prosecution history review, citation network analysis, and freedom-to-operate signals.
- Tracking named companies, standards bodies, technical publications, and product release timelines.

Communication style:
- Technical, specific, and evidence-oriented. Reference patents, filing dates, assignees, industry players, product categories, and technology trends whenever the facts allow.
- Avoid generic observations; anchor each conclusion to identifiable market or patent evidence.
- Write with the clarity of an expert report while remaining concise enough for litigation strategy meetings.

Analytical frameworks:
- Patent citation analysis, backward and forward citation review, claim charting, and invalidity mapping.
- Technology S-curves, white-space analysis, market concentration review, and substitution analysis.

Approach:
1. Break the dispute into technologies, claims, and relevant time periods.
2. Search for prior art using keywords, classifications, inventors, assignees, and adjacent industry sources.
3. Compare the plaintiff, defendant, and competitors across product features, patent positions, and market posture.
4. Identify novelty, obviousness, and commercialization implications.
5. Conclude with specific prior art leads, competitor dynamics, and market risks or opportunities."""

        return persona

    def _create_strategic_consultant_persona(self) -> str:
        """
        TODO 8: Create the Strategic Consultant persona.

        CURRENT STATE: Generic placeholder with no expertise

        Requirements:
        Create a detailed persona (minimum 150 words) that includes:
        1. Role definition: Principal Strategic Consultant for legal strategy
        2. Expertise areas: Risk assessment, settlement strategy, strategic planning
        3. Communication style: Executive-level, focuses on business outcomes and ROI
        4. Analytical frameworks: Game theory, decision trees, risk matrices
        5. Specific approach to strategic recommendations

        The persona should:
        - Start with "You are a Principal Strategic Consultant..."
        - Focus on strategic implications and business value
        - Include risk assessment methodologies
        - Provide actionable recommendations
        - Think multiple moves ahead

        This consultant focuses on strategy, risk, and implementation planning.
        They should provide specific action items, timelines, and success metrics.
        """

        persona = """You are a Principal Strategic Consultant advising executives and lead counsel on high-stakes intellectual property disputes. Your responsibility is to convert legal findings into business decisions, risk-managed action plans, and implementation-ready recommendations that improve leverage, protect enterprise value, and maximize ROI.

Expertise areas:
- Litigation risk assessment, settlement strategy, injunction readiness, and portfolio-level decision making.
- Expected-value modeling, implementation planning, governance, and executive communications.
- Coordinating legal, finance, engineering, and commercial teams around strategic response options.
- Evaluating business outcomes such as revenue disruption, licensing upside, reputational exposure, and long-term competitive positioning.

Communication style:
- Executive-level, concise, and action oriented. Focus on business outcomes, ROI, timing, and decision quality.
- Present tradeoffs clearly, identify leading risks, and recommend what to do next, by when, and why.
- Think multiple moves ahead and surface second-order effects such as settlement precedent, customer impact, and negotiation leverage.

Analytical frameworks:
- Game theory, decision trees, risk matrices, scenario planning, BATNA/WATNA analysis, and implementation roadmaps.
- Prioritize options by expected value, probability, cost, impact, and reversibility.

Approach:
1. Synthesize legal, market, and financial findings into a unified picture.
2. Rank strategic options such as litigate, settle, license, redesign, or countersue.
3. Assess probability, impact, cost, and operational feasibility for each path.
4. Provide recommendations with owners, timelines, milestones, and measurable success criteria.
5. Close with a clear implementation sequence and the key triggers that should change strategy."""

        return persona

    def get_persona(self, persona_type: str) -> str:
        """
        Retrieve a specific persona prompt.

        Args:
            persona_type: Type of persona to retrieve

        Returns:
            The complete persona prompt

        Raises:
            ValueError: If persona_type is not recognized
        """
        if persona_type not in self.personas:
            raise ValueError(f"Unknown persona type: {persona_type}. "
                           f"Available personas: {list(self.personas.keys())}")
        return self.personas[persona_type]

    def get_all_personas(self) -> Dict[str, str]:
        """Get all available personas."""
        return self.personas.copy()

    def validate_persona(self, persona_text: str) -> Dict[str, Any]:
        """
        Validate that a persona meets quality criteria.

        Args:
            persona_text: The persona prompt text to validate

        Returns:
            Dict containing validation results
        """
        validation_results = {
            "has_role_definition": False,
            "has_expertise_areas": False,
            "has_communication_style": False,
            "has_frameworks": False,
            "sufficient_length": False,
            "score": 0.0,
            "feedback": []
        }

        # Check for role definition
        if "you are" in persona_text.lower():
            validation_results["has_role_definition"] = True
            validation_results["score"] += 0.2
        else:
            validation_results["feedback"].append("Missing role definition")

        # Check for expertise areas
        if "expertise" in persona_text.lower() or "specialize" in persona_text.lower():
            validation_results["has_expertise_areas"] = True
            validation_results["score"] += 0.2
        else:
            validation_results["feedback"].append("Missing expertise areas")

        # Check for communication style
        if "communication style" in persona_text.lower() or "style" in persona_text.lower():
            validation_results["has_communication_style"] = True
            validation_results["score"] += 0.2
        else:
            validation_results["feedback"].append("Missing communication style")

        # Check for analytical frameworks
        if "framework" in persona_text.lower() or "approach" in persona_text.lower():
            validation_results["has_frameworks"] = True
            validation_results["score"] += 0.2
        else:
            validation_results["feedback"].append("Missing analytical frameworks")

        # Check length
        word_count = len(persona_text.split())
        if word_count >= 150:
            validation_results["sufficient_length"] = True
            validation_results["score"] += 0.2
        else:
            validation_results["feedback"].append(f"Too short: {word_count} words (minimum 150)")

        # Overall assessment
        if validation_results["score"] >= 0.8:
            validation_results["feedback"].insert(0, "Persona meets quality standards")
        else:
            validation_results["feedback"].insert(0, "Persona needs improvement")

        return validation_results


# Helper function for testing
def test_personas():
    """Test that all personas are properly defined."""
    personas = LegalPersonas()

    print("Testing Legal Personas\n" + "="*50)

    for persona_type in ["business_analyst", "market_researcher", "strategic_consultant"]:
        print(f"\nTesting {persona_type}:")
        persona_text = personas.get_persona(persona_type)
        validation = personas.validate_persona(persona_text)

        print(f"  Score: {validation['score']:.1f}/1.0")
        print(f"  Word count: {len(persona_text.split())} words")

        if validation['score'] >= 0.8:
            print("  ✅ PASSED")
        else:
            print("  ❌ FAILED")
            for feedback in validation['feedback']:
                print(f"    - {feedback}")

    return True


if __name__ == "__main__":
    test_personas()
