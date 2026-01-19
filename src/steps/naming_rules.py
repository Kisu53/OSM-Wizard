"""Naming Rules Step - Enforce naming conventions on OSM objects."""

import re
from pathlib import Path
from typing import Any

import openstudio
import yaml

from ..core.step_base import StepBase
from ..core.report import StepReport


class NamingRulesStep(StepBase):
    """
    Step 01: Enforce naming conventions on zones, surfaces, and subsurfaces.

    Validates object names against configurable regex patterns and optionally
    renames non-compliant objects.
    """

    name = "NamingRules"
    description = "Enforce naming conventions on model objects"
    step_number = 1

    def __init__(self, config_path: str | Path | None = None):
        """
        Initialize with optional config path.

        Args:
            config_path: Path to naming_rules.yaml. If None, uses default config.
        """
        super().__init__()
        self.config_path = config_path
        self.config: dict = {}

    def _load_config(self) -> dict:
        """Load naming rules configuration from YAML file."""
        if self.config_path is None:
            # Default config path
            default_path = Path(__file__).parent.parent.parent / "config" / "naming_rules.yaml"
            if default_path.exists():
                self.config_path = default_path
            else:
                return {}

        with open(self.config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """
        Validate step arguments.

        Expected args:
            - auto_rename (bool): Whether to automatically rename non-compliant objects
            - config_path (str): Optional override for config file path
        """
        errors = []

        if 'auto_rename' in args and not isinstance(args['auto_rename'], bool):
            errors.append("auto_rename must be a boolean")

        if 'config_path' in args:
            config_path = Path(args['config_path'])
            if not config_path.exists():
                errors.append(f"Config file not found: {config_path}")

        return errors

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute naming rules validation and optional renaming."""
        report = self._create_report(args)
        self.model = model

        # Load config
        if 'config_path' in args:
            self.config_path = args['config_path']
        self.config = self._load_config()

        if not self.config:
            report.add_warning("No naming rules configuration found. Skipping validation.")
            return report

        auto_rename = args.get('auto_rename', False)

        # Validate zones/spaces
        self._validate_zones(model, report, auto_rename)

        # Validate surfaces
        self._validate_surfaces(model, report, auto_rename)

        # Validate subsurfaces
        self._validate_subsurfaces(model, report, auto_rename)

        return report

    def _validate_zones(
        self,
        model: openstudio.model.Model,
        report: StepReport,
        auto_rename: bool
    ) -> None:
        """Validate thermal zone names."""
        zone_config = self.config.get('zones', {})
        pattern = zone_config.get('pattern')

        if not pattern:
            report.add_info("No zone naming pattern configured")
            return

        regex = re.compile(pattern)
        zones = self.get_zones(model)

        for zone in zones:
            name = zone.name().get() if zone.name().is_initialized() else ""

            if not regex.match(name):
                if auto_rename:
                    # Generate compliant name
                    new_name = self._generate_compliant_zone_name(name, zone_config)
                    zone.setName(new_name)
                    report.modified_count += 1
                    report.add_info(f"Renamed zone: '{name}' → '{new_name}'")
                else:
                    report.add_warning(f"Zone name does not match pattern: '{name}'")
            else:
                report.skipped_count += 1

    def _validate_surfaces(
        self,
        model: openstudio.model.Model,
        report: StepReport,
        auto_rename: bool
    ) -> None:
        """Validate surface names."""
        surface_config = self.config.get('surfaces', {})
        pattern = surface_config.get('pattern')

        if not pattern:
            report.add_info("No surface naming pattern configured")
            return

        regex = re.compile(pattern)
        surfaces = self.get_surfaces(model)

        for surface in surfaces:
            name = surface.name().get() if surface.name().is_initialized() else ""

            if not regex.match(name):
                if auto_rename:
                    new_name = self._generate_compliant_surface_name(surface)
                    surface.setName(new_name)
                    report.modified_count += 1
                    report.add_info(f"Renamed surface: '{name}' → '{new_name}'")
                else:
                    report.add_warning(f"Surface name does not match pattern: '{name}'")
            else:
                report.skipped_count += 1

    def _validate_subsurfaces(
        self,
        model: openstudio.model.Model,
        report: StepReport,
        auto_rename: bool
    ) -> None:
        """Validate subsurface names."""
        subsurface_config = self.config.get('subsurfaces', {})
        pattern = subsurface_config.get('pattern')

        if not pattern:
            report.add_info("No subsurface naming pattern configured")
            return

        regex = re.compile(pattern)
        subsurfaces = self.get_subsurfaces(model)

        for subsurface in subsurfaces:
            name = subsurface.name().get() if subsurface.name().is_initialized() else ""

            if not regex.match(name):
                if auto_rename:
                    new_name = self._generate_compliant_subsurface_name(subsurface)
                    subsurface.setName(new_name)
                    report.modified_count += 1
                    report.add_info(f"Renamed subsurface: '{name}' → '{new_name}'")
                else:
                    report.add_warning(f"Subsurface name does not match pattern: '{name}'")
            else:
                report.skipped_count += 1

    def _generate_compliant_zone_name(self, original_name: str, config: dict) -> str:
        """
        Generate a compliant zone name from the original.

        This is a basic implementation that tries to parse and reformat the name.
        """
        # Try to extract components from the original name
        parts = re.split(r'[_\-\s]+', original_name)

        if len(parts) >= 3:
            space_type = parts[0].capitalize()
            floor = parts[1].upper()
            sequence = parts[2]
            return f"{space_type}_{floor}_{sequence}"

        # Fallback: use original with sanitization
        sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', original_name)
        return f"Zone_{sanitized}"

    def _generate_compliant_surface_name(self, surface: openstudio.model.Surface) -> str:
        """Generate a compliant surface name."""
        # Get parent space name
        space = surface.space()
        space_name = "Unknown"
        if not space.empty():
            space_obj = space.get()
            if space_obj.name().is_initialized():
                space_name = space_obj.name().get()

        # Get surface type
        surface_type = surface.surfaceType()

        # Get direction from outward normal
        normal = surface.outwardNormal()
        direction = self._get_direction_from_normal(normal)

        return f"{space_name}_{surface_type}_{direction}"

    def _generate_compliant_subsurface_name(self, subsurface: openstudio.model.SubSurface) -> str:
        """Generate a compliant subsurface name."""
        # Get parent surface name
        surface = subsurface.surface()
        surface_name = "Unknown"
        if not surface.empty():
            surface_obj = surface.get()
            if surface_obj.name().is_initialized():
                surface_name = surface_obj.name().get()

        # Get subsurface type
        subsurface_type = subsurface.subSurfaceType()
        type_short = "Window" if "Window" in subsurface_type else "Door"

        # Simple sequence number
        return f"{surface_name}_{type_short}_01"

    def _get_direction_from_normal(self, normal: openstudio.Vector3d) -> str:
        """Get cardinal direction from outward normal vector."""
        x, y = normal.x(), normal.y()

        if abs(x) > abs(y):
            return "E" if x > 0 else "W"
        elif abs(y) > abs(x):
            return "N" if y > 0 else "S"
        else:
            return ""
