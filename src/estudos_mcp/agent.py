from __future__ import annotations

import json
import os
from typing import Any

import requests
from dotenv import load_dotenv

from .models import ChatMessage, DataSourceProfile
from .prompting import load_prompt


GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


load_dotenv()


def build_agent_context(profile: DataSourceProfile) -> str:
    return json.dumps(profile.model_dump(), ensure_ascii=False, indent=2)


def _build_messages(
    user_question: str,
    profile: DataSourceProfile,
    history: list[ChatMessage],
) -> list[dict[str, str]]:
    system_prompt = load_prompt("analysis_agent_system.md")
    instructions_prompt = load_prompt("analysis_agent_output_contract.md")
    dataset_context = build_agent_context(profile)

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "system",
            "content": (
                "Contexto estruturado da base atualmente carregada:\n\n"
                f"{dataset_context}\n\n"
                "Siga tambem este contrato de resposta:\n\n"
                f"{instructions_prompt}"
            ),
        },
    ]

    for message in history:
        messages.append({"role": message.role, "content": message.content})

    messages.append({"role": "user", "content": user_question})
    return messages


def ask_analysis_agent(
    user_question: str,
    profile: DataSourceProfile,
    history: list[ChatMessage] | None = None,
    model_name: str | None = None,
) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Defina GROQ_API_KEY no ambiente antes de usar o agente.")

    payload: dict[str, Any] = {
        "model": model_name or os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL),
        "temperature": 0.2,
        "messages": _build_messages(user_question, profile, history or []),
    }

    response = requests.post(
        GROQ_API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )
    response.raise_for_status()
    response_json = response.json()

    choices = response_json.get("choices", [])
    if not choices:
        raise ValueError("A resposta da Groq nao trouxe escolhas de completions.")

    return choices[0]["message"]["content"].strip()