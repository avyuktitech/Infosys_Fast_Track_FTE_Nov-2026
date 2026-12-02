"""Settings, demo users and policy limits for PayGuard."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)


class Settings:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    api_key = os.getenv("AZURE_OPENAI_API_KEY", "")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT") or os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
    force_offline = os.getenv("PAYGUARD_OFFLINE", "0") == "1"

    max_investigation_steps = 4      # reasoning-loop budget
    daily_limit_inr = 1_000_000      # per-requester daily payment limit

    @property
    def llm_enabled(self) -> bool:
        return not self.force_offline and bool(self.endpoint and self.api_key and self.deployment)


settings = Settings()

# Demo users. In production these come from your identity provider (SSO / RBAC).
USERS = [
    {"id": "kiran", "name": "Kiran Rao", "role": "Payments Maker", "can_approve": False},
    {"id": "asha", "name": "Asha Menon", "role": "Checker", "can_approve": True},
    {"id": "rahul", "name": "Rahul Verma", "role": "Checker", "can_approve": True},
    {"id": "meera", "name": "Meera Iyer", "role": "Treasury Head", "can_approve": True},
]
USER_BY_ID = {u["id"]: u for u in USERS}
