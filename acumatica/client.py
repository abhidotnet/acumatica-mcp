"""HTTP + session auth for Acumatica contract-based REST API."""

from __future__ import annotations

import logging
from typing import Any, Mapping, MutableMapping, Optional

import requests
from requests import Response
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from settings import Settings

logger = logging.getLogger(__name__)


class AcuHttpError(Exception):
    """Non-success HTTP response from Acumatica."""

    def __init__(self, message: str, status_code: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body or ""

    def __str__(self) -> str:
        base = super().__str__()
        if not self.body:
            return base
        snippet = self.body.strip()
        if len(snippet) > 1200:
            snippet = snippet[:1200] + "…"
        return f"{base} — body: {snippet}"


class AcuAuthError(AcuHttpError):
    """401/403 from Acumatica."""


class AcuNotFound(AcuHttpError):
    """404 from Acumatica."""


class AcuConflict(AcuHttpError):
    """409 from Acumatica."""


class AcuRateLimited(AcuHttpError):
    """429 from Acumatica."""


class AcuValidationError(AcuHttpError):
    """400/422 validation errors."""


def _redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    out = dict(headers)
    for k in list(out.keys()):
        if k.lower() in {"authorization", "cookie", "set-cookie"}:
            out[k] = "***"
    return out


def _raise_for_status(resp: Response) -> None:
    if resp.status_code < 400:
        return
    code = resp.status_code
    text = resp.text[:2000] if resp.text else ""
    if code in (401, 403):
        raise AcuAuthError(f"Acumatica auth error ({code})", status_code=code, body=text)
    if code == 404:
        raise AcuNotFound(f"Not found ({code})", status_code=code, body=text)
    if code == 409:
        raise AcuConflict(f"Conflict ({code})", status_code=code, body=text)
    if code == 429:
        raise AcuRateLimited(f"Rate limited ({code})", status_code=code, body=text)
    if code in (400, 422):
        raise AcuValidationError(f"Validation error ({code})", status_code=code, body=text)
    raise AcuHttpError(f"HTTP {code}", status_code=code, body=text)


class AcumaticaClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
        )

    def login(self) -> None:
        if self.settings.acu_use_oauth:
            token = self.settings.acu_oauth_token
            if not token:
                raise AcuAuthError("ACU_USE_OAUTH is true but ACU_OAUTH_TOKEN is empty")
            self._session.headers["Authorization"] = f"Bearer {token}"
            return

        if not self.settings.acu_user or not self.settings.acu_pwd:
            raise AcuAuthError("ACU_USER and ACU_PWD are required when not using OAuth")

        url = f"{self.settings.auth_base()}/auth/login"
        body: dict[str, Any] = {
            "name": self.settings.acu_user,
            "password": self.settings.acu_pwd,
        }
        if self.settings.acu_company:
            body["company"] = self.settings.acu_company
        if self.settings.acu_branch:
            body["branch"] = self.settings.acu_branch
        body["locale"] = "EN-US"
        if self.settings.acu_tenant:
            body["tenant"] = self.settings.acu_tenant

        logger.info("POST %s (login)", url)
        resp = self._session.post(url, json=body, timeout=60)
        if resp.status_code >= 400:
            logger.warning(
                "Login failed: %s %s",
                resp.status_code,
                _redact_headers(dict(resp.headers)),
            )
            text = (resp.text or "")[:2000]
            if text:
                logger.error("Login response body (from Acumatica): %s", text)
        _raise_for_status(resp)
        # Acumatica often returns 204 No Content on successful login.

    def logout(self) -> None:
        url = f"{self.settings.auth_base()}/auth/logout"
        try:
            self._session.post(url, timeout=30)
        except requests.RequestException as exc:
            logger.debug("logout failed: %s", exc)

    @retry(
        retry=retry_if_exception_type(AcuRateLimited),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(4),
    )
    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[MutableMapping[str, Any]] = None,
        json: Any = None,
        profile: Optional[str] = None,
    ) -> Response:
        base = self.settings.api_base(profile)
        if not path.startswith("/"):
            path = "/" + path
        url = base + path
        logger.debug("%s %s", method.upper(), url)
        resp = self._session.request(method, url, params=params, json=json, timeout=120)
        if resp.status_code == 429:
            raise AcuRateLimited("Rate limited (429)", status_code=429, body=resp.text)
        _raise_for_status(resp)
        return resp

    def get_json(
        self,
        path: str,
        *,
        params: Optional[MutableMapping[str, Any]] = None,
        profile: Optional[str] = None,
    ) -> Any:
        r = self.request("GET", path, params=params, profile=profile)
        if not r.content:
            return None
        return r.json()

    def put_json(self, path: str, body: Any, *, profile: Optional[str] = None) -> Any:
        r = self.request("PUT", path, json=body, profile=profile)
        if not r.content:
            return None
        return r.json()

    def post_json(self, path: str, body: Any, *, profile: Optional[str] = None) -> Any:
        r = self.request("POST", path, json=body, profile=profile)
        if not r.content:
            return None
        return r.json()

    def patch_json(self, path: str, body: Any, *, profile: Optional[str] = None) -> Any:
        r = self.request("PATCH", path, json=body, profile=profile)
        if not r.content:
            return None
        return r.json()
