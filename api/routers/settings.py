import json
import os
import subprocess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from api.auth import require_permission
from api.config import SETTINGS_FILE, AMAVIS_OVERRIDE_FILE, HELPER

router = APIRouter()

DEFAULTS = {"spamassassin_threshold": 5.0, "default_quota_mb": 10240}


class SettingsUpdate(BaseModel):
    spamassassin_threshold: float
    default_quota_mb: int


def read_settings():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE) as f:
            return {**DEFAULTS, **json.load(f)}
    return dict(DEFAULTS)


def write_amavis_override(threshold: float):
    # 設定檔內容由 mail-admin-helper 依分數產生（只接受 1–30 的數字），寫入後重啟 amavis（§82）
    r = subprocess.run([*HELPER, 'amavis-threshold', str(float(threshold))], capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise HTTPException(status_code=500, detail={"code": "amavis_write_failed"})


@router.get("/", dependencies=[Depends(require_permission("settings", "view"))])
def get_settings():
    return read_settings()


@router.post("/", dependencies=[Depends(require_permission("settings", "modify"))])
def update_settings(settings: SettingsUpdate):
    if not (1 <= settings.spamassassin_threshold <= 20):
        raise HTTPException(status_code=400, detail={"code": "spam_threshold_range"})
    if settings.default_quota_mb < 0:
        raise HTTPException(status_code=400, detail={"code": "quota_negative"})

    os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
    data = {"spamassassin_threshold": settings.spamassassin_threshold, "default_quota_mb": settings.default_quota_mb}
    with open(SETTINGS_FILE, "w") as f:
        json.dump(data, f)

    write_amavis_override(settings.spamassassin_threshold)

    return {"status": "ok", **data}
