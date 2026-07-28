import os
from openai import AsyncOpenAI

_client = None


def get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _client


async def run_with_web_search(prompt: str) -> str:
    client = get_client()
    model = os.environ.get("OPENAI_MODEL", "gpt-5.5")
    response = await client.responses.create(
        model=model,
        tools=[{"type": "web_search"}],
        input=prompt,
    )
    return response.output_text
