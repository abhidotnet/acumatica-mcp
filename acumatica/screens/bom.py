"""Bill of Materials REST adapter (GET list / single BOM)."""

from __future__ import annotations

import copy
import logging
from typing import Any, Optional

from acumatica.client import AcumaticaClient
from acumatica.screens.cases import unwrap_entity
from settings import Settings

logger = logging.getLogger(__name__)

# Fields to surface when present (Acumatica field names vary by version)
_BOM_SUMMARY_KEYS = (
    "InventoryID",
    "InventoryCD",
    "RevisionID",
    "BOMID",
    "Description",
    "Descr",
    "Status",
    "Hold",
)


def normalize_bom_summary(raw: dict[str, Any]) -> dict[str, Any]:
    flat = unwrap_entity(raw)
    out: dict[str, Any] = {}
    for k in _BOM_SUMMARY_KEYS:
        if k in flat and flat[k] is not None:
            out[k] = flat[k]
    if not out:
        return flat
    return out


class BomAdapter:
    def __init__(self, client: AcumaticaClient, settings: Settings):
        self._c = client
        self._s = settings

    def _p(self, profile: Optional[str]) -> str:
        return profile or self._s.acu_bom_api_profile

    def entity_segment(self) -> str:
        name = (self._s.acu_bom_entity or "BillOfMaterial").strip().strip("/")
        return name

    def list_boms(self, top: int = 3, *, profile: Optional[str] = None) -> list[dict[str, Any]]:
        """GET /{BillOfMaterial}?$top=n — requires Manufacturing BOM entity on your endpoint."""
        path = f"/{self.entity_segment()}"
        params: dict[str, str] = {"$top": str(max(1, min(top, 500)))}
        raw = self._c.get_json(path, params=params, profile=self._p(profile))
        if raw is None:
            return []
        if not isinstance(raw, list):
            logger.warning("Unexpected BOM list response: %s", type(raw))
            return []
        return [normalize_bom_summary(copy.deepcopy(row)) for row in raw]
