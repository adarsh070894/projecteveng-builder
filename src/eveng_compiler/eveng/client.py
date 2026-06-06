"""Async EVE-NG REST API client."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class EVENGError(Exception):
    """Base EVE-NG error."""


class EVENGAuthError(EVENGError):
    """Authentication failure."""


class EVENGAPIError(EVENGError):
    """API request failure."""

    def __init__(self, message: str, status_code: int = 0, response_body: str = ""):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class EVENGClient:
    """Async client for the EVE-NG REST API.

    Usage:
        async with EVENGClient(host="192.168.1.1", username="admin", password="eve") as client:
            lab = await client.create_lab("test", description="Demo lab")
            node_id = await client.create_node(lab, "R1", template="i86bi_linux_l3")
    """

    def __init__(
        self,
        host: str,
        port: int = 443,
        username: str = "admin",
        password: str = "eve",
        verify_ssl: bool = False,
        timeout: int = 30,
    ) -> None:
        scheme = "http" if port == 80 else "https"
        self._base_url = f"{scheme}://{host}:{port}/api"
        self._username = username
        self._password = password
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            verify=verify_ssl,
            timeout=timeout,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )
        self._authenticated = False

    @classmethod
    def from_settings(cls, settings: Any) -> EVENGClient:
        return cls(
            host=settings.eveng_host,
            port=settings.eveng_port,
            username=settings.eveng_username,
            password=settings.eveng_password.get_secret_value(),
            verify_ssl=settings.eveng_verify_ssl,
            timeout=settings.eveng_api_timeout,
        )

    async def __aenter__(self) -> EVENGClient:
        await self.connect()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.disconnect()

    async def connect(self) -> None:
        try:
            response = await self._client.post(
                "/auth/login",
                json={"username": self._username, "password": self._password, "html5": "-1"},
            )
            if response.status_code != 200:
                raise EVENGAuthError(f"Login failed: {response.status_code} {response.text}")
            self._authenticated = True
            logger.info("Connected to EVE-NG at %s", self._base_url)
        except httpx.ConnectError as e:
            raise EVENGError(f"Cannot connect to EVE-NG at {self._base_url}: {e}") from e

    async def disconnect(self) -> None:
        if self._authenticated:
            try:
                await self._client.get("/auth/logout")
            except Exception:
                pass
            self._authenticated = False
        await self._client.aclose()

    async def _request(
        self, method: str, path: str, json: dict | None = None, data: str | None = None
    ) -> dict:
        if not self._authenticated:
            await self.connect()

        kwargs: dict[str, Any] = {}
        if json is not None:
            kwargs["json"] = json
        if data is not None:
            kwargs["content"] = data
            kwargs["headers"] = {"Content-Type": "text/plain"}

        response = await self._client.request(method, path, **kwargs)

        if response.status_code == 401:
            logger.warning("Session expired, reconnecting...")
            await self.connect()
            response = await self._client.request(method, path, **kwargs)

        if response.status_code >= 400:
            body = response.text[:500]
            raise EVENGAPIError(
                f"EVE-NG API error: {method} {path} -> {response.status_code}: {body}",
                status_code=response.status_code,
                response_body=body,
            )

        if response.text:
            try:
                data = response.json()
                if isinstance(data, dict) and data.get("code", 200) >= 400:
                    raise EVENGAPIError(
                        f"EVE-NG error: {data.get('message', 'unknown')}",
                        status_code=data.get("code", 500),
                    )
                return data
            except (ValueError, KeyError):
                return {"data": response.text}
        return {}

    @staticmethod
    def _normalize_lab_path(path: str) -> str:
        if not path.startswith("/"):
            path = f"/{path}"
        if not path.endswith(".unl"):
            path = f"{path}.unl"
        return path

    # ── Lab operations ──

    async def create_lab(
        self,
        name: str,
        path: str = "/",
        description: str = "",
        author: str = "eveng-compiler",
        version: int = 1,
    ) -> str:
        lab_path = f"{path.rstrip('/')}/{name}"
        await self._request("POST", "/labs", json={
            "path": path,
            "name": name,
            "description": description,
            "author": author,
            "version": str(version),
        })
        full_path = self._normalize_lab_path(lab_path)
        logger.info("Created lab: %s", full_path)
        return full_path

    async def delete_lab(self, path: str) -> None:
        path = self._normalize_lab_path(path)
        await self._request("DELETE", f"/labs{path}")
        logger.info("Deleted lab: %s", path)

    async def get_lab(self, path: str) -> dict:
        path = self._normalize_lab_path(path)
        result = await self._request("GET", f"/labs{path}")
        return result.get("data", {})

    async def list_labs(self, folder: str = "/") -> dict:
        result = await self._request("GET", f"/folders{folder}")
        return result.get("data", {})

    # ── Node operations ──

    async def create_node(
        self,
        lab_path: str,
        name: str,
        node_type: str = "iol",
        template: str = "i86bi_linux_l3",
        image: str = "",
        ram: int = 1024,
        cpu: int = 1,
        ethernet: int = 4,
        serial: int = 0,
        console: str = "telnet",
        left: int = 0,
        top: int = 0,
        icon: str = "Router.png",
        config: str = "",
    ) -> int:
        lab_path = self._normalize_lab_path(lab_path)
        payload: dict[str, Any] = {
            "name": name,
            "type": node_type,
            "template": template,
            "ram": str(ram),
            "cpu": cpu,
            "ethernet": ethernet,
            "serial": serial,
            "console": console,
            "left": str(left),
            "top": str(top),
            "icon": icon,
        }
        if image:
            payload["image"] = image
        if config:
            payload["config"] = config

        result = await self._request("POST", f"/labs{lab_path}/nodes", json=payload)
        node_id = result.get("data", {}).get("id", 0)
        logger.info("Created node %s (id=%d) in %s", name, node_id, lab_path)
        return int(node_id)

    async def delete_node(self, lab_path: str, node_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("DELETE", f"/labs{lab_path}/nodes/{node_id}")

    async def get_node(self, lab_path: str, node_id: int) -> dict:
        lab_path = self._normalize_lab_path(lab_path)
        result = await self._request("GET", f"/labs{lab_path}/nodes/{node_id}")
        return result.get("data", {})

    async def get_nodes(self, lab_path: str) -> dict:
        lab_path = self._normalize_lab_path(lab_path)
        result = await self._request("GET", f"/labs{lab_path}/nodes")
        return result.get("data", {})

    async def set_node_position(self, lab_path: str, node_id: int, x: int, y: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("PUT", f"/labs{lab_path}/nodes/{node_id}", json={
            "left": str(x), "top": str(y),
        })

    async def set_node_config_flag(self, lab_path: str, node_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("PUT", f"/labs{lab_path}/nodes/{node_id}", json={
            "config": "1",
        })
        logger.info("Set config flag for node %d", node_id)

    # ── Network operations ──

    async def create_network(
        self,
        lab_path: str,
        name: str = "Net",
        net_type: str = "bridge",
        visibility: int = 1,
    ) -> int:
        lab_path = self._normalize_lab_path(lab_path)
        result = await self._request("POST", f"/labs{lab_path}/networks", json={
            "count": 1,
            "name": name,
            "type": net_type,
            "visibility": str(visibility),
        })
        net_id = result.get("data", {}).get("id", 0)
        logger.info("Created network %s (id=%d)", name, net_id)
        return int(net_id)

    async def delete_network(self, lab_path: str, network_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("DELETE", f"/labs{lab_path}/networks/{network_id}")

    async def get_networks(self, lab_path: str) -> dict:
        lab_path = self._normalize_lab_path(lab_path)
        result = await self._request("GET", f"/labs{lab_path}/networks")
        return result.get("data", {})

    async def hide_network(self, lab_path: str, network_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("PUT", f"/labs{lab_path}/networks/{network_id}", json={
            "visibility": "0",
        })
        logger.info("Hidden network %d", network_id)

    async def add_text_object(
        self,
        lab_path: str,
        text: str,
        x: int = 0,
        y: int = 0,
        name: str = "",
        html: bool = True,
    ) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        try:
            await self._request("POST", f"/labs{lab_path}/textobjects", json={
                "data": text,
                "type": "text",
                "left": str(x),
                "top": str(y),
                "name": name or text[:30],
            })
        except Exception:
            pass

    # ── Interface / Link operations ──

    async def connect_interface(
        self, lab_path: str, node_id: int, interface_id: int, network_id: int
    ) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request(
            "PUT",
            f"/labs{lab_path}/nodes/{node_id}/interfaces",
            json={str(interface_id): str(network_id)},
        )
        logger.info(
            "Connected node %d iface %d to network %d", node_id, interface_id, network_id
        )

    async def create_p2p_link(
        self,
        lab_path: str,
        node1_id: int,
        node1_iface: int,
        node2_id: int,
        node2_iface: int,
    ) -> int:
        net_id = await self.create_network(
            lab_path,
            name=f"p2p_{node1_id}_{node2_id}",
            net_type="bridge",
        )
        await self.connect_interface(lab_path, node1_id, node1_iface, net_id)
        await self.connect_interface(lab_path, node2_id, node2_iface, net_id)
        return net_id

    # ── Node lifecycle ──

    async def start_node(self, lab_path: str, node_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("GET", f"/labs{lab_path}/nodes/{node_id}/start")
        logger.info("Started node %d", node_id)

    async def stop_node(self, lab_path: str, node_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("GET", f"/labs{lab_path}/nodes/{node_id}/stop")

    async def wipe_node(self, lab_path: str, node_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("GET", f"/labs{lab_path}/nodes/{node_id}/wipe")

    async def start_all(self, lab_path: str) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        nodes = await self.get_nodes(lab_path)
        for node_id in nodes:
            await self.start_node(lab_path, int(node_id))

    async def stop_all(self, lab_path: str) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        nodes = await self.get_nodes(lab_path)
        for node_id in nodes:
            await self.stop_node(lab_path, int(node_id))

    # ── Configuration ──

    async def set_startup_config(self, lab_path: str, node_id: int, config: str) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request(
            "PUT",
            f"/labs{lab_path}/configs/{node_id}",
            json={"id": str(node_id), "data": config},
        )
        logger.info("Set startup config for node %d (%d bytes)", node_id, len(config))

    async def get_node_config(self, lab_path: str, node_id: int) -> str:
        lab_path = self._normalize_lab_path(lab_path)
        result = await self._request("GET", f"/labs{lab_path}/configs/{node_id}")
        data = result.get("data", {})
        if isinstance(data, dict):
            return data.get("data", "")
        return str(data)

    async def export_node(self, lab_path: str, node_id: int) -> None:
        lab_path = self._normalize_lab_path(lab_path)
        await self._request("PUT", f"/labs{lab_path}/nodes/{node_id}/export")

    # ── Topology ──

    async def get_topology(self, lab_path: str) -> dict:
        lab_path = self._normalize_lab_path(lab_path)
        result = await self._request("GET", f"/labs{lab_path}/topology")
        return result.get("data", {})

    # ── Health ──

    async def health_check(self) -> bool:
        try:
            await self._request("GET", "/status")
            return True
        except Exception:
            return False
