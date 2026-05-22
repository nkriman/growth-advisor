"""Central model configuration.

One knob. Defaults to the cheapest Claude model (Haiku 4.5) so iterating on the
eval harness does not burn budget. Swap to a stronger model for a production
deployment -- nothing else changes.
"""

# Cheapest Anthropic model. Used for the agent, claim extraction, and the
# DeepEval L3 judge alike.
ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"

# pydantic-ai model-string form.
AGENT_MODEL = f"anthropic:{ANTHROPIC_MODEL}"
