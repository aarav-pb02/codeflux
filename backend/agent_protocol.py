"""Bounded public actions returned by actual coding providers; no shell authority."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .workspace_manager import FileChange
from .safe_files import editable


def context_path(value):
    path = editable(value)
    if any(part.lower() in ('.aws','.azure','.ssh','.codex','.claude') for part in path.parts) or path.name.lower() in ('auth.json','credentials','credentials.json','secrets.json','token.json'):
        raise ValueError('Credential files cannot be sent to providers')
    return path


class RealOptions(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    max_turns: int = Field(default=6, ge=1, le=12, strict=True)
    max_tokens: int = Field(default=100000, ge=1000, le=500000, strict=True)
    timeout_seconds: int = Field(default=300, ge=10, le=1800, strict=True)
    response_timeout: int = Field(default=60, ge=1, le=300, strict=True)
    max_delegations: int = Field(default=2, ge=0, le=3, strict=True)
    context_paths: list[str] = Field(default_factory=list, max_length=12)


class PublicMessage(BaseModel):
    model_config = ConfigDict(extra='forbid')
    recipient: str = Field(min_length=1, max_length=100)
    type: Literal['direct', 'question', 'reply', 'handoff']
    content: str = Field(min_length=1, max_length=4000)
    correlation_id: str | None


class Delegation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    agent_id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=3000)
    capability: str = Field(pattern=r'^[a-z][a-z0-9_-]{0,39}$')


class AgentTurn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['continue', 'complete']
    summary: str = Field(min_length=1, max_length=4000)
    files: list[FileChange] = Field(max_length=12)
    messages: list[PublicMessage] = Field(max_length=8)
    delegations: list[Delegation] = Field(max_length=3)
    wait_for_message: bool


def strict_schema():
    schema = AgentTurn.model_json_schema()
    # Codex structured output requires every property to be required.
    def visit(node):
        if isinstance(node, dict):
            if node.get('type') == 'object':
                node['additionalProperties'] = False
                node['required'] = list(node.get('properties', {}))
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)
    visit(schema)
    return schema
