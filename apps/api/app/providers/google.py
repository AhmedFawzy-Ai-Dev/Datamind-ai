"""Google Gemini provider (LangChain `langchain-google-genai`).

Imported lazily so the base system (and mocked tests) do not require the Google
packages. Install the extra to use it:  pip install "langchain-google-genai>=2"
"""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from app.providers.base import ChatResult, LLMProvider, StructuredResult

T = TypeVar("T", bound=BaseModel)


class GoogleProvider(LLMProvider):
    name = "google"

    def __init__(
        self, *, model: str, api_key: str, timeout: int = 60, max_retries: int = 4
    ) -> None:
        if not model:
            raise ValueError(
                "LLM_MODEL must be set for the Google provider (no hardcoded model id)."
            )
        if not api_key:
            raise ValueError("GOOGLE_API_KEY is required for the Google provider.")
        self.model = model
        self._api_key = api_key
        self._timeout = timeout
        self._max_retries = max_retries
        self._llm = None  # built lazily

    def _client(self):
        if self._llm is None:
            from langchain_google_genai import ChatGoogleGenerativeAI  # lazy import

            self._llm = ChatGoogleGenerativeAI(
                model=self.model,
                google_api_key=self._api_key,
                timeout=self._timeout,
                max_retries=self._max_retries,
            )
        return self._llm

    @staticmethod
    def _usage_from(raw) -> tuple[int, int]:
        meta = getattr(raw, "usage_metadata", None) or {}
        return int(meta.get("input_tokens", 0)), int(meta.get("output_tokens", 0))

    def structured(
        self, *, purpose: str, system: str, user: str, schema: type[T]
    ) -> StructuredResult[T]:
        llm = self._client().with_structured_output(schema, include_raw=True)
        out = llm.invoke([("system", system), ("human", user)])
        value = out["parsed"]
        in_tok, out_tok = self._usage_from(out.get("raw"))
        return StructuredResult(value=value, usage=self._usage(in_tok, out_tok))

    def chat(self, *, purpose: str, system: str, user: str) -> ChatResult:
        raw = self._client().invoke([("system", system), ("human", user)])
        in_tok, out_tok = self._usage_from(raw)
        text = raw.content if isinstance(raw.content, str) else str(raw.content)
        return ChatResult(text=text, usage=self._usage(in_tok, out_tok))

    def embed(self, texts: list[str]) -> list[list[float]]:  # pragma: no cover - Phase 3
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        emb = GoogleGenerativeAIEmbeddings(model=self.model, google_api_key=self._api_key)
        return emb.embed_documents(texts)
