"""BEM-Protocol DSL Parser and Validator.

DSL Format: (ZoneMask) > Terminal > AirLoop >> PlantLoop > HeatSource > HeatRejection

Examples:
    (Office_.*) > VAV > A_01 >> P_CHW > CH_01 > CT_01
    (Restroom_.*) > FCU > A_02 >> P_HW > B_01
    (Corridor_.*|Stair_.*) > NONE
"""

import re
from dataclasses import dataclass, field
from typing import Any
from enum import Enum


class TerminalType(Enum):
    """Supported terminal types."""
    VAV = "VAV"
    FCU = "FCU"
    DVM = "DVM"  # Samsung VRF
    SAC = "SAC"  # Split AC
    AHU = "AHU"  # AHU direct
    EIAC = "EIAC"  # Individual AC
    GIAC = "GIAC"  # Individual AC
    NONE = "NONE"


@dataclass
class PlantConnection:
    """Plant loop connection definition."""
    loop_name: str = ""
    heat_source: str = ""
    heat_rejection: str = ""


@dataclass
class ProtocolRule:
    """A single BEM-Protocol rule."""
    line_number: int
    raw_text: str

    # Parsed components
    zone_pattern: str = ""
    terminal_type: str = ""
    air_loop: str = ""
    plant_connection: PlantConnection = field(default_factory=PlantConnection)

    # Validation results
    is_valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    # Matching results
    matched_zones: list[str] = field(default_factory=list)


