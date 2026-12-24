"""FastAPI dependencies: current user from the Bearer token."""

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.domain.errors import AuthenticationError
from app.services.auth import decode_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(request: Request,
                     credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    settings = request.app.state.settings
    try:
        payload = decode_token(credentials.credentials, settings.jwt_secret)
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    user = request.app.state.repository.get_user(payload["sub"])
    if user is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return user
