# Lab 5 - Agent Security: Identity and Runtime Guardrails

An HR assistant agent that signs in with its own Microsoft Entra identity (no shared API key)
and is protected by runtime guardrails on input, tool calls and output.

## Flow
user prompt -> input guardrail -> model (agent's Entra token) -> tool guardrail -> tool -> output guardrail -> audit log

## Setup
1. Create the agent identity and give it least privilege:
   az ad sp create-for-rbac --name hr-assistant-01
   az role assignment create --assignee <APP_ID> --role "Cognitive Services OpenAI User" --scope <AZURE_OPENAI_RESOURCE_ID>
2. Create a .env file in the project root:
   AGENT_NAME=hr-assistant-01
   AGENT_TENANT_ID=<tenant>
   AGENT_CLIENT_ID=<appId>
   AGENT_CLIENT_SECRET=<password>
   AZURE_OPENAI_ENDPOINT=https://<name>.openai.azure.com/
   AZURE_OPENAI_DEPLOYMENT=<model-router deployment name>
   AZURE_OPENAI_API_VERSION=2024-10-21
3. Install dependencies in your venv:
   pip install -r requirements.txt

## Run (from the project root)
- Prove the agent identity:   python -m identity.identity_config
- Offline guardrail tests:    python -m pytest -v
- Live demo:                  python -m agents.hr_assistant
- Audit trail:                logs/audit.jsonl

## Where to change the policy
Everything is in config/security-config.json: allowed tools, leave-day limit, injection patterns,
blocked keywords, PII patterns. No code change needed.
