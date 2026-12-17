import hashlib
import os
import threading
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

import app.users as users
from app.database import create_db_engine, create_session_factory, get_db
from app.main import app
from app.models import (
    Base,
    Book,
    Borrowing,
    PasswordResets,
    RefreshTokens,
    User,
)
from app.rate_limit import (
    FORGOT_PASSWORD_EMAIL_LIMIT,
    FORGOT_PASSWORD_IP_LIMIT,
    LOGIN_FAILED_EMAIL_LIMIT,
    LOGIN_IP_LIMIT,
    RESET_PASSWORD_IP_LIMIT,
    RateLimiter,
)
from app.security import hash_password
from app.tokens import create_access_token


DB_FILE = "test_library_hardening.db"
PASSWORD = "testazouz"


@pytest.fixture
def test_db_engine():
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    engine = create_db_engine(DB_FILE)
    Base.metadata.create_all(bind=engine)

    try:
        yield engine
    finally:
        engine.dispose()

        try:
            if os.path.exists(DB_FILE):
                os.remove(DB_FILE)
        except PermissionError:
            pass


@pytest.fixture
def session_factory(test_db_engine):
    return create_session_factory(test_db_engine)


@pytest.fixture
def db(session_factory):
    session = session_factory()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(monkeypatch, session_factory):
    monkeypatch.setattr(users, "send_verification_email", lambda e, t: None)
    monkeypatch.setattr(users, "send_password_reset_email", lambda e, t: None)

    def override_get_db():
        session = session_factory()

        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db):
    def _make_user(email="azouz@gmail.com", role="user", password=PASSWORD):
        user = User(
            name="azouz",
            email=email,
            password=hash_password(password),
            role=role,
            is_verified=True,
        )
        db.add(user)
        db.commit()

        return user.id

    return _make_user


def _login(client, email="azouz@gmail.com", password="wrong-password"):
    return client.post(
        "/users/login",
        data={"username": email, "password": password},
    )


def _run_in_parallel(count, work):
    """Run work(index) in `count` threads that all start together."""
    barrier = threading.Barrier(count)
    results = [None] * count

    def target(index):
        barrier.wait()
        results[index] = work(index)

    threads = [
        threading.Thread(target=target, args=(index,))
        for index in range(count)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    return results


# --------------------------------------------------------------------------
# Borrowing the same book at the same time
# --------------------------------------------------------------------------

def test_unique_index_allows_only_one_open_borrowing_per_book(db, make_user):
    user_id = make_user()
    db.add(Book(isbn="1", title="Some title", author="Some author"))
    db.commit()

    db.add(Borrowing(isbn="1", user_id=user_id, borrowed_at="now"))
    db.commit()

    db.add(Borrowing(isbn="1", user_id=user_id, borrowed_at="later"))

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_returned_book_can_be_borrowed_again(db, make_user):
    user_id = make_user()
    db.add(Book(isbn="1", title="Some title", author="Some author"))
    db.add(
        Borrowing(
            isbn="1", user_id=user_id, borrowed_at="a", returned_at="b"
        )
    )
    db.commit()

    db.add(Borrowing(isbn="1", user_id=user_id, borrowed_at="c"))
    db.commit()


def test_two_requests_cannot_borrow_the_same_book(
    client, db, make_user, session_factory
):
    admin_id = make_user(email="admin@gmail.com", role="admin")
    headers = {
        "Authorization": f"Bearer {create_access_token(data={'sub': str(admin_id)})}"
    }
    reader_ids = [
        make_user(email=f"reader{number}@gmail.com") for number in range(8)
    ]

    for round_number in range(4):
        isbn = f"isbn-{round_number}"
        db.add(Book(isbn=isbn, title="Some title", author="Some author"))
        db.commit()

        def borrow(index):
            return TestClient(app).post(
                "/borrowing/",
                json={"isbn": isbn, "user_id": reader_ids[index]},
                headers=headers,
            ).status_code

        statuses = _run_in_parallel(len(reader_ids), borrow)

        assert sorted(statuses) == [200] + [409] * (len(reader_ids) - 1), (
            statuses
        )

        db.expire_all()
        open_count = db.scalar(
            select(func.count())
            .select_from(Borrowing)
            .where(Borrowing.isbn == isbn, Borrowing.returned_at.is_(None))
        )

        assert open_count == 1


# --------------------------------------------------------------------------
# Refresh token rotation
# --------------------------------------------------------------------------

def test_same_refresh_token_cannot_be_used_twice_at_the_same_time(
    client, db, make_user
):
    user_id = make_user()
    refresh_token = _login(client, password=PASSWORD).json()["refresh_token"]

    def refresh(index):
        return TestClient(app).post(
            "/users/refresh", json={"refresh_token": refresh_token}
        )

    responses = _run_in_parallel(8, refresh)
    statuses = sorted(response.status_code for response in responses)

    assert statuses == [200] + [401] * 7, statuses

    db.expire_all()
    rows = db.scalars(
        select(RefreshTokens).where(RefreshTokens.user_id == user_id)
    ).all()

    # The login token (now revoked) and exactly one new token.
    assert len(rows) == 2
    assert sum(1 for row in rows if not row.revoked) == 1


def test_refresh_gives_a_working_new_pair(client, make_user):
    make_user()
    first = _login(client, password=PASSWORD).json()

    refreshed = client.post(
        "/users/refresh", json={"refresh_token": first["refresh_token"]}
    )

    assert refreshed.status_code == 200

    new = refreshed.json()

    assert new["refresh_token"] != first["refresh_token"]

    me = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {new['access_token']}"},
    )

    assert me.status_code == 200

    again = client.post(
        "/users/refresh", json={"refresh_token": new["refresh_token"]}
    )

    assert again.status_code == 200


