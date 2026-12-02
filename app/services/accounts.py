"""계정, 로그인, 동의. 기준: docs/04 2절, docs/05 1절, docs/02 6절."""

from datetime import datetime, timezone

import logging

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.config import get_settings
from core.errors import ApiError
from core.ids import new_id
from core.security import burn_password_check, create_token, hash_password, verify_password
from db.models import AuditLog, Consent, Twin, User
from schemas.admin import AdminAuthResponse, AdminBrief
from schemas.auth import AuthConfig, GoogleAuthResponse, SignupRequest
from schemas.user import AuthResponse, Consents, Me
from services import google_auth

logger = logging.getLogger("app.accounts")

DEMO_USERS = {"consumer_a": "usr_consumer_a", "consumer_b": "usr_consumer_b"}
DEMO_ADMIN = "usr_admin"

_BAD_LOGIN = "이메일이나 비밀번호가 맞지 않습니다."
_EMAIL_TAKEN = "이미 가입한 이메일입니다."
_BAD_GOOGLE = "구글 계정을 확인하지 못했습니다."
_GOOGLE_ADMIN = "관리자 계정은 구글로 로그인할 수 없습니다."


def _consents(db: Session, user_id: str) -> Consents:
    row = db.get(Consent, user_id)
    if row is None:
        return Consents(personalization=False, marketing=False, experiment=False)
    return Consents(
        personalization=bool(row.personalization), marketing=bool(row.marketing), experiment=bool(row.experiment)
    )


def build_me(db: Session, user: User) -> Me:
    twin_status = db.scalar(select(Twin.status).where(Twin.user_id == user.id))
    return Me(
        id=user.id,
        email=user.email or "",
        display_name=user.display_name or "",
        has_password=bool(user.password_hash),
        has_google=bool(user.google_sub),
        locale="ko" if user.locale == "ko" else "en",
        country=user.country or "US",
        consents=_consents(db, user.id),
        twin_status=twin_status,
        is_demo=bool(user.is_demo),
    )


def normalize_email(email: str) -> str:
    """이메일은 소문자로 바꿔 저장하고 비교한다 (docs/02 6절)."""
    return email.strip().lower()


def find_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == normalize_email(email)))


def next_alias(db: Session) -> str:
    """관리자 화면용 가명 `U-0001` 형식. 지금 있는 가장 큰 번호의 다음 번호."""
    taken = db.scalars(select(User.alias).where(User.alias.like("U-%"))).all()
    numbers = [int(a[2:]) for a in taken if a and a[2:].isdigit()]
    return f"U-{(max(numbers) + 1) if numbers else 1:04d}"


def create_user(
    db: Session,
    *,
    email: str,
    display_name: str,
    password: str | None = None,
    google_sub: str | None = None,
    email_verified: bool = False,
    consents: Consents | None = None,
    locale: str = "en",
    country: str = "US",
) -> User:
    """소비자 계정을 만든다. 비밀번호 없이(password=None, 구글 로그인 등)도 만들 수 있다.

    가명은 여기서 만든다. 동의를 주지 않으면 개인 추천만 켜고 마케팅 집계와 실험 참여는 끈다(docs/02 6절).
    같은 이메일이 이미 있는지는 부르는 쪽이 먼저 확인한다(UNIQUE 제약이 마지막으로 막는다).
    """
    now = datetime.now(timezone.utc)
    consents = consents or Consents(personalization=True, marketing=False, experiment=False)
    user = User(
        id=new_id("usr"),
        email=normalize_email(email),
        password_hash=hash_password(password) if password else None,
        role="USER",
        google_sub=google_sub,
        email_verified=email_verified,
        display_name=display_name,
        alias=next_alias(db),
        locale=locale,
        country=country,
        first_time_categories=[],
        data_label="REAL",
        is_demo=False,
    )
    db.add(user)
    db.flush()
    db.add(Consent(user_id=user.id, personalization=consents.personalization, marketing=consents.marketing,
                   experiment=consents.experiment, updated_at=now))
    db.flush()
    return user


