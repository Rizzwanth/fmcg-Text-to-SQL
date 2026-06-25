"""
src/agent.py
============
Orchestration layer: NL question -> SQL -> execution -> validation -> NL answer.

Flow (matches the architecture slide in the deck):
  User Intent -> LangChain Orchestration -> SQL Generation -> Supabase (Postgres)
              -> Result Validation -> Final NL Answer

LLM: Google Gemini, via langchain-google-genai. Requires GOOGLE_API_KEY
(your Gemini API key from Google AI Studio) to be set in the environment.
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
    """Lazily build the Gemini chat model so importing this module never
    requires an API key to be present (useful for tests / running the
    validator alone, which don't touch the LLM at all)."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is not set. Copy .env.example to .env and add "
            "your Gemini API key from https://aistudio.google.com/apikey"
        )

    return ChatGoogleGenerativeAI(
        model=os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite"),
        google_api_key=api_key,
        temperature=0,
    )


from tenacity import retry, stop_after_attempt, wait_exponential

def _extract_text(content) -> str:
    """Safely extract text from LangChain's response.content, which can be a string or a list."""
    if isinstance(content, list):
        # Join text from all blocks if it's a list of dictionaries
        return "".join([block.get("text", "") if isinstance(block, dict) else str(block) for block in content]).strip()
    return str(content).strip()

# Retries up to 3 times. Waits 2s, then 4s, then gives up if it's still failing.
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _generate_sql(llm, question: str) -> str:
    messages = [
        ("system", prompts.SQL_GENERATION_SYSTEM_PROMPT),
        ("human", prompts.build_sql_prompt(question)),
    ]
    response = llm.invoke(messages)
    return _extract_text(response.content)

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _synthesize_answer(llm, question: str, sql: str, df: pd.DataFrame) -> str:
    result_markdown = df.head(50).to_markdown(index=False) if not df.empty else "(no rows returned)"
    messages = [
        ("system", prompts.ANSWER_SYNTHESIS_SYSTEM_PROMPT),
        ("human", prompts.build_answer_prompt(question, sql, result_markdown)),
    ]
    response = llm.invoke(messages)
    return _extract_text(response.content)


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
