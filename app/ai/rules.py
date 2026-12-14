from app.ai.schemas import Issue

# Steps where the reply goes to the client, because they have to send details first.
CUSTOMER_STEPS = {"ask-details"}


def resolve_issue(issue: Issue) -> str:
    """Decide the next step for a reported issue or request. The model reports, Python decides."""
    step = next_step(issue)
    if step not in CUSTOMER_STEPS | {"escalate"} and not issue.project_name:
        return "ask-details"
    return step


def next_step(issue: Issue) -> str:
    if issue.category == "bug-report":
        if not issue.has_details or not issue.url_or_screen:
            return "ask-details"
        if issue.days_since_launch is not None and issue.days_since_launch <= 30:
            return "warranty-fix"
        return "maintenance-or-hourly"
    if issue.category == "quote-request":
        return "escalate"
    if issue.category == "maintenance":
        return "maintenance-retainer"
    return "escalate"
