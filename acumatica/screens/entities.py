"""Generic GET helpers for Acumatica master data entities (Customer, Vendor, GL Account, Subaccount)."""

from __future__ import annotations

import copy
import logging
from typing import Any, Optional
from urllib.parse import quote

from acumatica.client import AcumaticaClient
from acumatica.screens.cases import unwrap_entity
from settings import Settings

logger = logging.getLogger(__name__)


def _normalize_payload(raw: Any) -> Any:
    if isinstance(raw, list):
        return [unwrap_entity(copy.deepcopy(row)) for row in raw]
    if isinstance(raw, dict):
        return unwrap_entity(copy.deepcopy(raw))
    return raw


def _keys_path_segment(*key_values: str) -> str:
    """Build `('K1','K2')` segment for GET by key(s)."""
    escaped = [k.replace("'", "''") for k in key_values]
    inner = ",".join(f"'{k}'" for k in escaped)
    seg = f"({inner})"
    return quote(seg, safe="")


def _query_params(
    *,
    expand: Optional[str] = None,
    select: Optional[str] = None,
    filter_expr: Optional[str] = None,
    orderby: Optional[str] = None,
    top: Optional[int] = None,
    skip: Optional[int] = None,
) -> dict[str, str]:
    p: dict[str, str] = {}
    if expand:
        p["$expand"] = expand
    if select:
        p["$select"] = select
    if filter_expr:
        p["$filter"] = filter_expr
    if orderby:
        p["$orderby"] = orderby
    if top is not None:
        p["$top"] = str(max(1, min(int(top), 5000)))
    if skip is not None:
        p["$skip"] = str(max(0, int(skip)))
    return p


class MasterDataAdapter:
    """GET list or single record for named REST entities."""

    def __init__(self, client: AcumaticaClient, settings: Settings):
        self._c = client
        self._s = settings

    def get_entity(
        self,
        entity: str,
        *,
        keys: Optional[tuple[str, ...]] = None,
        expand: Optional[str] = None,
        select: Optional[str] = None,
        filter_expr: Optional[str] = None,
        orderby: Optional[str] = None,
        top: Optional[int] = None,
        skip: Optional[int] = None,
        api_profile: Optional[str] = None,
    ) -> Any:
        """
        GET /{entity} or GET /{entity}/('key',...) with OData query options.

        `keys`: key field values in order (single key or composite), matching Acumatica's key order.
        """
        name = entity.strip().strip("/")
        if keys:
            path = f"/{name}/{_keys_path_segment(*keys)}"
            params = _query_params(
                expand=expand,
                select=select,
                filter_expr=None,
                orderby=None,
                top=None,
                skip=None,
            )
        else:
            path = f"/{name}"
            params = _query_params(
                expand=expand,
                select=select,
                filter_expr=filter_expr,
                orderby=orderby,
                top=top,
                skip=skip,
            )
        raw = self._c.get_json(path, params=params or None, profile=api_profile)
        return _normalize_payload(raw)
