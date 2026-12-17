from fastapi import APIRouter,Depends,UploadFile,File,HTTPException,BackgroundTasks,Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from app.schema import CreateUser,UpdatedUser,ResponseUser,RespondeLogin,EmailStr,ResetPasswordRequest,RefreshRequest,EmailRequest
from app.crud_user import (
    crud_find_user_by_email,
    crud_record_password_test,
    crud_verify_token,
    new_reset_password,
    revoke_token,
    crud_get_verification,
    crud_verify_user,
    crud_create_user,
    crud_creat_verification,
    crud_updated_user,
    crud_read_users,
    crud_delete_user,
)
from fastapi.security import OAuth2PasswordRequestForm
from app.login_user import login_user
from app.security import oauth2_scheme
from app.tokens import verify_access_token,require_admin,rotate_refresh_token
from app.rate_limit import (
    FORGOT_PASSWORD_EMAIL_LIMIT,
    FORGOT_PASSWORD_IP_LIMIT,
    LOGIN_FAILED_EMAIL_LIMIT,
    LOGIN_IP_LIMIT,
    RESET_PASSWORD_IP_LIMIT,
    client_ip,
    forget,
    limit_attempts,
    normalize_email,
    record_failure,
    refuse_if_blocked,
)
from app.database import get_db,STORAGE_DIR
from app.email_verification import create_hash_token,send_verification_email,send_password_reset_email
from app.models import User
import os
import uuid
import hashlib
from app.loggin_config import logging

router=APIRouter(
    prefix="/users",
    tags=["users"]
)
@router.get("/me",response_model=ResponseUser)
async def get_me(token:str = Depends(oauth2_scheme),db=Depends(get_db)):
    return verify_access_token(token,db)
def send_email_safely(send,email,token):
    try:
        send(email,token)
        return True
    except Exception:
        logging.exception("Failed to send email")
        return False

@router.post("/forgot-password")
async def forgot_password(request:Request,email:EmailStr,background_tasks:BackgroundTasks,db:Session=Depends(get_db)):
    # The limits apply to any email, known or not, so the answer
    # never tells whether an account exists.
    limit_attempts("forgot-ip",client_ip(request),*FORGOT_PASSWORD_IP_LIMIT)
    limit_attempts("forgot-email",normalize_email(email),*FORGOT_PASSWORD_EMAIL_LIMIT)
    user=crud_find_user_by_email(email,db)
    if user is not None:
        token,token_hash,expires_at=create_hash_token()
        crud_record_password_test(user.id,token_hash,expires_at,db)
        background_tasks.add_task(send_email_safely,send_password_reset_email,user.email,token)
    return {
        "message":"If this email is registered, you will receive a reset link"
    }

@router.post("/resend-verification")
async def resend_verification(request:Request,data:EmailRequest,background_tasks:BackgroundTasks,db:Session=Depends(get_db)):
    # This endpoint sends emails, so it gets the same limits as forgot-password.
    limit_attempts("resend-ip",client_ip(request),*FORGOT_PASSWORD_IP_LIMIT)
    limit_attempts("resend-email",normalize_email(data.email),*FORGOT_PASSWORD_EMAIL_LIMIT)
    user=crud_find_user_by_email(data.email,db)
    if user is not None and not user.is_verified:
        token,token_hash,expires_at=create_hash_token()
        crud_creat_verification(user.id,token_hash,expires_at,db)
        background_tasks.add_task(send_email_safely,send_verification_email,user.email,token)
    return {
        "message":"If this account needs verification, you will receive an email"
    }

RESET_PASSWORD_PAGE="""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reset password</title>
</head>
<body>
<h1>Reset password</h1>
<form id="form">
<label>New password <input id="password" type="password" minlength="8" required></label>
<button type="submit">Change password</button>
</form>
<p id="message"></p>
<script>
const token = new URLSearchParams(location.hash.slice(1)).get("token");
document.getElementById("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const response = await fetch("reset-password", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({token: token, new_password: document.getElementById("password").value})
  });
  document.getElementById("message").textContent = response.ok
    ? "Password changed successfully."
    : "Could not change the password. Request a new link.";
});
</script>
</body>
</html>
"""

@router.get("/reset-password",response_class=HTMLResponse)
async def reset_password_page():
    return RESET_PASSWORD_PAGE

@router.post("/reset-password")
async def reset_password(request:Request,data:ResetPasswordRequest,db:Session=Depends(get_db)):
    limit_attempts("reset-ip",client_ip(request),*RESET_PASSWORD_IP_LIMIT)
    hash_token=hashlib.sha256(
        data.token.encode()
    ).hexdigest()
    user_id,token_hash=crud_verify_token(hash_token,db)
    new_reset_password(user_id,data.new_password,db)
    revoke_token(token_hash,db)
    return {
        "message":"Password changed successfullly"
    }
