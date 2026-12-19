import json
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import models
from .ai import analyze_with_ai, analyze_offline, classify_ai_error
from .config import settings
from .database import Base, engine, get_db
from .resume import extract_resume
from .schemas import Credentials, Token, UserOut
from .security import create_access_token, decode_subject, hash_password, verify_password


Base.metadata.create_all(bind=engine)
app = FastAPI(title="AI Career & Resume Analyzer", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
bearer = HTTPBearer(auto_error=False)


def current_user(
    auth: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if auth is None:
        raise HTTPException(401, "Please sign in to access this resource.")
    try:
        user_id = int(decode_subject(auth.credentials))
    except (ValueError, TypeError):
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(401, "User no longer exists")
    return user


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/register", response_model=Token, status_code=201)
def register(data: Credentials, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    if db.query(models.User).filter_by(email=email).first():
        raise HTTPException(409, "An account with this email already exists.")
    user = models.User(email=email, hashed_password=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return Token(access_token=create_access_token(str(user.id)))


@app.post("/api/auth/login", response_model=Token)
def login(data: Credentials, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(email=str(data.email).lower()).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password.")
    return Token(access_token=create_access_token(str(user.id)))


@app.get("/api/auth/me", response_model=UserOut)
def me(user: models.User = Depends(current_user)):
    return user


@app.post("/api/analyze")
async def analyze(
    file: UploadFile = File(...),
    job_description: str = Form(default=""),
    auth: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    text = await extract_resume(file, settings.max_upload_mb * 1024 * 1024)
    analysis_mode = "ai"
    warning = None
    try:
        result = analyze_with_ai(text, job_description.strip() or None)
    except RuntimeError as exc:
        if "OPENAI_API_KEY" in str(exc):
            result = analyze_offline(text, job_description.strip() or None)
            analysis_mode = "offline"
            warning = "AI analysis is not configured because OPENAI_API_KEY is missing. This is a basic checklist-based review, not an AI assessment. Configure the key to enable AI analysis."
        else:
            raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        status_code, message = classify_ai_error(exc)
        if "OPENAI_BILLING_REQUIRED" in message:
            result = analyze_offline(text, job_description.strip() or None)
            analysis_mode = "offline"
            warning = message.replace(" OPENAI_BILLING_REQUIRED", "")
        else:
            raise HTTPException(status_code, message) from exc

    filename = (file.filename or "resume")[:255]
    user = None
    if auth is not None:
        try:
            user_id = int(decode_subject(auth.credentials))
            user = db.get(models.User, user_id)
        except (ValueError, TypeError):
            user = None

    analysis_id = 0
    created_at = datetime.now(timezone.utc)
    if user:
        row = models.Analysis(
            user_id=user.id,
            filename=filename,
            score=result["score"],
            result_json=json.dumps(result),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        analysis_id = row.id
        created_at = row.created_at

    return {
        "id": analysis_id,
        "filename": filename,
        "score": result["score"],
        "result": result,
        "analysis_mode": analysis_mode,
        "warning": warning,
        "created_at": created_at.isoformat(),
    }


@app.get("/api/analyses")
def history(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(models.Analysis)
        .filter_by(user_id=user.id)
        .order_by(models.Analysis.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": row.id,
            "filename": row.filename,
            "score": row.score,
            "result": json.loads(row.result_json),
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@app.get("/api/analyses/{analysis_id}")
def get_analysis(
    analysis_id: int,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    row = db.query(models.Analysis).filter_by(id=analysis_id, user_id=user.id).first()
    if not row:
        raise HTTPException(404, "Analysis not found")
    return {
        "id": row.id,
        "filename": row.filename,
        "score": row.score,
        "result": json.loads(row.result_json),
        "created_at": row.created_at.isoformat(),
    }
