"""Vendor driver plugin architecture."""

from eveng_compiler.drivers.base import DriverRegistry, VendorDriver, get_registry, register_all_drivers

__all__ = [
    "DriverRegistry",
    "VendorDriver",
    "get_registry",
    "register_all_drivers",
]
