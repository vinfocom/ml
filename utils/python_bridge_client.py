import os
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd
import requests


class PythonBridgeClient:
    """Small bulk client for C# PythonBridgeController.

    The model work stays in Python; DB reads/writes go through C# so schema,
    auth, and company scoping remain centralized.
    """

    def __init__(self, base_url: Optional[str] = None, api_key: Optional[str] = None):
        raw_base = (
            base_url
            or os.getenv("PYTHON_BRIDGE_BASE_URL")
            or os.getenv("CSHARP_API_BASE_URL")
            or os.getenv("ELECTRON_CSHARP_API_URL")
            or "http://localhost:5224"
        )
        self.base_url = raw_base.rstrip("/")
        self.session = requests.Session()
        key = api_key if api_key is not None else os.getenv("PYTHON_BRIDGE_API_KEY", "")
        if key:
            self.session.headers.update({"X-Python-Bridge-Key": key})

    def _url(self, endpoint: str) -> str:
        return f"{self.base_url}/api/PythonBridge/{endpoint.lstrip('/')}"

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None, timeout: int = 300) -> Dict[str, Any]:
        response = self.session.get(self._url(endpoint), params=params or {}, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        if int(payload.get("Status", 1)) == 0:
            raise RuntimeError(payload.get("Message") or f"Bridge GET {endpoint} failed")
        return payload

    def post(self, endpoint: str, payload: Dict[str, Any], timeout: int = 300) -> Dict[str, Any]:
        response = self.session.post(self._url(endpoint), json=payload, timeout=timeout)
        response.raise_for_status()
        body = response.json()
        if int(body.get("Status", 1)) == 0:
            raise RuntimeError(body.get("Message") or f"Bridge POST {endpoint} failed")
        return body

    def fetch_all(self, endpoint: str, params: Dict[str, Any], limit: int = 50000) -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        offset = 0
        while True:
            page_params = dict(params)
            page_params.update({"limit": limit, "offset": offset})
            payload = self.get(endpoint, page_params)
            page_rows = payload.get("Data") or []
            if not page_rows:
                break
            rows.extend(page_rows)
            if len(page_rows) < limit:
                break
            offset += limit
        return pd.DataFrame(rows)

    def post_fetch_all(self, endpoint: str, payload: Dict[str, Any], limit: int = 50000) -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        offset = 0
        while True:
            page_payload = dict(payload)
            page_payload.update({"Limit": limit, "Offset": offset})
            response = self.post(endpoint, page_payload)
            page_rows = response.get("Data") or []
            if not page_rows:
                break
            rows.extend(page_rows)
            if len(page_rows) < limit:
                break
            offset += limit
        return pd.DataFrame(rows)

    def post_rows(
        self,
        endpoint: str,
        base_payload: Dict[str, Any],
        rows: Iterable[Dict[str, Any]],
        batch_size: int = 2000,
    ) -> int:
        total = 0
        batch: List[Dict[str, Any]] = []
        for row in rows:
            batch.append(_json_safe_row(row))
            if len(batch) >= batch_size:
                total += self._post_row_batch(endpoint, base_payload, batch)
                batch = []
        if batch:
            total += self._post_row_batch(endpoint, base_payload, batch)
        return total

    def _post_row_batch(self, endpoint: str, base_payload: Dict[str, Any], batch: List[Dict[str, Any]]) -> int:
        payload = dict(base_payload)
        payload["Rows"] = batch
        result = self.post(endpoint, payload, timeout=600)
        return int(result.get("Inserted") or result.get("inserted") or len(batch))


def _json_safe_row(row: Dict[str, Any]) -> Dict[str, Any]:
    safe: Dict[str, Any] = {}
    for key, value in row.items():
        if pd.isna(value):
            safe[key] = None
        elif isinstance(value, (datetime, date)):
            safe[key] = value.isoformat()
        elif hasattr(value, "item"):
            item = value.item()
            safe[key] = item.isoformat() if isinstance(item, (datetime, date)) else item
        else:
            safe[key] = value
    return safe
