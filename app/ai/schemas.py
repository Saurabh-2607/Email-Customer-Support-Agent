from typing import Literal

from pydantic import BaseModel, Field

Section = Literal[
    "services-and-pricing",
    "process-and-onboarding",
    "billing-and-contracts",
    "support-and-maintenance",
    "other",
]


class Classification(BaseModel):
    section: Section
    language: str = Field(description="Language of the latest customer message, e.g. English")
    needs_human: bool = Field(description="True when an always-escalate rule applies")
    reason: str = Field(description="One sentence explaining the classification")
    acknowledgement: str = Field(
        description="Short note to the customer, in their language, that a colleague replies"
    )


class Issue(BaseModel):
    category: Literal["bug-report", "quote-request", "billing", "maintenance"]
    project_name: str | None = None
    url_or_screen: str | None = None
    days_since_launch: int | None = None
    has_details: bool = Field(
        default=False,
        description="True when the client provided what happened, what they expected, and URL/screen",
    )


class AgentReply(BaseModel):
    action: Literal["reply", "escalate"]
    reply: str = Field(description="The email to the customer, plain text")
    reasoning: str = Field(description="Which knowledge base entries you used, and why")
    enough_information: bool = Field(description="True when the knowledge base answers the question")
    promises_an_action: bool = Field(
        description="True when the reply promises a refund, discount, delivery date, custom quote, or call"
    )
    issue: Issue | None = Field(
        default=None, description="Fill in when the client reports a bug or requests a quote"
    )


class Decision(BaseModel):
    action: Literal["reply", "escalate"]
    section: str
    reply: str
    reason: str
    proposed_action: str | None = None
