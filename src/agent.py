"""
src/agent.py
============
Orchestration layer: NL question -> SQL -> execution -> validation -> NL answer.

Flow (matches the architecture slide in the deck):
  User Intent -> LangChain Orchestration -> SQL Generation -> Supabase (Postgres)
              -> Result Validation -> Final NL Answer

Supports either Anthropic (Claude) or OpenAI (GPT-4o) as the underlying LLM,
selected via LLM_PROVIDER in the environment. Defaults to Anthropic.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import pandas as pd

from src import db, prompts
from src.validator import ValidationResult, validate


@dataclass
class AgentResponse:
    question: str
    sql: str
    data: pd.DataFrame
    answer: str
    validation: ValidationResult
    needs_clarification: bool = False


def _get_llm():
    """Lazily build the chat model so importing this module never requires
    API keys to be present (useful for tests / running the validator alone)."""
    provider = os.environ.get("LLM_PROVIDER", "anthropic").lower()

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
            temperature=0,
        )
    elif provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o"),
            temperature=0,
        )
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")


def _generate_sql(llm, question: str) -> str:
    messages = [
        ("system", prompts.SQL_GENERATION_SYSTEM_PROMPT),
        ("human", prompts.build_sql_prompt(question)),
    ]
    response = llm.invoke(messages)
    return response.content.strip()


def _synthesize_answer(llm, question: str, sql: str, df: pd.DataFrame) -> str:
    result_markdown = df.head(50).to_markdown(index=False) if not df.empty else "(no rows returned)"
    messages = [
        ("system", prompts.ANSWER_SYNTHESIS_SYSTEM_PROMPT),
        ("human", prompts.build_answer_prompt(question, sql, result_markdown)),
    ]
    response = llm.invoke(messages)
    return response.content.strip()


def ask(question: str) -> AgentResponse:
    """Run one full turn of the agent for a single user question."""
    llm = _get_llm()

    raw_sql = _generate_sql(llm, question)

    if raw_sql.upper().startswith("CLARIFY:"):
        clarification = raw_sql.split(":", 1)[1].strip()
        return AgentResponse(
            question=question,
            sql="",
            data=pd.DataFrame(),
            answer=clarification,
            validation=ValidationResult(ok=True),
            needs_clarification=True,
        )

    try:
        df = db.run_query(raw_sql)
    except db.UnsafeSQLError as e:
        return AgentResponse(
            question=question,
            sql=raw_sql,
            data=pd.DataFrame(),
            answer=f"I generated a query that failed a safety check and was blocked: {e}",
            validation=ValidationResult(ok=False, errors=[str(e)]),
        )

    validation = validate(raw_sql, df)
    answer = _synthesize_answer(llm, question, raw_sql, df)

    if validation.warnings:
        answer += "\n\n_Validator notes: " + " ".join(validation.warnings) + "_"

    return AgentResponse(
        question=question,
        sql=raw_sql,
        data=df,
        answer=answer,
        validation=validation,
    )
