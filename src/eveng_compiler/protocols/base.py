"""Abstract protocol module interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Topology, TopologyIntent

if TYPE_CHECKING:
    from eveng_compiler.ipam.engine import IPAMEngine


class ProtocolModule(ABC):
    """Base class for all protocol modules.

    A protocol module is responsible for:
    1. Interpreting protocol intent from the LLM
    2. Resolving protocol configuration with real addresses
    3. Validating protocol configuration feasibility
    4. Producing validation requirements for post-deploy checks
    """

    @property
    @abstractmethod
    def protocol_type(self) -> ProtocolType:
        ...

    @abstractmethod
    def compile(
        self,
        intent: TopologyIntent,
        topology: Topology,
        ipam: IPAMEngine,
    ) -> dict[str, ProtocolConfig]:
        """Compile protocol intent into per-node ProtocolConfig updates.

        Returns a dict of node_name -> ProtocolConfig with this protocol's
        fields populated. The caller merges these into the master config.
        """

    @abstractmethod
    def validate_intent(self, intent: TopologyIntent, topology: Topology) -> list[str]:
        """Return a list of validation errors (empty = valid)."""

    @abstractmethod
    def get_validation_checks(self, topology: Topology) -> list[ValidationCheck]:
        """Return post-deployment validation checks for this protocol."""


class ValidationCheck:
    """A single post-deployment validation check."""

    def __init__(
        self,
        name: str,
        node: str,
        protocol: ProtocolType,
        command: str,
        expected: str,
        description: str = "",
    ):
        self.name = name
        self.node = node
        self.protocol = protocol
        self.command = command
        self.expected = expected
        self.description = description
