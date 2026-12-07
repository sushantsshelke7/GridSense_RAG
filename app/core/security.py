"""Bearer-JWT authentication and role checks."""
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)   # also gives the "Authorize" button in /docs


def require_role(*allowed: str):
    def dependency(creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if creds is None:
            raise HTTPException(status_code=401, detail="missing bearer token")
        secret = os.getenv("JWT_SECRET")
        if not secret:   # fail closed: never run unauthenticated by accident
            raise HTTPException(status_code=500, detail="authentication is not configured")
        try:
            claims = jwt.decode(creds.credentials, secret, algorithms=["HS256"])
        except jwt.PyJWTError:
            raise HTTPException(status_code=401, detail="invalid or expired token")
        if claims.get("role") not in allowed:
            raise HTTPException(status_code=403, detail="insufficient role")
        return claims

    return dependency