"""Acumatica MCP server — Cases tools + contract discovery (FastMCP / SSE)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from acumatica.client import AcumaticaClient
from acumatica.screens.bom import BomAdapter
from acumatica.screens.cases import CasesAdapter
from acumatica.screens.entities import MasterDataAdapter
from settings import Settings

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

_client: AcumaticaClient | None = None
_cases: CasesAdapter | None = None
_boms: BomAdapter | None = None
_master: MasterDataAdapter | None = None
_settings_snapshot: Settings | None = None


def _ensure_client() -> tuple[AcumaticaClient, Settings]:
    """Single session login shared by all adapters."""
    global _client, _settings_snapshot
    if _client is not None and _settings_snapshot is not None:
        return _client, _settings_snapshot
    s = Settings()
    _settings_snapshot = s
    logging.getLogger().setLevel(s.log_level.upper())
    _client = AcumaticaClient(s)
    _client.login()
    logger.info("Acumatica client ready; profiles=%s", s.api_bases_public())
    return _client, s


def get_cases_adapter() -> CasesAdapter:
    global _cases
    if _cases is None:
        c, s = _ensure_client()
        _cases = CasesAdapter(c, s)
    return _cases


def get_bom_adapter() -> BomAdapter:
    global _boms
    if _boms is None:
        c, s = _ensure_client()
        _boms = BomAdapter(c, s)
    return _boms


def get_master_adapter() -> MasterDataAdapter:
    global _master
    if _master is None:
        c, s = _ensure_client()
        _master = MasterDataAdapter(c, s)
    return _master


def _port() -> int:
    return int(os.environ.get("MCP_SERVER_PORT", "7331"))


mcp = FastMCP(
    "acumatica-mcp",
    instructions=(
        "Acumatica ERP REST MCP: master data (Customer, Vendor, GL Account, Subaccount), "
        "optional Cases/BOM tools, query_entity for any DAC. "
        "Use ACU_ENDPOINT_MAP for multiple endpoint/version pairs; tools accept optional api_profile."
    ),
    host="0.0.0.0",
    port=_port(),
)


@mcp.tool()
def create_case(
    subject: str,
    customer: Optional[str] = None,
    case_class: Optional[str] = None,
    owner: Optional[str] = None,
    description: Optional[str] = None,
    hold: Optional[bool] = None,
    api_profile: Optional[str] = None,
) -> dict[str, Any]:
    """Create a Case in Acumatica (PUT /Case). Uses ACU_CASES_API_PROFILE when api_profile is omitted."""
    return get_cases_adapter().create_case(
        subject=subject,
        customer=customer,
        case_class=case_class,
        owner=owner,
        description=description,
        hold=hold,
        profile=api_profile,
    )


@mcp.tool()
def assign_case(
    case_nbr: str, owner: str, api_profile: Optional[str] = None
) -> dict[str, Any]:
    """Assign a case to an owner (POST /Case/AssignCase), then return the case."""
    return get_cases_adapter().assign_case(case_nbr, owner, profile=api_profile)


@mcp.tool()
def hold_case(case_nbr: str, hold: bool, api_profile: Optional[str] = None) -> dict[str, Any]:
    """Put a case on hold (or release) by patching Status."""
    return get_cases_adapter().hold_case(case_nbr, hold, profile=api_profile)


@mcp.tool()
def add_case_note(
    case_nbr: str, text: str, api_profile: Optional[str] = None
) -> dict[str, Any]:
    """Add an Activity note linked to the case (PUT /Activity)."""
    return get_cases_adapter().add_case_note(case_nbr, text, profile=api_profile)


@mcp.tool()
def get_case(case_nbr: str, api_profile: Optional[str] = None) -> dict[str, Any]:
    """Load a single case by Case ID (CaseID)."""
    return get_cases_adapter().get_case(case_nbr, profile=api_profile)


@mcp.tool()
def search_cases(
    status: Optional[str] = None,
    owner: Optional[str] = None,
    subject_contains: Optional[str] = None,
    top: int = 50,
    api_profile: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Search cases with OData-style filters."""
    return get_cases_adapter().search_cases(
        status=status,
        owner=owner,
        subject_contains=subject_contains,
        top=top,
        profile=api_profile,
    )


@mcp.tool()
def list_boms(top: int = 3, api_profile: Optional[str] = None) -> list[dict[str, Any]]:
    """List BOM headers (GET /BillOfMaterial or ACU_BOM_ENTITY) with $top. Uses ACU_BOM_API_PROFILE when api_profile omitted."""
    return get_bom_adapter().list_boms(top=top, profile=api_profile)


def _keys_arg(
    record_key: Optional[str],
    record_keys: Optional[list[str]],
) -> Optional[tuple[str, ...]]:
    if record_keys:
        return tuple(record_keys)
    if record_key is not None and record_key != "":
        return (record_key,)
    return None


@mcp.tool()
def get_customer(
    record_key: Optional[str] = None,
    record_keys: Optional[list[str]] = None,
    expand: Optional[str] = None,
    select: Optional[str] = None,
    filter_expr: Optional[str] = None,
    orderby: Optional[str] = None,
    top: Optional[int] = 50,
    skip: Optional[int] = None,
    api_profile: Optional[str] = None,
) -> Any:
    """GET /Customer — list or one row. Optional OData: $expand, $select, $filter, $orderby, $top, $skip. Uses ACU_DEFAULT_API_PROFILE if api_profile omitted."""
    return get_master_adapter().get_entity(
        "Customer",
        keys=_keys_arg(record_key, record_keys),
        expand=expand,
        select=select,
        filter_expr=filter_expr,
        orderby=orderby,
        top=top,
        skip=skip,
        api_profile=api_profile,
    )


