from nac_validate import RuleBase, Violation


class Rule(RuleBase):
    id = "202"
    description = "Verify port addresses and prevent_forwarding match the port roles"
    severity = "HIGH"

    title = "PORT SETTINGS NOT SUPPORTED BY THE PORT ROLES"
    affected_items_label = "Ports with unsupported settings"
    explanation = """\
Hyperfabric only accepts some port settings with the matching roles and
state:
- ipv4_addresses and ipv6_addresses require the ROUTED_PORT role and a vrf
- prevent_forwarding requires the port to be enabled and its roles to be
  UNUSED_PORT, ROUTED_PORT or HOST_PORT (not FABRIC_PORT)
A port without enabled is enabled, unless the defaults say otherwise."""
    recommendation = """\
Configure addresses on routed ports with a VRF, and prevent forwarding only on
enabled ports that are not fabric ports:

  fabrics:
    - name: Fabric1
      vrfs:
        - name: VRF1
      nodes:
        - name: Leaf01
          model: HF6100-32D
          roles: [LEAF]
          ports:
            - name: Ethernet1_10
              roles: [ROUTED_PORT]
              vrf: VRF1
              ipv4_addresses: [10.1.0.1/24]
            - name: Ethernet1_11
              roles: [HOST_PORT]
              enabled: true
              prevent_forwarding: true"""

    PREVENT_FORWARDING_ROLES = ("UNUSED_PORT", "ROUTED_PORT", "HOST_PORT")
    # The module's default for enabled when neither the port nor the defaults set it
    DEFAULT_ENABLED = True

    @classmethod
    def _default_enabled(cls, inventory):
        """enabled from the defaults, as the module falls back to it."""
        defaults = ((inventory.get("defaults") or {}).get("hyperfabric") or {}).get("fabrics") or {}
        ports = ((defaults.get("nodes") or {}).get("ports")) or {}
        enabled = ports.get("enabled")
        return cls.DEFAULT_ENABLED if enabled is None else enabled

    @classmethod
    def match(cls, inventory):
        violations = []
        default_enabled = cls._default_enabled(inventory)
        for fabric in (inventory.get("hyperfabric") or {}).get("fabrics") or []:
            fabric_name = fabric.get("name")
            for node in fabric.get("nodes") or []:
                node_name = node.get("name")
                for port in node.get("ports") or []:
                    name = port.get("name")
                    roles = port.get("roles") or []
                    problems = []

                    addresses = [f for f in ("ipv4_addresses", "ipv6_addresses") if port.get(f)]
                    if addresses:
                        if "ROUTED_PORT" not in roles:
                            problems.append(f"{' and '.join(addresses)} require the ROUTED_PORT role")
                        if port.get("vrf") is None:
                            problems.append(f"{' and '.join(addresses)} require a vrf")

                    if port.get("prevent_forwarding") is True:
                        enabled = port.get("enabled")
                        if (default_enabled if enabled is None else enabled) is not True:
                            problems.append("prevent_forwarding requires the port to be enabled")
                        other = [r for r in roles if r not in cls.PREVENT_FORWARDING_ROLES]
                        if other:
                            problems.append(f"prevent_forwarding is not supported with role {', '.join(other)}")

                    for problem in problems:
                        violations.append(
                            Violation(
                                message=f"port {name} of node {node_name}: {problem}",
                                path=f"hyperfabric.fabrics[name={fabric_name}].nodes[name={node_name}].ports[name={name}]",
                                details={"fabric": fabric_name, "node": node_name, "port": name, "roles": roles},
                            )
                        )
        return violations