@router.get("/verify-email")
async def verify_email(token: str,db:Session=Depends(get_db)):
    token_hash=hashlib.sha256(
        token.encode()
    ).hexdigest()
    user_id=crud_get_verification(token_hash,db)
    crud_verify_user(user_id,db)
    return {
        "message":"Email verified successfully"
    }


@router.post('/')
async def create_users(user: CreateUser,db:Session=Depends(get_db)):
    user_id= crud_create_user(db,user)
    token,token_hash,expires_at=create_hash_token()
    crud_creat_verification(user_id,token_hash,expires_at,db)
    if not send_email_safely(send_verification_email,user.email,token):
        return {
            "message":"User created, but the verification email was not sent. Please request a new one"
        }
    return {
        "message":"User created successfully"
    }


@router.put("/user/{user_id}")
async def update_users(user_id:int,users:UpdatedUser,crruent_user=Depends(require_admin),db:Session=Depends(get_db)):
    return crud_updated_user(user_id,users,db)
@router.get("/user/{id}",response_model=ResponseUser)
async def get_user(id:int,current_user=Depends(require_admin),db=Depends(get_db)):
    return crud_read_users(id,db)
@router.delete("/user/{user_id}")
async def deleted_user(user_id: int,current_user=Depends(require_admin),db:Session=Depends(get_db)):
    return crud_delete_user(user_id,db)
@router.post("/login",response_model=RespondeLogin)
async def Login_users(request:Request,db:Session=Depends(get_db),data: OAuth2PasswordRequestForm=Depends()):
    limit_attempts("login-ip",client_ip(request),*LOGIN_IP_LIMIT)
    email=normalize_email(data.username)
    # Too many wrong passwords for this email: refuse before checking.
    refuse_if_blocked("login-email",email,*LOGIN_FAILED_EMAIL_LIMIT)
    try:
        result=login_user(db,data)
    except HTTPException as error:
        if error.status_code==401:
            record_failure("login-email",email,LOGIN_FAILED_EMAIL_LIMIT[1])
        raise
    forget("login-email",email)
    return result
@router.post("/refresh")
async def refresh_token(data:RefreshRequest,db:Session=Depends(get_db)):
    return rotate_refresh_token(data.refresh_token,db)
@router.post("/user/{user_id}/avatars")
async def uploads_user_profile(user_id:int,file:UploadFile=File(...),current_user=Depends(require_admin),db:Session=Depends(get_db)):
    path=None
    try:
        if file.content_type not in ["image/png","image/jpeg"]:
            raise HTTPException(
                status_code=415,
                detail="Incorrect type"
            )
        content=await file.read()
        content_bytes=content[:8]
        JPEG_SIGNATURE=b"\xff\xd8\xff"
        PNG_SIGNATURE=b"\x89PNG\r\n\x1a\n"
        if file.content_type=="image/png" and not content_bytes.startswith(PNG_SIGNATURE):
            raise HTTPException(
                status_code=415,
                detail="Incorrect type"
            )
        if file.content_type=="image/jpeg" and not content_bytes.startswith(JPEG_SIGNATURE):
            raise HTTPException(
                status_code=415,
                detail="Incorrect type"
            )
        if len(content)>(1*1024)*1024:
            raise HTTPException(
                status_code=413,
                detail="This file exceeds the allowed size"
            )
        data = db.get(User,user_id)
        if data is None:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )
        if file.content_type=="image/png":
            extension=".png"
        elif file.content_type=="image/jpeg":
            extension=".jpg"
        AVATARS_PATH = os.path.join(STORAGE_DIR,"avatars")
        os.makedirs(AVATARS_PATH,exist_ok=True)
        filename = f"{uuid.uuid4()}{extension}"
        path=os.path.join(AVATARS_PATH,filename)
        relative_path = f"avatars/{filename}"
        with open(path, "wb") as f:
            f.write(content)
        old_image=data.image_profile
        old_full_path = None
        if old_image is not None:
            old_full_path = os.path.join(STORAGE_DIR,*old_image.replace("\\","/").split("/"))
        data.image_profile=relative_path
        db.commit()
        try:
            if old_image is not None:
                if os.path.exists(old_full_path):
                    os.remove(old_full_path)
        except Exception:
            logging.exception("An error occurred while deleting the old image")
    except HTTPException:
        raise
    except Exception:
        logging.exception("An error occurred while processing the file")
        db.rollback()
        try:
            if path is not None and os.path.exists(path):
                os.remove(path)
        except OSError:
            logging.exception("An error occurred while deleting the new file")
        raise HTTPException(
            status_code=500,
            detail="It happened a wrong to saved the file in database"
                )
    return {
        "message":"the file saved successfully"
    }