@mcp.tool()
def get_vendor(
    record_key: Optional[str] = None,
    record_keys: Optional[list[str]] = None,
    expand: Optional[str] = None,
    select: Optional[str] = None,
    filter_expr: Optional[str] = None,
    orderby: Optional[str] = None,
    top: Optional[int] = 50,
    skip: Optional[int] = None,
    api_profile: Optional[str] = None,
) -> Any:
    """GET /Vendor — list vendors or one by key.

    OData filter example (equivalent to
    ``/entity/Default/22.200.001/Vendor?$filter=VendorId eq 'V0000005'``):

    - ``filter_expr`` = ``VendorId eq 'V0000005'`` (field name must match your contract: sometimes ``VendorID``).

    For a single key path instead of a filter, use ``record_key`` = ``V0000005`` if your API uses one key field.

    Sort list results: e.g. ``orderby`` = ``VendorName asc``, ``top`` = ``4`` (confirm ``VendorName`` in your Swagger).
    """
    return get_master_adapter().get_entity(
        "Vendor",
        keys=_keys_arg(record_key, record_keys),
        expand=expand,
        select=select,
        filter_expr=filter_expr,
        orderby=orderby,
        top=top,
        skip=skip,
        api_profile=api_profile,
    )


@mcp.tool()
def get_account(
    record_key: Optional[str] = None,
    record_keys: Optional[list[str]] = None,
    expand: Optional[str] = None,
    select: Optional[str] = None,
    filter_expr: Optional[str] = None,
    orderby: Optional[str] = None,
    top: Optional[int] = 50,
    skip: Optional[int] = None,
    api_profile: Optional[str] = None,
) -> Any:
    """GET /Account — GL chart of accounts (list or by AccountCD / composite keys)."""
    return get_master_adapter().get_entity(
        "Account",
        keys=_keys_arg(record_key, record_keys),
        expand=expand,
        select=select,
        filter_expr=filter_expr,
        orderby=orderby,
        top=top,
        skip=skip,
        api_profile=api_profile,
    )


@mcp.tool()
def get_subaccount(
    record_key: Optional[str] = None,
    record_keys: Optional[list[str]] = None,
    expand: Optional[str] = None,
    select: Optional[str] = None,
    filter_expr: Optional[str] = None,
    orderby: Optional[str] = None,
    top: Optional[int] = 50,
    skip: Optional[int] = None,
    api_profile: Optional[str] = None,
) -> Any:
    """GET /SubAccount — subaccounts (often composite keys; pass record_keys in screen key order)."""
    return get_master_adapter().get_entity(
        "SubAccount",
        keys=_keys_arg(record_key, record_keys),
        expand=expand,
        select=select,
        filter_expr=filter_expr,
        orderby=orderby,
        top=top,
        skip=skip,
        api_profile=api_profile,
    )


@mcp.tool()
def query_entity(
    entity: str,
    record_key: Optional[str] = None,
    record_keys: Optional[list[str]] = None,
    expand: Optional[str] = None,
    select: Optional[str] = None,
    filter_expr: Optional[str] = None,
    orderby: Optional[str] = None,
    top: Optional[int] = 50,
    skip: Optional[int] = None,
    api_profile: Optional[str] = None,
) -> Any:
    """GET any DAC by name (e.g. InventoryItem, SalesOrder). Same OData options as get_customer."""
    return get_master_adapter().get_entity(
        entity.strip().strip("/"),
        keys=_keys_arg(record_key, record_keys),
        expand=expand,
        select=select,
        filter_expr=filter_expr,
        orderby=orderby,
        top=top,
        skip=skip,
        api_profile=api_profile,
    )


@mcp.tool()
def list_endpoints() -> dict[str, Any]:
    """Describe configured API profiles (multiple endpoint/version pairs) and defaults."""
    s = _settings_snapshot or Settings()
    return {
        "acu_url": s.acu_url,
        "api_profiles": s.api_bases_public(),
        "default_profile": s.acu_default_api_profile,
        "cases_profile_default": s.acu_cases_api_profile,
        "bom_profile_default": s.acu_bom_api_profile,
        "bom_entity": s.acu_bom_entity,
        "hint": "Pass api_profile on tools to choose a site-map endpoint. "
        "Set ACU_ENDPOINT_MAP (JSON) for named profiles; use ACU_DEFAULT_API_PROFILE / "
        "ACU_CASES_API_PROFILE / ACU_BOM_API_PROFILE for defaults.",
    }


@mcp.tool()
def get_contract() -> dict[str, Any]:
    """Return summary of the bundled OpenAPI contract (full file is large)."""
    path = Path(__file__).resolve().parent / "contracts" / "acumatica-openapi.json"
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return {
        "source": str(path),
        "info": data.get("info"),
        "servers": data.get("servers"),
        "path_count": len(data.get("paths", {})),
    }


app = mcp.sse_app()

if __name__ == "__main__":
    # Cursor / MCP clients: set MCP_TRANSPORT=stdio to use the official stdio transport
    # (recommended with .cursor/mcp.json envFile). Default is HTTP (uvicorn + SSE).
    if os.environ.get("MCP_TRANSPORT", "").lower() in ("stdio", "1", "true", "yes"):
        mcp.run(transport="stdio")
    else:
        import uvicorn

        uvicorn.run(
            "server:app",
            host="0.0.0.0",
            port=_port(),
            log_level=os.environ.get("LOG_LEVEL", "info").lower(),
        )
