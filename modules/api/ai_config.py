"""Platform-level AI configuration helpers."""

from sqlalchemy.orm import Session

from modules.api.models import PlatformSetting
from modules.config import (
    AI_MODEL_CRITICAL,
    AI_MODEL_DISCOVERY,
    AI_MODEL_LIGHT,
    AI_MODEL_REASONING,
    AI_PROVIDER,
    resolve_scan_ai_settings,
    validate_scan_ai_configuration,
)

_SETTING_KEYS = (
    "ai_provider",
    "ai_model_discovery",
    "ai_model_reasoning",
    "ai_model_critical",
    "ai_model_light",
)


def get_platform_ai_defaults(db: Session) -> dict[str, str]:
    defaults = {
        "ai_provider": AI_PROVIDER,
        "ai_model_discovery": AI_MODEL_DISCOVERY,
        "ai_model_reasoning": AI_MODEL_REASONING,
        "ai_model_critical": AI_MODEL_CRITICAL,
        "ai_model_light": AI_MODEL_LIGHT,
    }
    rows = db.query(PlatformSetting).filter(PlatformSetting.key.in_(_SETTING_KEYS)).all()
    for row in rows:
        defaults[row.key] = row.value
    return defaults


def validate_platform_ai_defaults(settings: dict[str, str]) -> dict[str, str]:
    resolved = resolve_scan_ai_settings(
        provider=settings.get("ai_provider"),
        model=settings.get("ai_model_reasoning"),
        discovery_model=settings.get("ai_model_discovery"),
        critical_model=settings.get("ai_model_critical"),
        light_model=settings.get("ai_model_light"),
    )
    validate_scan_ai_configuration(
        provider=resolved["provider"],
        model=resolved["reasoning_model"],
        discovery_model=resolved["discovery_model"],
        critical_model=resolved["critical_model"],
        light_model=resolved["light_model"],
    )
    return {
        "ai_provider": resolved["provider"],
        "ai_model_discovery": resolved["discovery_model"],
        "ai_model_reasoning": resolved["reasoning_model"],
        "ai_model_critical": resolved["critical_model"],
        "ai_model_light": resolved["light_model"],
    }


def save_platform_ai_defaults(db: Session, settings: dict[str, str]) -> None:
    for key in _SETTING_KEYS:
        row = db.query(PlatformSetting).filter(PlatformSetting.key == key).first()
        if row:
            row.value = settings[key]
        else:
            db.add(PlatformSetting(key=key, value=settings[key]))
    db.commit()