def ownership_version(db: Session, user: User) -> str | None:
    if not user.google_sub:
        return None
    return db.scalar(select(AuditLog.id).where(AuditLog.action == "GOOGLE_TAKEOVER_UNVERIFIED",
                     AuditLog.entity == "user", AuditLog.entity_id == user.id)
                     .order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(1))


def issue_user_token(db: Session, user: User, *, scope: str = "primary") -> AuthResponse:
    token = create_token(user.id, "USER", "user", scope=scope, ownership=ownership_version(db, user))
    return AuthResponse(token=token, user=build_me(db, user))


def _check_password(db: Session, email: str, password: str) -> User:
    """비밀번호가 맞는 계정을 돌려준다. 계정 유무나 권한을 비밀번호 확인 전에 알려 주지 않는다.

    계정이 없거나 비밀번호가 없는 계정(구글로만 들어온 계정, 집계용 시드)이어도 해시 계산을 한 번 해서
    응답 시간으로 구분되지 않게 한다. 실패 응답은 언제나 같은 401이다.
    """
    user = find_by_email(db, email)
    if user is None or not user.password_hash:
        burn_password_check(password)
        raise ApiError(401, "UNAUTHENTICATED", _BAD_LOGIN)
    if not verify_password(password, user.password_hash):
        raise ApiError(401, "UNAUTHENTICATED", _BAD_LOGIN)
    return user


def auth_config() -> AuthConfig:
    settings = get_settings()
    return AuthConfig(
        google_client_id=settings.google_client_id,
        signup_enabled=settings.signup_enabled,
        demo_login_enabled=settings.demo_login_enabled,
    )


def signup(db: Session, body: SignupRequest) -> AuthResponse:
    """이메일 가입. 같은 이메일(대소문자만 다른 것 포함)은 409. 가입 확인 메일은 보내지 않는다(email_verified=false)."""
    if not get_settings().signup_enabled:
        raise ApiError(404)
    if find_by_email(db, body.email) is not None:
        raise ApiError(409, "CONFLICT", _EMAIL_TAKEN)
    user = _insert_user(db, email=body.email, display_name=body.displayName, password=body.password,
                        consents=body.consents)
    return issue_user_token(db, user)


def _insert_user(db: Session, **fields) -> User:
    """create_user 를 부른다. 동시에 들어온 가입과 가명이 겹치면 다시 고르고, 같은 이메일이 먼저 들어왔으면 409."""
    for _ in range(3):
        try:
            with db.begin_nested():
                return create_user(db, **fields)
        except IntegrityError:
            if find_by_email(db, fields["email"]) is not None:
                raise ApiError(409, "CONFLICT", _EMAIL_TAKEN) from None
    raise ApiError(409, "CONFLICT", "잠시 뒤 다시 시도해 주세요.")