@dataclass
class ProtocolParseResult:
    """Result of parsing BEM-Protocol text."""
    rules: list[ProtocolRule] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Check if all rules are valid and there are no parse errors."""
        return len(self.errors) == 0 and all(r.is_valid for r in self.rules)

    @property
    def total_matched_zones(self) -> int:
        """Get total number of matched zones across all rules."""
        zones = set()
        for rule in self.rules:
            zones.update(rule.matched_zones)
        return len(zones)


class BEMProtocolParser:
    """Parser for BEM-Protocol DSL."""

    # Regex patterns for parsing
    RULE_PATTERN = re.compile(
        r'^\s*'
        r'\(([^)]+)\)'           # Zone pattern in parentheses
        r'\s*>\s*'               # Separator
        r'(\w+)'                 # Terminal type
        r'(?:\s*>\s*(\w+))?'     # Optional air loop
        r'(?:\s*>>\s*'           # Optional plant section
        r'(\w+)'                 # Plant loop
        r'(?:\s*>\s*(\w+))?'     # Optional heat source
        r'(?:\s*>\s*(\w+))?'     # Optional heat rejection
        r')?'
        r'\s*$'
    )

    # Valid terminal types
    VALID_TERMINALS = {t.value for t in TerminalType}

    def __init__(self, priority_policy: str = "top_to_bottom"):
        """
        Initialize the parser.

        Args:
            priority_policy: How to handle duplicate zone matches.
                - "top_to_bottom": First matching rule wins
                - "most_specific": More specific pattern wins
                - "explicit": Use explicit priority values
        """
        self.priority_policy = priority_policy

    def parse(self, text: str) -> ProtocolParseResult:
        """
        Parse BEM-Protocol text.

        Args:
            text: Multi-line protocol text

        Returns:
            ProtocolParseResult with parsed rules and validation info
        """
        result = ProtocolParseResult()

        lines = text.strip().split('\n')

        for i, line in enumerate(lines, 1):
            # Skip empty lines and comments
            line = line.strip()
            if not line or line.startswith('#'):
                continue

            rule = self._parse_line(i, line)
            result.rules.append(rule)

            # Collect errors/warnings
            result.errors.extend([f"Line {i}: {e}" for e in rule.errors])
            result.warnings.extend([f"Line {i}: {w}" for w in rule.warnings])

        return result

    def _parse_line(self, line_number: int, line: str) -> ProtocolRule:
        """Parse a single protocol line."""
        rule = ProtocolRule(line_number=line_number, raw_text=line)

        match = self.RULE_PATTERN.match(line)
        if not match:
            rule.is_valid = False
            rule.errors.append(f"Invalid syntax: {line}")
            return rule

        # Extract matched groups
        zone_pattern = match.group(1)
        terminal = match.group(2).upper()
        air_loop = match.group(3) or ""
        plant_loop = match.group(4) or ""
        heat_source = match.group(5) or ""
        heat_rejection = match.group(6) or ""

        # Validate zone pattern (must be valid regex)
        try:
            re.compile(zone_pattern)
            rule.zone_pattern = zone_pattern
        except re.error as e:
            rule.is_valid = False
            rule.errors.append(f"Invalid zone regex: {e}")

        # Validate terminal type
        if terminal not in self.VALID_TERMINALS:
            rule.is_valid = False
            rule.errors.append(
                f"Unknown terminal type: {terminal}. "
                f"Valid types: {', '.join(sorted(self.VALID_TERMINALS))}"
            )
        else:
            rule.terminal_type = terminal

        # Store air loop
        rule.air_loop = air_loop

        # Store plant connection
        rule.plant_connection = PlantConnection(
            loop_name=plant_loop,
            heat_source=heat_source,
            heat_rejection=heat_rejection
        )

        # Validation warnings
        if terminal != "NONE" and not air_loop and terminal not in ("FCU", "DVM", "SAC", "EIAC", "GIAC"):
            rule.warnings.append(f"No air loop specified for {terminal}")

        return rule

    def match_zones(
        self,
        result: ProtocolParseResult,
        zone_names: list[str]
    ) -> dict[str, ProtocolRule]:
        """
        Match zone names to protocol rules.

        Args:
            result: Parsed protocol result
            zone_names: List of zone names from the model

        Returns:
            Dictionary mapping zone names to their matched rules
        """
        zone_assignments: dict[str, ProtocolRule] = {}
        unmatched_zones: list[str] = []

        for zone_name in zone_names:
            matched_rule = None

            for rule in result.rules:
                if not rule.is_valid:
                    continue

                try:
                    if re.match(rule.zone_pattern, zone_name):
                        if self.priority_policy == "top_to_bottom":
                            # First match wins
                            if matched_rule is None:
                                matched_rule = rule
                                rule.matched_zones.append(zone_name)
                        # TODO: Implement other priority policies
                except re.error:
                    continue

            if matched_rule:
                zone_assignments[zone_name] = matched_rule
            else:
                unmatched_zones.append(zone_name)

        # Add warnings for unmatched zones
        if unmatched_zones:
            result.warnings.append(
                f"{len(unmatched_zones)} zones not matched by any rule"
            )

        # Check for rules with zero matches
        for rule in result.rules:
            if rule.is_valid and len(rule.matched_zones) == 0:
                result.errors.append(
                    f"Line {rule.line_number}: Pattern '{rule.zone_pattern}' "
                    f"matches zero zones"
                )
                rule.is_valid = False

        return zone_assignments

    def validate(
        self,
        text: str,
        zone_names: list[str]
    ) -> ProtocolParseResult:
        """
        Parse and validate protocol against zone names.

        Args:
            text: Protocol text
            zone_names: List of zone names from the model

        Returns:
            ProtocolParseResult with full validation
        """
        result = self.parse(text)
        self.match_zones(result, zone_names)
        return result


def generate_preview_table(
    result: ProtocolParseResult,
    zone_assignments: dict[str, ProtocolRule]
) -> str:
    """
    Generate a preview table showing zone assignments.

    Returns:
        Formatted string table
    """
    lines = []
    lines.append("=" * 80)
    lines.append("BEM-Protocol Preview")
    lines.append("=" * 80)
    lines.append("")

    # Summary
    lines.append(f"Total rules: {len(result.rules)}")
    lines.append(f"Valid rules: {sum(1 for r in result.rules if r.is_valid)}")
    lines.append(f"Matched zones: {len(zone_assignments)}")
    lines.append("")

    # Errors
    if result.errors:
        lines.append("ERRORS:")
        for err in result.errors:
            lines.append(f"  ✗ {err}")
        lines.append("")

    # Warnings
    if result.warnings:
        lines.append("WARNINGS:")
        for warn in result.warnings:
            lines.append(f"  ⚠ {warn}")
        lines.append("")

    # Zone assignments by rule
    lines.append("-" * 80)
    lines.append("Zone Assignments:")
    lines.append("-" * 80)

    for rule in result.rules:
        if not rule.is_valid:
            continue

        lines.append(f"\nRule {rule.line_number}: ({rule.zone_pattern}) > {rule.terminal_type}")
        lines.append(f"  Matched {len(rule.matched_zones)} zones:")

        for zone in sorted(rule.matched_zones)[:10]:  # Limit to first 10
            lines.append(f"    • {zone}")

        if len(rule.matched_zones) > 10:
            lines.append(f"    ... and {len(rule.matched_zones) - 10} more")

    return "\n".join(lines)


# Example auto-detection from zone names
def suggest_protocol_from_zones(zone_names: list[str]) -> str:
    """
    Analyze zone names and suggest BEM-Protocol rules.

    This function looks for common patterns in zone names and generates
    suggested protocol rules.

    Args:
        zone_names: List of zone names

    Returns:
        Suggested protocol text
    """
    # Analyze zone naming patterns
    patterns: dict[str, set[str]] = {}

    for zone in zone_names:
        # Try to extract system code from zone name
        # Pattern: {Floor}_{SpaceType}_{SystemCode}
        parts = zone.rsplit('_', 1)
        if len(parts) >= 2:
            system_code = parts[-1]
            # Extract base system type (e.g., "DVM" from "DVM_G1")
            base_type = re.match(r'([A-Za-z]+)', system_code)
            if base_type:
                base = base_type.group(1).upper()
                if base not in patterns:
                    patterns[base] = set()
                patterns[base].add(zone)

    # Generate suggested rules
    lines = ["# Auto-generated BEM-Protocol suggestions", ""]

    for system_type, zones in sorted(patterns.items()):
        # Create a regex pattern that matches these zones
        if system_type in ("DVM", "AHU", "FCU", "SAC", "EIAC", "GIAC"):
            pattern = f".*_{system_type}.*"
            lines.append(f"({pattern}) > {system_type}")

    if not lines[2:]:  # No patterns found
        lines.append("# No recognizable patterns found in zone names")
        lines.append("# Please define rules manually")

    return "\n".join(lines)