def test_failed_refresh_does_not_leave_a_new_token_behind(
    client, db, make_user
):
    user_id = make_user()
    refresh_token = _login(client, password=PASSWORD).json()["refresh_token"]

    assert client.post(
        "/users/refresh", json={"refresh_token": refresh_token}
    ).status_code == 200

    assert client.post(
        "/users/refresh", json={"refresh_token": refresh_token}
    ).status_code == 401

    db.expire_all()
    count = db.scalar(
        select(func.count())
        .select_from(RefreshTokens)
        .where(RefreshTokens.user_id == user_id)
    )

    # login token + one rotated token, nothing from the refused request.
    assert count == 2


# --------------------------------------------------------------------------
# Access tokens after a password reset
# --------------------------------------------------------------------------

def _start_reset(db, user_id, token="reset-token-123"):
    db.add(
        PasswordResets(
            user_id=user_id,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=(
                datetime.now(timezone.utc) + timedelta(minutes=10)
            ).isoformat(),
        )
    )
    db.commit()

    return token


def test_reset_password_cancels_old_access_tokens(client, db, make_user):
    user_id = make_user()
    old_access = _login(client, password=PASSWORD).json()["access_token"]
    old_headers = {"Authorization": f"Bearer {old_access}"}

    assert client.get("/users/me", headers=old_headers).status_code == 200

    token = _start_reset(db, user_id)
    response = client.post(
        "/users/reset-password",
        json={"token": token, "new_password": "brand-new-pass"},
    )

    assert response.status_code == 200

    db.expire_all()

    assert db.get(User, user_id).token_version == 1
    assert client.get("/users/me", headers=old_headers).status_code == 401


def test_login_after_reset_gets_a_working_access_token(client, db, make_user):
    user_id = make_user()
    token = _start_reset(db, user_id)

    client.post(
        "/users/reset-password",
        json={"token": token, "new_password": "brand-new-pass"},
    )

    login = _login(client, password="brand-new-pass")

    assert login.status_code == 200

    me = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )

    assert me.status_code == 200

    refreshed = client.post(
        "/users/refresh",
        json={"refresh_token": login.json()["refresh_token"]},
    )

    assert refreshed.status_code == 200

    me_again = client.get(
        "/users/me",
        headers={
            "Authorization": f"Bearer {refreshed.json()['access_token']}"
        },
    )

    assert me_again.status_code == 200