def google_login(db: Session, credential: str) -> GoogleAuthResponse:
    """구글 로그인. 순서는 docs/02 6절 그대로다.

    1. `google_sub`가 같은 계정이 있으면 그 계정으로.
    2. 없고 같은 이메일의 계정이 있으면 그 계정에 `google_sub`를 붙인다.
       그 계정의 이메일이 확인되지 않았으면(`email_verified=false`) 구글이 확인한 사람에게 넘긴다:
       `password_hash`를 비워 먼저 가입한 사람의 비밀번호를 막고 `audit_logs`에 남긴다.
    3. 둘 다 없으면 USER 계정을 만든다(`password_hash`는 비움).
    관리자 계정이면 403. 구글의 토큰은 저장하지 않는다.
    """
    client_id = get_settings().google_client_id
    if not client_id:
        raise ApiError(404)
    try:
        identity = google_auth.verify_credential(credential, client_id)
    except google_auth.GoogleTokenError:
        raise ApiError(401, "UNAUTHENTICATED", _BAD_GOOGLE) from None

    created = False
    user = db.scalar(select(User).where(User.google_sub == identity.sub))
    if user is None:
        user = db.scalar(select(User).where(func.lower(User.email) == normalize_email(identity.email)).with_for_update())
        if user is not None:
            if user.role != "USER":
                raise ApiError(403, "FORBIDDEN", _GOOGLE_ADMIN)
            if user.google_sub and user.google_sub != identity.sub:
                raise ApiError(409, "CONFLICT", "이 이메일은 다른 구글 계정과 연결되어 있습니다.")
            if user.is_demo or user.data_label == "SAMPLE":
                raise ApiError(403, "FORBIDDEN")
            if not user.email_verified:
                # 확인되지 않은 이메일 가입 계정은 구글이 확인한 사람에게 넘긴다. 예전 비밀번호는 더 쓸 수 없다.
                user.password_hash = None
                db.add(AuditLog(id=new_id("aud"), actor_id=user.id, action="GOOGLE_TAKEOVER_UNVERIFIED",
                                entity="user", entity_id=user.id, detail={}))
            user.google_sub = identity.sub
            user.email_verified = True  # 구글이 확인해 준 이메일이다
            db.flush()
        else:
            user = _insert_user(db, email=identity.email, display_name=identity.name,
                                google_sub=identity.sub, email_verified=True)
            created = True
    if user.role != "USER":
        raise ApiError(403, "FORBIDDEN", _GOOGLE_ADMIN)
    logger.info("google login", extra={"new_account": created})
    auth = issue_user_token(db, user)
    return GoogleAuthResponse(token=auth.token, user=auth.user, created=created)


def user_login(db: Session, email: str, password: str) -> AuthResponse:
    user = _check_password(db, email, password)
    if user.role != "USER":
        raise ApiError(403, "FORBIDDEN", "소비자 계정으로만 로그인할 수 있습니다.")
    return issue_user_token(db, user)


def user_demo_login(db: Session, persona: str) -> AuthResponse:
    if not get_settings().demo_login_enabled:
        raise ApiError(404)
    user = db.get(User, DEMO_USERS[persona])
    if user is None or user.role != "USER" or not user.is_demo:
        raise ApiError(404)
    return issue_user_token(db, user, scope="demo")


def _admin_brief(user: User) -> AdminBrief:
    return AdminBrief(id=user.id, display_name=user.display_name or "")


def admin_login(db: Session, email: str, password: str) -> AdminAuthResponse:
    user = _check_password(db, email, password)
    if user.role != "ADMIN":
        raise ApiError(403, "FORBIDDEN", "관리자 계정으로만 로그인할 수 있습니다.")
    return AdminAuthResponse(token=create_token(user.id, "ADMIN", "admin"), admin=_admin_brief(user))


def admin_demo_login(db: Session) -> AdminAuthResponse:
    if not get_settings().demo_login_enabled:
        raise ApiError(404)
    user = db.get(User, DEMO_ADMIN)
    if user is None or user.role != "ADMIN" or not user.is_demo:
        raise ApiError(404)
    return AdminAuthResponse(token=create_token(user.id, "ADMIN", "admin", scope="demo"), admin=_admin_brief(user))


def admin_me(user: User) -> AdminBrief:
    return _admin_brief(user)


def update_consents(db: Session, user: User, consents: Consents) -> Consents:
    """marketing 을 끄면 그 뒤로 이 사용자의 기록은 집계에서 빠진다(집계가 매번 동의를 확인한다)."""
    row = db.get(Consent, user.id)
    now = datetime.now(timezone.utc)
    if row is None:
        row = Consent(user_id=user.id)
        db.add(row)
    row.personalization = consents.personalization
    row.marketing = consents.marketing
    row.experiment = consents.experiment
    row.updated_at = now
    db.flush()
    return _consents(db, user.id)
