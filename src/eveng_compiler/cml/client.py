"""Async Cisco CML REST API client."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class CMLError(Exception):
    pass


class CMLClient:
    """Async client for the CML REST API (v0).

    Usage:
        async with CMLClient(host="192.168.0.105", username="admin", password="pass") as client:
            lab_id = await client.create_lab("test")
            node_id = await client.create_node(lab_id, "R1", "iosv")
    """

    def __init__(
        self,
        host: str,
        port: int = 443,
        username: str = "admin",
        password: str = "",
        verify_ssl: bool = False,
        timeout: int = 30,
    ) -> None:
        self._base_url = f"https://{host}:{port}/api/v0"
        self._username = username
        self._password = password
        self._token: str | None = None
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            verify=verify_ssl,
            timeout=timeout,
        )

    @classmethod
    def from_settings(cls, settings: Any) -> CMLClient:
        return cls(
            host=settings.cml_host,
            port=settings.cml_port,
            username=settings.cml_username,
            password=settings.cml_password.get_secret_value(),
            verify_ssl=settings.cml_verify_ssl,
            timeout=settings.eveng_api_timeout,
        )

    async def __aenter__(self) -> CMLClient:
        await self.authenticate()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    async def authenticate(self) -> None:
        try:
            response = await self._client.post(
                "/authenticate",
                json={"username": self._username, "password": self._password},
            )
            if response.status_code != 200:
                raise CMLError(f"CML auth failed: {response.status_code} {response.text}")
            self._token = response.json().strip('"')
            logger.info("Authenticated to CML at %s", self._base_url)
        except httpx.ConnectError as e:
            raise CMLError(f"Cannot connect to CML at {self._base_url}: {e}") from e

    async def close(self) -> None:
        if self._token:
            try:
                await self._request("DELETE", "/authenticate")
            except Exception:
                pass
            self._token = None
        await self._client.aclose()

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        if not self._token and "/authenticate" not in path:
            await self.authenticate()

        headers = kwargs.pop("headers", {})
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        response = await self._client.request(method, path, headers=headers, **kwargs)

        if response.status_code == 401:
            await self.authenticate()
            headers["Authorization"] = f"Bearer {self._token}"
            response = await self._client.request(method, path, headers=headers, **kwargs)

        if response.status_code >= 400:
            raise CMLError(
                f"CML API error: {method} {path} -> {response.status_code}: {response.text[:500]}"
            )

        if response.text:
            try:
                return response.json()
            except Exception:
                return response.text
        return None

    # ── Lab operations ──

    async def create_lab(self, title: str = "Lab", description: str = "") -> str:
        result = await self._request("POST", "/labs", json={
            "title": title,
            "description": description,
        })
        lab_id = result.get("id", result) if isinstance(result, dict) else result
        logger.info("Created CML lab: %s (id=%s)", title, lab_id)
        return str(lab_id)

    async def delete_lab(self, lab_id: str) -> None:
        await self.stop_lab(lab_id)
        await self.wipe_lab(lab_id)
        await self._request("DELETE", f"/labs/{lab_id}")
        logger.info("Deleted CML lab: %s", lab_id)

    async def get_lab(self, lab_id: str) -> dict:
        return await self._request("GET", f"/labs/{lab_id}")

    async def list_labs(self) -> list:
        return await self._request("GET", "/labs")

    async def import_lab(self, yaml_content: str) -> str:
        result = await self._request(
            "POST",
            "/import",
            content=yaml_content,
            headers={"Content-Type": "application/x-yaml"},
        )
        lab_id = result.get("id", "") if isinstance(result, dict) else str(result)
        logger.info("Imported CML lab (id=%s)", lab_id)
        return lab_id

    # ── Node operations ──

    async def create_node(
        self,
        lab_id: str,
        label: str,
        node_definition: str,
        x: int = 0,
        y: int = 0,
        ram: int | None = None,
        cpus: int | None = None,
        image_definition: str | None = None,
        config: str | None = None,
        tags: list[str] | None = None,
    ) -> str:
        payload: dict[str, Any] = {
            "label": label,
            "node_definition": node_definition,
            "x": x,
            "y": y,
        }
        if ram:
            payload["ram"] = ram
        if cpus:
            payload["cpus"] = cpus
        if image_definition:
            payload["image_definition"] = image_definition
        if tags:
            payload["tags"] = tags

        result = await self._request("POST", f"/labs/{lab_id}/nodes", json=payload)
        node_id = result.get("id", result) if isinstance(result, dict) else result
        logger.info("Created CML node %s (id=%s) def=%s", label, node_id, node_definition)

        if config:
            await self.set_node_config(lab_id, str(node_id), config)

        return str(node_id)

    async def delete_node(self, lab_id: str, node_id: str) -> None:
        await self._request("DELETE", f"/labs/{lab_id}/nodes/{node_id}")

    async def get_node(self, lab_id: str, node_id: str) -> dict:
        return await self._request("GET", f"/labs/{lab_id}/nodes/{node_id}")

    async def get_nodes(self, lab_id: str) -> list:
        return await self._request("GET", f"/labs/{lab_id}/nodes")

    async def set_node_config(self, lab_id: str, node_id: str, config: str) -> None:
        await self._request(
            "PATCH",
            f"/labs/{lab_id}/nodes/{node_id}",
            json={"configuration": config},
        )
        logger.info("Set config for CML node %s (%d bytes)", node_id, len(config))

    async def get_node_config(self, lab_id: str, node_id: str) -> str:
        result = await self._request("GET", f"/labs/{lab_id}/nodes/{node_id}/config")
        return str(result) if result else ""

    # ── Interface operations ──

    async def create_interface(
        self, lab_id: str, node_id: str, slot: int | None = None
    ) -> str:
        payload: dict[str, Any] = {}
        if slot is not None:
            payload["slot"] = slot
        result = await self._request(
            "POST", f"/labs/{lab_id}/nodes/{node_id}/interfaces", json=payload
        )
        iface_id = result.get("id", result) if isinstance(result, dict) else result
        return str(iface_id)

    async def get_interfaces(self, lab_id: str, node_id: str) -> list:
        return await self._request("GET", f"/labs/{lab_id}/nodes/{node_id}/interfaces")

    # ── Link operations ──

    async def create_link(
        self, lab_id: str, iface_a: str, iface_b: str
    ) -> str:
        result = await self._request("POST", f"/labs/{lab_id}/links", json={
            "src_int": iface_a,
            "dst_int": iface_b,
        })
        link_id = result.get("id", result) if isinstance(result, dict) else result
        logger.info("Created CML link %s <-> %s (id=%s)", iface_a, iface_b, link_id)
        return str(link_id)

    async def delete_link(self, lab_id: str, link_id: str) -> None:
        await self._request("DELETE", f"/labs/{lab_id}/links/{link_id}")

    # ── Lab lifecycle ──

    async def start_lab(self, lab_id: str) -> None:
        await self._request("PUT", f"/labs/{lab_id}/start")
        logger.info("Started CML lab %s", lab_id)

    async def stop_lab(self, lab_id: str) -> None:
        try:
            await self._request("PUT", f"/labs/{lab_id}/stop")
            logger.info("Stopped CML lab %s", lab_id)
        except CMLError:
            pass

    async def wipe_lab(self, lab_id: str) -> None:
        try:
            await self._request("PUT", f"/labs/{lab_id}/wipe")
        except CMLError:
            pass

    async def start_node(self, lab_id: str, node_id: str) -> None:
        await self._request("PUT", f"/labs/{lab_id}/nodes/{node_id}/start")
        logger.info("Started CML node %s", node_id)

    async def stop_node(self, lab_id: str, node_id: str) -> None:
        await self._request("PUT", f"/labs/{lab_id}/nodes/{node_id}/stop")

    # ── Health ──

    async def health_check(self) -> bool:
        try:
            result = await self._request("GET", "/system_information")
            return result.get("ready", False) if isinstance(result, dict) else False
        except Exception:
            return False
