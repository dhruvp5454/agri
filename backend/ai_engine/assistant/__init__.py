"""AI farming assistant support: OpenAI-compatible provider + offline knowledge base.

Imported explicitly (nothing re-exported eagerly):

    provider.py   optional external chat model (stdlib urllib only, no extra deps)
    knowledge.py  curated offline Q&A used when no API key is configured

`assistant.views` decides which one answers and labels the answer honestly with
`mode: "ai" | "fallback"`.
"""

__all__ = ["knowledge", "provider"]
