import hashlib
import hmac
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import Body, Depends, FastAPI, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session
from urllib.parse import parse_qsl

from .ai import analyze_clothing, build_outfit_prompt, generate_outfit_image
from .database import STORAGE_ROOT, get_db, run_migrations
from .models import Clothing, Outfit

app = FastAPI(title="Wardrobe AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/storage", StaticFiles(directory=STORAGE_ROOT), name="storage")

CLOTHES_DIR = STORAGE_ROOT / "clothes"
OUTFITS_DIR = STORAGE_ROOT / "outfits"
for directory in (CLOTHES_DIR, OUTFITS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


class ClothingResponse(BaseModel):
    id: int
    type: str
    colors: List[str]
    style: str
    image_url: str
    created_at: datetime

    class Config:
        from_attributes = True


class OutfitResponse(BaseModel):
    id: int
    prompt: str
    image_url: str
    clothing_snapshot: List[dict]
    created_at: datetime

    class Config:
        from_attributes = True


class GenerateRequest(BaseModel):
    user_id: str
    clothing_ids: List[int]
    init_data: Optional[str] = None


def serialize_clothing(clothing: Clothing) -> ClothingResponse:
    colors = json.loads(clothing.colors)
    image_url = f"/storage/{Path(clothing.file_path).relative_to(STORAGE_ROOT).as_posix()}"
    return ClothingResponse(
        id=clothing.id,
        type=clothing.type,
        colors=colors,
        style=clothing.style,
        image_url=image_url,
        created_at=clothing.created_at,
    )


def serialize_outfit(outfit: Outfit) -> OutfitResponse:
    image_url = (
        f"/storage/{Path(outfit.image_path).relative_to(STORAGE_ROOT).as_posix()}"
    )
    snapshot = json.loads(outfit.clothing_snapshot)
    return OutfitResponse(
        id=outfit.id,
        prompt=outfit.prompt,
        image_url=image_url,
        clothing_snapshot=snapshot,
        created_at=outfit.created_at,
    )


def verify_init_data(init_data: str, expected_user_id: str) -> bool:
    if not init_data:
        return False
    if not TELEGRAM_BOT_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="TELEGRAM_BOT_TOKEN is required for WebApp validation",
        )
    parsed = parse_qsl(init_data, keep_blank_values=True)
    hash_value = ""
    data = []
    for key, value in parsed:
        if key == "hash":
            hash_value = value
        else:
            data.append((key, value))
    if not hash_value:
        return False
    data.sort()
    data_check_string = "\n".join(f"{k}={v}" for k, v in data)
    secret = hmac.new(
        b"WebAppData", TELEGRAM_BOT_TOKEN.encode("utf-8"), hashlib.sha256
    ).digest()
    calculated = hmac.new(
        secret, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(calculated, hash_value):
        return False
    user_data = dict(data).get("user")
    if user_data and expected_user_id:
        return expected_user_id in user_data
    return True


@app.on_event("startup")
async def startup():
    run_migrations()


@app.post("/api/upload", response_model=ClothingResponse)
async def upload_clothing(
    user_id: str = Form(...),
    file: UploadFile = Form(...),
    init_data: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    if init_data and not verify_init_data(init_data, user_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data")
    filename = f"{user_id}_{file.filename}"
    target_path = CLOTHES_DIR / filename
    data = await file.read()
    target_path.write_bytes(data)
    analysis = await analyze_clothing(target_path)
    clothing = Clothing(
        user_id=user_id,
        file_path=str(target_path),
        type=analysis["type"],
        colors=json.dumps(analysis["colors"]),
        style=analysis["style"],
    )
    db.add(clothing)
    db.commit()
    db.refresh(clothing)
    return serialize_clothing(clothing)


@app.get("/api/clothes", response_model=List[ClothingResponse])
def list_clothes(user_id: str, db: Session = Depends(get_db)):
    clothes = (
        db.query(Clothing)
        .filter(Clothing.user_id == user_id)
        .order_by(Clothing.created_at.desc())
        .all()
    )
    return [serialize_clothing(item) for item in clothes]


@app.post("/api/generate", response_model=OutfitResponse)
async def generate_outfit(
    payload: GenerateRequest = Body(...),
    db: Session = Depends(get_db),
):
    if payload.init_data and not verify_init_data(payload.init_data, payload.user_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data")
    if not payload.clothing_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No clothing selected")
    clothes = (
        db.query(Clothing)
        .filter(Clothing.user_id == payload.user_id, Clothing.id.in_(payload.clothing_ids))
        .all()
    )
    if not clothes:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clothing not found")
    descriptions = [
        {
            "type": item.type,
            "colors": json.loads(item.colors),
            "style": item.style,
        }
        for item in clothes
    ]
    prompt = build_outfit_prompt(descriptions)
    image_bytes = await generate_outfit_image(prompt)
    file_name = f"{payload.user_id}_{datetime.utcnow().timestamp()}.png"
    file_path = OUTFITS_DIR / file_name
    file_path.write_bytes(image_bytes)
    outfit = Outfit(
        user_id=payload.user_id,
        image_path=str(file_path),
        prompt=prompt,
        clothing_snapshot=json.dumps(descriptions),
    )
    db.add(outfit)
    db.commit()
    db.refresh(outfit)
    return serialize_outfit(outfit)


@app.get("/api/outfits", response_model=List[OutfitResponse])
def list_outfits(user_id: str, db: Session = Depends(get_db)):
    outfits = (
        db.query(Outfit)
        .filter(Outfit.user_id == user_id)
        .order_by(Outfit.created_at.desc())
        .all()
    )
    return [serialize_outfit(outfit) for outfit in outfits]