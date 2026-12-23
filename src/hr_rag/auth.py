from __future__ import annotations

import secrets
import urllib.parse

import httpx
from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from hr_rag.config import Settings
from hr_rag.schemas import UserProfile

SESSION_COOKIE = "hr_rag_session"
OAUTH_STATE_COOKIE = "hr_rag_oauth_state"
SESSION_MAX_AGE = 60 * 60 * 12


class AuthManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._ser = URLSafeTimedSerializer(settings.session_secret_key, salt="hr-rag-session")

    def set_session_cookie(self, response: Response, user: UserProfile) -> None:
        response.set_cookie(
            SESSION_COOKIE,
            self._ser.dumps(user.model_dump()),
            max_age=SESSION_MAX_AGE,
            httponly=True,
            secure=self.settings.app_env == "production",
            samesite="lax",
            path="/",
        )

    def clear_session_cookie(self, response: Response) -> None:
        response.delete_cookie(SESSION_COOKIE, path="/")

    def get_current_user(self, request: Request) -> UserProfile:
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            try:
                return UserProfile.model_validate(self._ser.loads(token, max_age=SESSION_MAX_AGE))
            except (BadSignature, SignatureExpired, ValueError):
                pass
        if self.settings.auth_dev_bypass and self.settings.app_env != "production":
            return UserProfile(
                email=self.settings.dev_user_email,
                name=self.settings.dev_user_name,
                department=self.settings.dev_user_department,
                auth_mode="dev_bypass",
            )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required. Sign in with Google OAuth.")

    def build_google_login_url(self) -> tuple[str, str]:
        if not self.settings.oauth_configured:
            raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Google OAuth is not configured.")
        state = secrets.token_urlsafe(24)
        qs = urllib.parse.urlencode(
            {
                "client_id": self.settings.google_oauth_client_id,
                "redirect_uri": self.settings.google_oauth_redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "prompt": "select_account",
            }
        )
        return f"https://accounts.google.com/o/oauth2/v2/auth?{qs}", state

    async def exchange_code_for_user(self, code: str) -> UserProfile:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": self.settings.google_oauth_client_id,
                    "client_secret": self.settings.google_oauth_client_secret,
                    "redirect_uri": self.settings.google_oauth_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            if resp.status_code != 200 or not (raw_id := resp.json().get("id_token")):
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Google OAuth exchange failed.")

        claims = id_token.verify_oauth2_token(raw_id, google_requests.Request(), self.settings.google_oauth_client_id)
        email = str(claims.get("email", "")).lower()
        if not email or not claims.get("email_verified"):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Verified Google email required.")
        if (allowed := self.settings.allowed_domain_list) and email.split("@")[-1] not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Email domain not permitted.")

        return UserProfile(email=email, name=str(claims.get("name") or email.split("@")[0]), department="Employee", picture=claims.get("picture"), auth_mode="google_oauth")
