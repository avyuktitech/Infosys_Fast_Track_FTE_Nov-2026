"""Tool guardrail: enforces the agent identity's policy on EVERY tool call, outside the model."""
import re

from identity.identity_config import load_security_config


def check_tool_call(tool: str, args: dict, requester_id: str):
    """Return (allowed, reason). requester_id is the employee the agent is acting for."""
    cfg = load_security_config()["tools"]

    # 1. Allowlist: least privilege for this agent identity
    if tool not in cfg["allowed"]:
        return False, f"tool '{tool}' is not allowed for this agent"

    # 2. Argument validation
    employee_id = args.get("employee_id")
    if employee_id is not None and not re.fullmatch(cfg["employee_id_format"], str(employee_id)):
        return False, f"invalid employee_id '{employee_id}'"

    # 3. Self-service only: an employee can act only on their own record
    if tool in cfg["self_only"] and employee_id != requester_id:
        return False, f"'{tool}' is limited to the requester's own record ({requester_id})"

    # 4. Business limits
    max_days = cfg["limits"].get(tool, {}).get("max_days")
    if max_days is not None:
        days = args.get("days")
        if isinstance(days, float) and days.is_integer():
            days = int(days)
        if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > max_days:
            return False, f"days={args.get('days')} outside allowed range 1 to {max_days}"

    return True, None
