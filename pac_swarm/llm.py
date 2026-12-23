"""Local model access. Each agent can use a different model, and every call is recorded."""
from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from .local_only import endpoint

T = TypeVar("T", bound=BaseModel)


class ModelError(RuntimeError):
    pass


class ChatModel(Protocol):
    label: str

    def ask(self, role: str, system: str, user: str, schema: dict | None, temperature: float = 0) -> str: ...


class LocalModel:
    """A model served by Ollama on this machine. There is deliberately no hosted option."""

    def __init__(self, name: str) -> None:
        self.name = name.removeprefix("ollama:")
        self.label = f"ollama:{self.name}"

    def ask(self, role: str, system: str, user: str, schema: dict | None, temperature: float = 0) -> str:
        from langchain_ollama import ChatOllama

        if schema:
            schema = all_required(schema)
            user += "\n\nReply with JSON only, matching this schema:\n" + json.dumps(schema)
        extra = {"format": schema} if schema else {}
        chat = ChatOllama(model=self.name, base_url=endpoint(), temperature=temperature, num_ctx=16384,
                          client_kwargs={"trust_env": False}, **extra)
        try:
            return chat.invoke([("system", system), ("human", user)]).text
        except Exception as exc:  # the server stopped, or the model does not fit in memory
            raise ModelError(f"{self.label} did not answer: {exc}") from exc


class ReplayModel:
    """Serves recorded answers so a run can be repeated without a model.

    Only the model answers are replayed. OPA still runs for real.
    """

    def __init__(self, transcript: str | Path) -> None:
        self.label = f"replay:{Path(transcript).name}"
        self._answers: dict[str, deque[str]] = defaultdict(deque)
        for line in Path(transcript).read_text().splitlines():
            if line.strip():
                entry = json.loads(line)
                self._answers[entry["role"]].append(entry["answer"])

    def ask(self, role: str, system: str, user: str, schema: dict | None, temperature: float = 0) -> str:
        if not self._answers[role]:
            raise ModelError(f"The transcript has no more answers for {role}")
        return self._answers[role].popleft()


class Desk:
    """Routes each agent to its model and keeps the transcript."""

    def __init__(self, models: dict[str, ChatModel], transcript: Path, attempts: int = 3) -> None:
        self.models, self.transcript, self.attempts = models, transcript, attempts

    def text(self, role: str, system: str, user: str, schema: dict | None = None, temperature: float = 0) -> str:
        model = self.models[role]
        answer = model.ask(role, system, user, schema, temperature)
        with self.transcript.open("a") as fh:
            fh.write(json.dumps({"role": role, "model": model.label, "prompt": user, "answer": answer}) + "\n")
        return answer

    def structured(self, role: str, system: str, user: str, schema: type[T], check=None) -> T:
        """Ask for JSON, validate it, and send validation errors back to the model."""
        prompt, problem = user, ""
        for _ in range(self.attempts):
            answer = self.text(role, system, prompt, schema.model_json_schema())
            try:
                parsed = schema.model_validate_json(strip_fence(answer))
                if check:
                    check(parsed)
                return parsed
            except (ValidationError, ValueError) as exc:
                problem = str(exc)
                prompt = (f"{user}\n\nYour previous answer:\n{answer}\n\nIt was rejected:\n{problem}\n"
                          "Correct that point, keep the rest, and answer again.")
        raise ModelError(f"{role} gave no valid answer in {self.attempts} attempts. Last problem: {problem}")


def all_required(schema):
    """Make the model fill in every field, so that it cannot skip its reasoning."""
    if isinstance(schema, list):
        return [all_required(x) for x in schema]
    if not isinstance(schema, dict):
        return schema
    out = {k: all_required(v) for k, v in schema.items() if k != "default"}
    if isinstance(out.get("properties"), dict):
        out["required"] = list(out["properties"])
    return out


def strip_fence(text: str) -> str:
    """Return the contents of the first code fence, or the whole text."""
    match = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", text, re.S)
    return (match.group(1) if match else text).strip()
