from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from modules.api.ai_config import (
    get_platform_ai_defaults,
    save_platform_ai_defaults,
    validate_platform_ai_defaults,
)
from modules.api.auth import get_current_user
from modules.api.database import get_db
from modules.api.models import User
from modules.api.schemas import PlatformAIConfigResponse, PlatformAIConfigUpdate
from modules.config import AIConfigError

router = APIRouter(prefix="/api/admin/ai-config", tags=["admin", "ai-config"])


def _require_admin(user: User) -> None:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")


@router.get("", response_model=PlatformAIConfigResponse)
def get_ai_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(user)
    return {
        **get_platform_ai_defaults(db),
        "user_preferences_deferred": True,
    }


@router.patch("", response_model=PlatformAIConfigResponse)
def update_ai_config(
    body: PlatformAIConfigUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(user)
    current = get_platform_ai_defaults(db)
    updated = {
        **current,
        **body.model_dump(exclude_none=True),
    }
    try:
        validated = validate_platform_ai_defaults(updated)
    except AIConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    save_platform_ai_defaults(db, validated)
    return {
        **validated,
        "user_preferences_deferred": True,
    }
