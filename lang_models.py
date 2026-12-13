import time
from typing import Any, Optional, Type, TypeVar

from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from json_utils import extract_json

T = TypeVar("T", bound=BaseModel)


def _extract_text_content(content: Any) -> str:
    """Normalize LangChain AIMessage content into a plain string."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and "text" in block:
                parts.append(str(block["text"]))
        return "".join(parts)
    return str(content) if content is not None else ""


class LangModel:
    """Shared LangChain runnable wrapper with retries and optional structured output."""

    def __init__(
        self,
        client: Any,
        max_attempts: int = 3,
        wait_times: Optional[list[int]] = None,
    ):
        self.client = client
        self.max_attempts = max_attempts
        self.wait_times = wait_times or [5, 15, 30]

    @staticmethod
    def _build_prompt(system_prompt: str, human_prompt: str) -> ChatPromptTemplate:
        # Use SystemMessage directly so literal JSON braces in system instructions
        # are never parsed as LangChain template placeholders.
        return ChatPromptTemplate.from_messages(
            [
                SystemMessage(content=system_prompt),
                ("human", human_prompt),
            ]
        )

    def _sleep_before_retry(self, attempt: int) -> None:
        idx = min(attempt - 1, len(self.wait_times) - 1)
        wait_seconds = self.wait_times[idx]
        print(f"Retrying in {wait_seconds} seconds...")
        time.sleep(wait_seconds)

    def generate(
        self,
        system_prompt: Optional[str] = None,
        human_prompt: str = "",
        args: Optional[dict[str, Any]] = None,
        *,
        system_promt: Optional[str] = None,
    ) -> str:
        """Invoke the LangChain model and return raw text content."""
        resolved_system = system_prompt if system_prompt is not None else (system_promt or "")
        prompt = self._build_prompt(resolved_system, human_prompt)
        chain = prompt | self.client
        payload = args or {}

        for attempt in range(1, self.max_attempts + 1):
            try:
                response = chain.invoke(payload)
                text = _extract_text_content(getattr(response, "content", response))
                if not text or not text.strip():
                    raise ValueError("Model returned an empty response.")
                return text
            except Exception as error:
                print(f"Attempt {attempt}/{self.max_attempts} failed: {error}")
                if attempt < self.max_attempts:
                    self._sleep_before_retry(attempt)
                else:
                    raise RuntimeError(
                        f"Model generation failed after {self.max_attempts} attempts."
                    ) from error

        raise RuntimeError("Model generation exhausted all attempts.")

    def generate_structured(
        self,
        system_prompt: str,
        human_prompt: str,
        args: Optional[dict[str, Any]],
        schema: Type[T],
    ) -> T:
        """Invoke the model with structured output, falling back to JSON extraction."""
        prompt = self._build_prompt(system_prompt, human_prompt)
        payload = args or {}

        for attempt in range(1, self.max_attempts + 1):
            try:
                structured_llm = self.client.with_structured_output(schema)
                chain = prompt | structured_llm
                result = chain.invoke(payload)
                if isinstance(result, schema):
                    return result
                if isinstance(result, dict):
                    return schema.model_validate(result)
                raise ValueError(f"Unexpected structured output type: {type(result)}")
            except Exception as structured_error:
                # Fall back to raw text + extract_json in case the provider rejects
                # strict JSON schema enforcement or wraps JSON in markdown.
                try:
                    raw_chain = prompt | self.client
                    raw_response = raw_chain.invoke(payload)
                    raw_text = _extract_text_content(
                        getattr(raw_response, "content", raw_response)
                    )
                    parsed = extract_json(raw_text)
                    return schema.model_validate(parsed)
                except Exception:
                    print(
                        f"Structured attempt {attempt}/{self.max_attempts} failed: "
                        f"{structured_error}"
                    )
                    if attempt < self.max_attempts:
                        self._sleep_before_retry(attempt)
                    else:
                        raise RuntimeError(
                            f"Structured generation failed after {self.max_attempts} attempts."
                        ) from structured_error

        raise RuntimeError("Structured generation exhausted all attempts.")
