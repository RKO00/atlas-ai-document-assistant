"""Local embeddings and opt-in cloud generation."""
import httpx
from app import config

class ProviderError(Exception):
    pass

async def embed(texts):
    vectors = []
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            for i in range(0, len(texts), 12):
                r = await client.post(config.OLLAMA_BASE+"/api/embed", json={
                    "model":config.EMBED_MODEL, "input":texts[i:i+12]})
                r.raise_for_status()
                vectors.extend(r.json()["embeddings"])
        if len(vectors) != len(texts):
            raise ValueError("Embedding count mismatch")
        return vectors
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise ProviderError("Local embeddings failed. Start Ollama and run: ollama pull "+config.EMBED_MODEL) from exc

async def generate(messages, provider):
    if provider == "openrouter" and not config.OPENROUTER_KEY:
        raise ProviderError("OpenRouter key is missing in .env.")
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            if provider == "ollama":
                r = await client.post(config.OLLAMA_BASE+"/api/chat", json={
                    "model":config.CHAT_MODEL,"messages":messages,"stream":False,
                    "options":{"temperature":0.1}})
                r.raise_for_status()
                answer = r.json()["message"]["content"]
            else:
                r = await client.post("https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization":"Bearer "+config.OPENROUTER_KEY},
                    json={"model":config.OPENROUTER_MODEL,"messages":messages,"temperature":0.1})
                r.raise_for_status()
                answer = r.json()["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip():
            raise ValueError("Empty response")
        return answer
    except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError) as exc:
        raise ProviderError(f"{provider} generation failed. Check model, connection and credentials.") from exc
