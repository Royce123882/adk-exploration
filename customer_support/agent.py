"""Customer support agent entry point.

ADK discovers this package and loads `root_agent` when you run
`adk run customer_support` or `adk web .`.
"""

from google.adk import Agent

from .prompts import SUPPORT_INSTRUCTION
from .tools import create_support_ticket, escalate_to_human, search_knowledge_base

root_agent = Agent(
    name="customer_support",
    model="gemini-2.5-flash",
    description="A customer support assistant for an online store.",
    instruction=SUPPORT_INSTRUCTION,
    tools=[search_knowledge_base, create_support_ticket, escalate_to_human],
)
