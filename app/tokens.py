from jose import jwt , JWTError
from fastapi import HTTPException
from datetime import datetime,timezone,timedelta
import hashlib
import secrets
import os
from app.database import get_db
from sqlalchemy.orm import Session
from sqlalchemy import select,update
from app.security import oauth2_scheme
from fastapi import Depends
from dotenv import load_dotenv
from app.models import RefreshTokens,User
load_dotenv()
SECRET_KEY=os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is not set. Add it to your .env file.")
ALGORITHM="HS256"
EXPIRE_ACCESS_TOKEN=30
def create_access_token(data:dict,token_version:int=0):
    expire=datetime.now(timezone.utc)+timedelta(minutes=EXPIRE_ACCESS_TOKEN)
    to_encode=data.copy()
    to_encode["exp"]=expire
    to_encode["token_type"]="access"
    to_encode["tv"]=token_version
    jwt_encode=jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    return jwt_encode
def verify_access_token(token:str,db=Depends(get_db)):
    try:
        payload=jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        user_id=payload.get("sub")
        if payload.get("token_type") != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid Token"
            )
        if  user_id is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid Token"
            )
        try:
            user_id=int(user_id)
        except (TypeError,ValueError):
            raise HTTPException(
                status_code=401,
                detail="Invalid Token"
            )
        from app.crud_user import crud_read_users
        row=crud_read_users(user_id,db)
        # The password changed after this token was issued.
        user=db.get(User,user_id)
        if payload.get("tv",0) != user.token_version:
            raise HTTPException(
                status_code=401,
                detail="Invalid Token"
            )
        return row
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid"
        )

def require_admin(db=Depends(get_db),token:str=Depends(oauth2_scheme)):
    row=verify_access_token(token,db)
    if row["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="You don't have permission"
        )

def _new_refresh_token(user_id:int):
    refresh_token=secrets.token_urlsafe(32)
    hash_refresh_token=hashlib.sha256(
        refresh_token.encode()
    ).hexdigest()
    create_at=datetime.now(timezone.utc)
    expire_at=create_at+timedelta(days=7)
    row=RefreshTokens(user_id=user_id,hash_token=hash_refresh_token,create_at=create_at.isoformat(),expire_at=expire_at.isoformat(),revoked=False)
    return refresh_token,row
def create_refresh_token(user_id:int,db:Session):
    try:
        refresh_token,row=_new_refresh_token(user_id)
        db.add(row)
        db.commit()
        return refresh_token,row.hash_token,row.create_at,row.expire_at,row.revoked
    except Exception:
        db.rollback()
        raise
def rotate_refresh_token(refresh_token:str,db:Session):
    """Swap a refresh token for a new access token and a new refresh token.

    The old token is revoked with one UPDATE that only matches while it is
    still not revoked. If two requests send the same token at the same
    time, the database lets only one of them change the row; the other one
    gets 0 changed rows and is refused. The revoke and the new token are
    saved together in one commit.
    """
    try:
        hash_refresh_token=hashlib.sha256(
            refresh_token.encode()
        ).hexdigest()
        stmt = select(RefreshTokens).where(RefreshTokens.hash_token==hash_refresh_token)
        data = db.execute(stmt).scalar_one_or_none()
        if data is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token"
            )
        expire=datetime.fromisoformat(data.expire_at)
        if datetime.now(timezone.utc) > expire:
            raise HTTPException(
                status_code=401,
                detail="Refresh token expired"
            )
        user_id=data.user_id
        result=db.execute(
            update(RefreshTokens)
            .where(RefreshTokens.id==data.id,RefreshTokens.revoked.is_(False))
            .values(revoked=True)
        )
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=401,
                detail="Refresh token is revoked"
            )
        user=db.get(User,user_id)
        if user is None:
            db.rollback()
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token"
            )
        new_refresh_token,new_row=_new_refresh_token(user_id)
        db.add(new_row)
        new_access_token=create_access_token(data={"sub":str(user_id)},token_version=user.token_version)
        db.commit()
        return {
            "access_token":new_access_token,
            "refresh_token":new_refresh_token,
            "token_type":"bearer"
        }
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )
