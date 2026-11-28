from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from app.deps import current_user
from app.models import User
from app.services.assistant import ask_ai
import httpx

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

class Ask(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Prompt cannot be blank")
        return value

@router.post("/ask")
async def ask(payload: Ask, user: User = Depends(current_user)):
    try:
        answer = await ask_ai(payload.prompt.strip())
        return {"answer": answer}
    except httpx.TimeoutException:
        raise HTTPException(504, "AI service timed out. Try again shortly.")
    except httpx.HTTPStatusError:
        raise HTTPException(502, "AI provider returned an error. Check provider configuration.")
    except (httpx.RequestError, KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(502, "AI service is unavailable or returned an invalid response.")
