"""Vendor platform definitions."""

from __future__ import annotations

from enum import Enum


class VendorPlatform(str, Enum):
    CISCO_IOS = "cisco_ios"
    CISCO_IOSXE = "cisco_iosxe"
    CISCO_IOSXR = "cisco_iosxr"
    CISCO_NXOS = "cisco_nxos"
    JUNIPER_JUNOS = "juniper_junos"
    ARISTA_EOS = "arista_eos"
    NOKIA_SROS = "nokia_sros"
    FRROUTING = "frrouting"

    @property
    def display_name(self) -> str:
        names = {
            "cisco_ios": "Cisco IOS",
            "cisco_iosxe": "Cisco IOS-XE",
            "cisco_iosxr": "Cisco IOS-XR",
            "cisco_nxos": "Cisco NX-OS",
            "juniper_junos": "Juniper JunOS",
            "arista_eos": "Arista EOS",
            "nokia_sros": "Nokia SR OS",
            "frrouting": "FRRouting",
        }
        return names[self.value]

    @property
    def eveng_image_prefix(self) -> str:
        prefixes = {
            "cisco_ios": "i86bi_linux_l3",
            "cisco_iosxe": "csr1000v",
            "cisco_iosxr": "xrv9k",
            "cisco_nxos": "nxosv9k",
            "juniper_junos": "vmx",
            "arista_eos": "veos",
            "nokia_sros": "sros",
            "frrouting": "linux",
        }
        return prefixes[self.value]

    @property
    def eveng_node_type(self) -> str:
        types = {
            "cisco_ios": "iol",
            "cisco_iosxe": "qemu",
            "cisco_iosxr": "qemu",
            "cisco_nxos": "qemu",
            "juniper_junos": "qemu",
            "arista_eos": "qemu",
            "nokia_sros": "qemu",
            "frrouting": "qemu",
        }
        return types[self.value]

    @property
    def supports_eigrp(self) -> bool:
        return self in (
            VendorPlatform.CISCO_IOS,
            VendorPlatform.CISCO_IOSXE,
            VendorPlatform.CISCO_NXOS,
            VendorPlatform.FRROUTING,
        )

    @property
    def netmiko_device_type(self) -> str:
        device_types = {
            "cisco_ios": "cisco_ios",
            "cisco_iosxe": "cisco_xe",
            "cisco_iosxr": "cisco_xr",
            "cisco_nxos": "cisco_nxos",
            "juniper_junos": "juniper_junos",
            "arista_eos": "arista_eos",
            "nokia_sros": "nokia_sros",
            "frrouting": "linux",
        }
        return device_types[self.value]

    @property
    def napalm_driver(self) -> str:
        drivers = {
            "cisco_ios": "ios",
            "cisco_iosxe": "ios",
            "cisco_iosxr": "iosxr",
            "cisco_nxos": "nxos",
            "juniper_junos": "junos",
            "arista_eos": "eos",
            "nokia_sros": "sros",
            "frrouting": "linux",
        }
        return drivers[self.value]

    @property
    def interface_naming(self) -> str:
        naming = {
            "cisco_ios": "Ethernet{slot}/{port}",
            "cisco_iosxe": "GigabitEthernet{slot}/{port}",
            "cisco_iosxr": "GigabitEthernet0/0/0/{port}",
            "cisco_nxos": "Ethernet1/{port}",
            "juniper_junos": "ge-0/0/{port}",
            "arista_eos": "Ethernet{port}",
            "nokia_sros": "1/1/{port}",
            "frrouting": "eth{port}",
        }
        return naming[self.value]
