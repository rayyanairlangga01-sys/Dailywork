import httpx
from app.config import settings

async def ask_ai(prompt: str, system: str = "You are Daily work, a helpful student assistant. Reply in Indonesian.") -> str:
    if not settings.ai_base_url or not settings.ai_api_key:
        return "AI belum dikonfigurasi. Tambahkan AI_BASE_URL, AI_API_KEY, dan AI_MODEL ke .env. Saya tetap dapat membantu dengan fitur lokal."
    endpoint = settings.ai_base_url.rstrip("/") + "/chat/completions"
    payload = {"model": settings.ai_model, "messages":[{"role":"system","content":system},{"role":"user","content":prompt}]}
    async with httpx.AsyncClient(timeout=45) as client:
        response = await client.post(endpoint, json=payload, headers={"Authorization":f"Bearer {settings.ai_api_key}"})
        response.raise_for_status()
        data = response.json()
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("AI provider response has no choices")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    answer = message.get("content") if isinstance(message, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("AI provider response has no text answer")
    return answer.strip()
