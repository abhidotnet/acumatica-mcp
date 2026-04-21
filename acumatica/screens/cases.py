"""Cases (CR306015) REST adapter."""

from __future__ import annotations

import copy
import logging
from typing import Any, Optional
from urllib.parse import quote

from acumatica.client import AcumaticaClient
from settings import Settings

logger = logging.getLogger(__name__)


def _wrap(value: Any) -> dict[str, Any]:
    """Acumatica contract body field format."""
    return {"value": value}


def unwrap_entity(raw: Any) -> dict[str, Any]:
    """Flatten { Field: { value: x } } to { Field: x } for tool responses."""

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node.keys()) == {"value"}:
                return node["value"]
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(i) for i in node]
        return node

    if not isinstance(raw, dict):
        return {}
    return walk(raw)  # type: ignore[return-value]


def normalize_case(raw: dict[str, Any]) -> dict[str, Any]:
    flat = unwrap_entity(raw)
    case_id = flat.get("CaseID") or flat.get("caseID")
    return {
        "CaseNbr": case_id,
        "Subject": flat.get("Subject"),
        "Status": flat.get("Status"),
        "Owner": flat.get("Owner"),
        "ClassID": flat.get("ClassID"),
        "BusinessAccount": flat.get("BusinessAccount"),
        "Description": flat.get("Description"),
    }


class CasesAdapter:
    def __init__(self, client: AcumaticaClient, settings: Settings):
        self._c = client
        self._s = settings

    def _p(self, profile: Optional[str]) -> str:
        return profile or self._s.acu_cases_api_profile

    def create_case(
        self,
        subject: str,
        customer: Optional[str] = None,
        case_class: Optional[str] = None,
        owner: Optional[str] = None,
        description: Optional[str] = None,
        hold: Optional[bool] = None,
        *,
        profile: Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"Subject": _wrap(subject)}
        if customer:
            body["BusinessAccount"] = _wrap(customer)
        if case_class:
            body["ClassID"] = _wrap(case_class)
        if owner:
            body["Owner"] = _wrap(owner)
        if description:
            body["Description"] = _wrap(description)
        if hold is True:
            body["Status"] = _wrap(self._s.acu_status_on_hold)
        elif hold is False:
            body["Status"] = _wrap(self._s.acu_status_open)

        raw = self._c.put_json("/Case", body, profile=self._p(profile))
        return normalize_case(raw)

    def assign_case(
        self, case_nbr: str, owner: str, *, profile: Optional[str] = None
    ) -> dict[str, Any]:
        payload = {"entity": {"CaseID": _wrap(case_nbr), "Owner": _wrap(owner)}}
        self._c.post_json("/Case/AssignCase", payload, profile=self._p(profile))
        return self.get_case(case_nbr, profile=profile)

    def hold_case(self, case_nbr: str, hold: bool, *, profile: Optional[str] = None) -> dict[str, Any]:
        status = self._s.acu_status_on_hold if hold else self._s.acu_status_open
        patch = {"CaseID": _wrap(case_nbr), "Status": _wrap(status)}
        raw = self._c.patch_json("/Case", patch, profile=self._p(profile))
        return normalize_case(raw)

    def add_case_note(self, case_nbr: str, text: str, *, profile: Optional[str] = None) -> dict[str, Any]:
        case_raw = self._c.get_json(_case_record_path(case_nbr), profile=self._p(profile))
        note_id = _extract_note_id(case_raw)
        if not note_id:
            raise ValueError("Case has no NoteID; cannot attach activity")
        activity = {
            "Summary": _wrap("Note"),
            "Body": _wrap(text),
            "Type": _wrap("Note"),
            "RelatedEntityNoteID": _wrap(note_id),
        }
        self._c.put_json("/Activity", activity, profile=self._p(profile))
        return self.get_case(case_nbr, profile=profile)

    def get_case(self, case_nbr: str, *, profile: Optional[str] = None) -> dict[str, Any]:
        raw = self._c.get_json(_case_record_path(case_nbr), profile=self._p(profile))
        return normalize_case(raw)

    def search_cases(
        self,
        status: Optional[str] = None,
        owner: Optional[str] = None,
        subject_contains: Optional[str] = None,
        top: int = 50,
        *,
        profile: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        filters: list[str] = []
        if status:
            filters.append(f"Status eq '{_odata_escape(status)}'")
        if owner:
            filters.append(f"Owner eq '{_odata_escape(owner)}'")
        if subject_contains:
            filters.append(f"contains(Subject,'{_odata_escape(subject_contains)}')")
        flt = " and ".join(filters) if filters else None
        params: dict[str, Any] = {"$top": str(top)}
        if flt:
            params["$filter"] = flt
        raw = self._c.get_json("/Case", params=params, profile=self._p(profile))
        if raw is None:
            return []
        if not isinstance(raw, list):
            logger.warning("Unexpected search response type: %s", type(raw))
            return []
        return [normalize_case(copy.deepcopy(item)) for item in raw]


def _odata_escape(s: str) -> str:
    return s.replace("'", "''")


def _case_record_path(case_nbr: str) -> str:
    """Build /Case/('KEY') path segment for CaseID string key."""
    escaped = case_nbr.replace("'", "''")
    segment = f"('{escaped}')"
    return "/Case/" + quote(segment, safe="")


def _extract_note_id(case_raw: Any) -> Optional[str]:
    if not isinstance(case_raw, dict):
        return None
    node = case_raw.get("NoteID")
    if isinstance(node, dict) and "value" in node:
        v = node.get("value")
        return str(v) if v is not None else None
    return None
