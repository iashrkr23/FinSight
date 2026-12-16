from typing import Any, Optional

from pydantic import BaseModel, Field


class CopilotMessage(BaseModel):
    role: str
    content: str


class CopilotQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1500)
    history: list[CopilotMessage] = Field(default_factory=list)


class ToolExecutionRecord(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    result_summary: dict[str, Any]


class CopilotQueryResponse(BaseModel):
    answer: str
    mode: str  # 'openai' | 'gemini' | 'local_tool_engine'
    tools_used: list[ToolExecutionRecord]
    factual_basis: list[str]
    hypothetical_or_forecast_notes: list[str]
    suggested_followups: list[str]
