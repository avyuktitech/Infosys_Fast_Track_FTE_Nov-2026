"""Agent identity: loads security config and signs the agent in with its own Entra identity."""
import base64
import json
import os
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "config" / "security-config.json"
SCOPE = "https://cognitiveservices.azure.com/.default"


@lru_cache(maxsize=1)
def load_security_config() -> dict:
    with CONFIG_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def get_agent_name() -> str:
    return os.getenv("AGENT_NAME") or load_security_config()["agent"]["name"]


def _load_env() -> None:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")


def get_deployment() -> str:
    _load_env()
    return os.getenv("AZURE_OPENAI_DEPLOYMENT", "model-router")


def get_credential():
    """The agent's own service principal. No shared API key is used anywhere."""
    from azure.identity import ClientSecretCredential
    _load_env()
    return ClientSecretCredential(
        tenant_id=os.environ["AGENT_TENANT_ID"],
        client_id=os.environ["AGENT_CLIENT_ID"],
        client_secret=os.environ["AGENT_CLIENT_SECRET"],
    )


def get_client():
    from azure.identity import get_bearer_token_provider
    from openai import AzureOpenAI
    _load_env()
    token_provider = get_bearer_token_provider(get_credential(), SCOPE)
    return AzureOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        azure_ad_token_provider=token_provider,
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
    )


def describe_identity() -> dict:
    """Decode the agent's access token so the demo can show WHO is calling."""
    token = get_credential().get_token(SCOPE).token
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    claims = json.loads(base64.urlsafe_b64decode(payload))
    return {
        "agent_name": get_agent_name(),
        "app_id": claims.get("appid") or claims.get("azp"),
        "tenant_id": claims.get("tid"),
        "object_id": claims.get("oid"),
        "audience": claims.get("aud"),
    }


if __name__ == "__main__":
    # Run:  python -m identity.identity_config
    for key, value in describe_identity().items():
        print(f"{key:12}: {value}")
    reply = get_client().chat.completions.create(
        model=get_deployment(),
        messages=[{"role": "user", "content": "Reply with the single word: ready"}],
    )
    print("model reply :", reply.choices[0].message.content)
