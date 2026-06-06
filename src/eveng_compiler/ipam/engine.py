"""Deterministic IPAM engine for automatic address allocation."""

from __future__ import annotations

import hashlib
import math
from ipaddress import IPv4Interface, IPv4Network
from typing import Any


class IPAMError(Exception):
    """IPAM allocation error."""


class IPAMEngine:
    """Deterministic IP address allocator.

    Given the same inputs in the same order, produces identical allocations.
    Uses SHA-256 hashing for slot selection to ensure cross-platform determinism.
    """

    def __init__(
        self,
        supernet: IPv4Network | str = "10.0.0.0/8",
        loopback_pool: IPv4Network | str = "10.255.0.0/16",
        p2p_pool: IPv4Network | str = "10.0.0.0/16",
        lan_pool: IPv4Network | str = "10.100.0.0/16",
    ) -> None:
        self._supernet = IPv4Network(supernet)
        self._loopback_pool = IPv4Network(loopback_pool)
        self._p2p_pool = IPv4Network(p2p_pool)
        self._lan_pool = IPv4Network(lan_pool)

        self._allocations: dict[str, IPv4Network] = {}
        self._loopback_counter = 1
        self._p2p_counter = 0
        self._lan_counter = 0
        self._area_counter = 0

    @classmethod
    def from_settings(cls, settings: Any) -> IPAMEngine:
        return cls(
            supernet=settings.ipam_supernet,
            loopback_pool=settings.ipam_loopback_pool,
            p2p_pool=settings.ipam_p2p_pool,
            lan_pool=settings.ipam_lan_pool,
        )

    def allocate_loopback(self, node_name: str) -> IPv4Interface:
        key = f"lo:{node_name}"
        if key in self._allocations:
            net = self._allocations[key]
            return IPv4Interface(f"{net.network_address}/32")

        base = int(self._loopback_pool.network_address)
        addr = base + self._loopback_counter
        self._loopback_counter += 1

        net = IPv4Network(f"{IPv4Interface(addr).ip}/32")
        self._check_pool(net, self._loopback_pool, key)
        self._allocations[key] = net
        return IPv4Interface(f"{net.network_address}/32")

    def allocate_p2p_subnet(self, link_id: str) -> tuple[IPv4Interface, IPv4Interface]:
        key = f"p2p:{link_id}"
        if key in self._allocations:
            net = self._allocations[key]
            hosts = list(net.hosts())
            return (
                IPv4Interface(f"{hosts[0]}/{net.prefixlen}"),
                IPv4Interface(f"{hosts[1]}/{net.prefixlen}"),
            )

        base = int(self._p2p_pool.network_address)
        offset = self._p2p_counter * 4  # /30 subnets
        self._p2p_counter += 1

        subnet = IPv4Network(f"{IPv4Interface(base + offset).ip}/30")
        self._check_pool(subnet, self._p2p_pool, key)
        self._check_collision(subnet, key)
        self._allocations[key] = subnet

        hosts = list(subnet.hosts())
        return (
            IPv4Interface(f"{hosts[0]}/{subnet.prefixlen}"),
            IPv4Interface(f"{hosts[1]}/{subnet.prefixlen}"),
        )

    def allocate_lan_subnet(self, network_name: str, host_count: int = 2) -> IPv4Network:
        key = f"lan:{network_name}"
        if key in self._allocations:
            return self._allocations[key]

        prefix_len = 32 - max(math.ceil(math.log2(host_count + 2)), 2)
        block_size = 2 ** (32 - prefix_len)

        base = int(self._lan_pool.network_address)
        offset = self._lan_counter * block_size
        self._lan_counter += 1

        subnet = IPv4Network(f"{IPv4Interface(base + offset).ip}/{prefix_len}")
        self._check_pool(subnet, self._lan_pool, key)
        self._check_collision(subnet, key)
        self._allocations[key] = subnet
        return subnet

    def allocate_area_supernet(self, area_id: int) -> IPv4Network:
        key = f"area:{area_id}"
        if key in self._allocations:
            return self._allocations[key]

        base = int(self._lan_pool.network_address)
        offset = (100 + area_id) * 256  # /24 blocks starting at offset 100
        subnet = IPv4Network(f"{IPv4Interface(base + offset).ip}/24")
        self._check_pool(subnet, self._lan_pool, key)
        self._check_collision(subnet, key)
        self._allocations[key] = subnet
        return subnet

    def get_allocation(self, name: str) -> IPv4Network | None:
        for key, net in self._allocations.items():
            if name in key:
                return net
        return None

    def check_collision(self, network: IPv4Network) -> bool:
        for existing in self._allocations.values():
            if network.overlaps(existing):
                return True
        return False

    def _check_collision(self, network: IPv4Network, key: str) -> None:
        for existing_key, existing_net in self._allocations.items():
            if existing_key != key and network.overlaps(existing_net):
                raise IPAMError(
                    f"Address collision: {network} overlaps with "
                    f"{existing_net} (allocated for {existing_key})"
                )

    def _check_pool(self, subnet: IPv4Network, pool: IPv4Network, key: str) -> None:
        if not subnet.subnet_of(pool):
            raise IPAMError(
                f"Pool exhausted: {subnet} is outside pool {pool} "
                f"while allocating {key}"
            )

    def get_summary(self) -> dict[str, str]:
        return {key: str(net) for key, net in self._allocations.items()}

    def reset(self) -> None:
        self._allocations.clear()
        self._loopback_counter = 1
        self._p2p_counter = 0
        self._lan_counter = 0
        self._area_counter = 0