def test_access_token_without_a_version_still_works_for_version_zero(
    client, make_user
):
    user_id = make_user()
    token = create_access_token(data={"sub": str(user_id)})

    response = client.get(
        "/users/me", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200


# --------------------------------------------------------------------------
# Rate limiting
# --------------------------------------------------------------------------

class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_blocks_after_the_limit_and_frees_after_the_window():
    clock = _Clock()
    limiter = RateLimiter(clock=clock)

    for _ in range(3):
        assert limiter.check_and_hit("k", 3, 60) is None

    assert limiter.check_and_hit("k", 3, 60) is not None
    assert limiter.check_and_hit("other", 3, 60) is None

    clock.now += 61

    assert limiter.check_and_hit("k", 3, 60) is None


def test_login_is_blocked_after_too_many_wrong_passwords(client, make_user):
    make_user()

    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0]):
        assert _login(client).status_code == 401

    response = _login(client)

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0
    assert _login(client, password=PASSWORD).status_code == 429


def test_login_block_is_only_for_that_email(client, make_user):
    make_user()
    make_user(email="other@gmail.com")

    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0]):
        _login(client)

    assert _login(client).status_code == 429
    assert (
        _login(client, email="other@gmail.com", password=PASSWORD)
        .status_code
        == 200
    )


def test_successful_login_clears_the_failed_attempts(client, make_user):
    make_user()
    limit = LOGIN_FAILED_EMAIL_LIMIT[0]

    for _ in range(limit - 1):
        _login(client)

    assert _login(client, password=PASSWORD).status_code == 200

    for _ in range(limit):
        assert _login(client).status_code == 401

    assert _login(client).status_code == 429


def test_unknown_emails_are_limited_the_same_way(client):
    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0]):
        assert _login(client, email="nobody@gmail.com").status_code == 401

    assert _login(client, email="nobody@gmail.com").status_code == 429


def test_login_is_limited_per_ip(client):
    for number in range(LOGIN_IP_LIMIT[0]):
        assert (
            _login(client, email=f"user{number}@gmail.com").status_code == 401
        )

    assert _login(client, email="another@gmail.com").status_code == 429


def _forgot(client, email):
    return client.post("/users/forgot-password", params={"email": email})


def test_forgot_password_is_limited_per_email(client, make_user):
    make_user()

    for _ in range(FORGOT_PASSWORD_EMAIL_LIMIT[0]):
        assert _forgot(client, "azouz@gmail.com").status_code == 200

    response = _forgot(client, "azouz@gmail.com")

    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_forgot_password_limit_is_the_same_for_unknown_emails(client):
    for _ in range(FORGOT_PASSWORD_EMAIL_LIMIT[0]):
        assert _forgot(client, "nobody@gmail.com").status_code == 200

    assert _forgot(client, "nobody@gmail.com").status_code == 429


def test_forgot_password_is_limited_per_ip(client):
    for number in range(FORGOT_PASSWORD_IP_LIMIT[0]):
        assert _forgot(client, f"user{number}@gmail.com").status_code == 200

    assert _forgot(client, "another@gmail.com").status_code == 429


def test_resend_verification_is_limited_per_email(client):
    for _ in range(FORGOT_PASSWORD_EMAIL_LIMIT[0]):
        response = client.post(
            "/users/resend-verification", json={"email": "a@gmail.com"}
        )

        assert response.status_code == 200

    response = client.post(
        "/users/resend-verification", json={"email": "a@gmail.com"}
    )

    assert response.status_code == 429


def test_reset_password_is_limited_per_ip(client):
    body = {"token": "not-a-real-token", "new_password": "azouztest"}

    for _ in range(RESET_PASSWORD_IP_LIMIT[0]):
        assert (
            client.post("/users/reset-password", json=body).status_code == 401
        )

    assert client.post("/users/reset-password", json=body).status_code == 429


def test_rate_limiting_can_be_turned_off(client, make_user, monkeypatch):
    make_user()
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")

    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0] + 3):
        assert _login(client).status_code == 401
