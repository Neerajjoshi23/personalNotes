from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.deps import CurrentUserDep, SettingsDep, UserServiceDep
from app.schemas import RegisterIn, TokenOut, UserOut
from app.security import create_access_token

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
 
@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, user_service: UserServiceDep) -> UserOut:
     """Register a new user. Returns the created user."""
     user = user_service.register(body.email, body.password)
     return UserOut.model_validate(user)
 
@router.post("/token")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],   # form fields: username, password
    users: UserServiceDep,
    settings: SettingsDep,
) -> TokenOut:
    user = users.authenticate(form.username, form.password)
    return TokenOut(
        access_token=create_access_token(user.id, settings),
        expires_in=settings.access_token_minutes * 60,
    )


@router.get("/me")
def me(user: CurrentUserDep) -> UserOut:
    return UserOut.model_validate(user)
