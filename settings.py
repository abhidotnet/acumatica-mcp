"""Environment-driven settings for the Acumatica MCP server."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
# Always resolve .env next to this package (repo root), not relative to cwd.
_PROJECT_ROOT = Path(__file__).resolve().parent
_DOTENV_PATH = _PROJECT_ROOT / ".env"


def _env_file_config() -> dict:
    opts: dict = {
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }
    if _DOTENV_PATH.is_file():
        opts["env_file"] = _DOTENV_PATH
    return opts


class Settings(BaseSettings):
    """Application and Acumatica connection settings.

    Loads variables from ``.env`` in the project root (same folder as ``settings.py``),
    then from the process environment (Docker ``--env-file``, shell exports, etc.).
    """

    model_config = SettingsConfigDict(**_env_file_config())

    # Acumatica
    acu_url: str = Field(..., description="Base entity URL, e.g. https://host/entity")
    acu_endpoint: str = Field(default="Default")
    acu_ver: str = Field(default="24.200.001")
    # Optional JSON: {"default":{"endpoint":"Default","ver":"24.x"},"manufacturing":{"endpoint":"MANUFACTURING","ver":"22.x"},"trialbalance":{"endpoint":"TrialBalanceEXT","ver":"22.x"}}
    acu_endpoint_map_json: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("ACU_ENDPOINT_MAP", "acu_endpoint_map_json"),
        description="JSON map of profile name -> {endpoint, ver} for multiple site-map endpoints/versions.",
    )
    acu_default_api_profile: str = Field(
        default="default",
        description="Profile name used when a tool omits api_profile (must exist in endpoint map).",
    )
    acu_cases_api_profile: str = Field(
        default="default",
        description="Profile for Case/Activity tools when api_profile is omitted.",
    )
    acu_bom_api_profile: str = Field(
        default="default",
        description="Profile for list_boms when api_profile is omitted (set to e.g. manufacturing when in ACU_ENDPOINT_MAP).",
    )
    acu_user: Optional[str] = None
    acu_pwd: Optional[str] = None
    acu_company: Optional[str] = None
    acu_branch: Optional[str] = None
    acu_tenant: Optional[str] = None
    acu_use_oauth: bool = False
    acu_oauth_token: Optional[str] = None
    acu_openapi_url: Optional[str] = None

    # Case screen defaults (tenant-specific status labels may differ)
    acu_status_on_hold: str = "On Hold"
    acu_status_open: str = "Open"

    # BOM / Manufacturing — REST entity name (override if your site uses another DAC)
    acu_bom_entity: str = Field(
        default="BillOfMaterial",
        description="Entity path for BOM list, e.g. BillOfMaterial (see Acumatica REST docs).",
    )

    # MCP / server
    mcp_server_port: int = 7331
    log_level: str = "INFO"

    # Policies
    role_default: str = "Support"
    tenant: str = "default"

    @field_validator("acu_endpoint_map_json", mode="before")
    @classmethod
    def _strip_map(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("acu_company", "acu_branch", "acu_tenant", mode="before")
    @classmethod
    def _strip_optional_org(cls, v: Any) -> Any:
        """Empty strings from .env become None so we omit branch when site has no branches."""
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v

    def endpoint_profiles(self) -> dict[str, tuple[str, str]]:
        """Map profile name -> (endpoint_name, contract_version)."""
        out: dict[str, tuple[str, str]] = {}
        if self.acu_endpoint_map_json:
            try:
                data = json.loads(self.acu_endpoint_map_json)
            except json.JSONDecodeError as exc:
                raise ValueError(f"ACU_ENDPOINT_MAP must be valid JSON: {exc}") from exc
            if not isinstance(data, dict):
                raise ValueError("ACU_ENDPOINT_MAP must be a JSON object")
            for k, v in data.items():
                if not isinstance(v, dict):
                    continue
                ep = v.get("endpoint")
                ver = v.get("ver")
                if ep and ver:
                    out[str(k)] = (str(ep), str(ver))
        out.setdefault("default", (self.acu_endpoint, self.acu_ver))
        return out

    def api_base(self, profile: Optional[str] = None) -> str:
        """REST contract base: {acu_url}/{endpoint}/{version} for the given profile."""
        profiles = self.endpoint_profiles()
        name = profile or self.acu_default_api_profile
        if name not in profiles:
            known = ", ".join(sorted(profiles.keys()))
            raise ValueError(
                f"Unknown API profile {name!r}. Configure ACU_ENDPOINT_MAP or use one of: {known}"
            )
        ep, ver = profiles[name]
        base = self.acu_url.rstrip("/")
        return f"{base}/{ep}/{ver}".rstrip("/")

    def api_bases_public(self) -> dict[str, str]:
        """All configured profile -> base URL (for MCP discovery)."""
        return {k: self.api_base(k) for k in sorted(self.endpoint_profiles().keys())}

    def auth_base(self) -> str:
        """Auth endpoints live under /entity, not under Default/version."""
        return self.acu_url.rstrip("/")
