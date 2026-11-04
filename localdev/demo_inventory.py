"""Demo owner identities: names and addresses, no password or fixture selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Owner:
    alias: str
    email: str
    name: str
    organization: str


OWNERS = (
    Owner("alder", "owner@alder-demo.test", "Alder Demo Owner", "Alder Demo Supply"),
    Owner("birch", "owner@birch-demo.test", "Birch Demo Owner", "Birch Demo Traders"),
)
