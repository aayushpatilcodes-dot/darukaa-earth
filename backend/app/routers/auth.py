import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import User
from app.schemas import Token, UserCreate, UserLogin, UserOut
from app.seed import create_demo_project

router = APIRouter(prefix="/api/auth", tags=["auth"])

GUEST_DOMAIN = "guest.darukaa.earth"
GUEST_LIFETIME = timedelta(days=7)
MAX_GUESTS_PER_DAY = 300


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> Token:
    if payload.email.lower().endswith(f"@{GUEST_DOMAIN}"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="This email can't be used"
        )
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id)
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=Token)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> Token:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    token = create_access_token(subject=user.id)
    return Token(access_token=token, user=UserOut.model_validate(user))


def _delete_expired_guests(db: Session, limit: int = 10) -> None:
    expired = (
        db.query(User)
        .filter(
            User.email.endswith(f"@{GUEST_DOMAIN}"),
            User.created_at < datetime.now(UTC) - GUEST_LIFETIME,
        )
        .limit(limit)
        .all()
    )
    for guest in expired:
        for project in guest.projects:
            db.delete(project)
        db.flush()
        db.delete(guest)
    db.commit()


@router.post("/demo", response_model=Token, status_code=status.HTTP_201_CREATED)
def start_demo(db: Session = Depends(get_db)) -> Token:
    """Creates a private guest account with sample data, so visitors can try the app at once.

    Every visitor gets their own rows, and guest accounts are removed after a week.
    """
    _delete_expired_guests(db)
    recent = (
        db.query(User)
        .filter(
            User.email.endswith(f"@{GUEST_DOMAIN}"),
            User.created_at > datetime.now(UTC) - timedelta(days=1),
        )
        .count()
    )
    if recent >= MAX_GUESTS_PER_DAY:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The demo is busy today. Please create an account instead.",
        )

    user = User(
        email=f"{secrets.token_hex(8)}@{GUEST_DOMAIN}",
        full_name="Demo Visitor",
        hashed_password=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    create_demo_project(db, user)
    return Token(
        access_token=create_access_token(subject=user.id), user=UserOut.model_validate(user)
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)
