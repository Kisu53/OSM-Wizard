"""HVAC System Step - Build HVAC systems based on BEM-Protocol rules."""

import re
from typing import Any

import openstudio

from ..core.step_base import StepBase
from ..core.report import StepReport
from ..protocols.bem_protocol import BEMProtocolParser, ProtocolRule
from ..templates.hvac_builder import HVACTemplateBuilder, NoneTemplate
from ..templates.dvm_template import DVMTemplate
from ..templates.ahu_template import AHUTemplate, VAVTemplate
from ..templates.fcu_template import FCUTemplate, SACTemplate, EIACTemplate, GIACTemplate


class HVACSystemStep(StepBase):
    """
    Step 04: Build HVAC systems based on BEM-Protocol rules.

    Parses BEM-Protocol text, matches zones, and creates appropriate
    HVAC equipment for each zone using template builders.
    """

    name = "HVACSystem"
    description = "Build HVAC systems from BEM-Protocol rules"
    step_number = 4

    # Map terminal types to template classes
    TEMPLATE_MAP: dict[str, type[HVACTemplateBuilder]] = {
        'VAV': VAVTemplate,
        'AHU': AHUTemplate,
        'FCU': FCUTemplate,
        'DVM': DVMTemplate,
        'SAC': SACTemplate,
        'EIAC': EIACTemplate,
        'GIAC': GIACTemplate,
        'NONE': NoneTemplate,
    }

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """
        Validate step arguments.

        Expected args:
            - protocol_text (str): BEM-Protocol rules text
            - default_chw_loop (str): Default CHW plant loop name
            - default_hw_loop (str): Default HW plant loop name
            - skip_existing (bool): Skip zones that already have HVAC
        """
        errors = []

        if 'protocol_text' not in args or not args['protocol_text'].strip():
            errors.append("protocol_text is required")

        return errors

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute HVAC system creation based on protocol."""
        report = self._create_report(args)
        self.model = model

        protocol_text = args.get('protocol_text', '')
        skip_existing = args.get('skip_existing', True)
        default_chw_loop = args.get('default_chw_loop', 'CHW_Loop')
        default_hw_loop = args.get('default_hw_loop', 'HW_Loop')

        # Parse protocol
        parser = BEMProtocolParser()
        parse_result = parser.parse(protocol_text)

        if not parse_result.is_valid:
            for error in parse_result.errors:
                report.add_error(error)
            return report

        # Get zone names
        zones = self.get_zones(model)
        zone_names = []
        zone_map: dict[str, openstudio.model.ThermalZone] = {}

        for zone in zones:
            if zone.name().is_initialized():
                name = zone.name().get()
                zone_names.append(name)
                zone_map[name] = zone

        # Match zones to rules
        parser.match_zones(parse_result, zone_names)

        # Check for unmatched zones
        matched_zones = set()
        for rule in parse_result.rules:
            matched_zones.update(rule.matched_zones)

        unmatched = set(zone_names) - matched_zones
        if unmatched:
            report.add_warning(f"{len(unmatched)} zones not matched by any rule")
            for zone_name in sorted(unmatched)[:5]:
                report.add_info(f"  Unmatched: {zone_name}")
            if len(unmatched) > 5:
                report.add_info(f"  ... and {len(unmatched) - 5} more")

        # Build HVAC for each matched zone
        template_instances: dict[str, HVACTemplateBuilder] = {}

        for rule in parse_result.rules:
            if not rule.is_valid or rule.terminal_type == "NONE":
                for zone_name in rule.matched_zones:
                    report.skipped_count += 1
                continue

            # Get or create template instance
            template_type = rule.terminal_type.upper()
            if template_type not in template_instances:
                template_class = self.TEMPLATE_MAP.get(template_type)
                if template_class is None:
                    report.add_error(f"Unknown terminal type: {template_type}")
                    continue
                template_instances[template_type] = template_class(model)

            template = template_instances[template_type]

            # Build plant config
            plant_config = {}
            if rule.plant_connection.loop_name:
                # Parse plant loop specification
                loop_name = rule.plant_connection.loop_name
                if 'CHW' in loop_name.upper():
                    plant_config['chw_loop'] = loop_name
                elif 'HW' in loop_name.upper():
                    plant_config['hw_loop'] = loop_name
                else:
                    # Assume it's a combined specification
                    plant_config['chw_loop'] = default_chw_loop
                    plant_config['hw_loop'] = default_hw_loop
            else:
                # Use defaults for systems that need plant loops
                if template_type in ('VAV', 'AHU', 'FCU'):
                    plant_config['chw_loop'] = default_chw_loop
                    plant_config['hw_loop'] = default_hw_loop

            # Process each zone
            for zone_name in rule.matched_zones:
                zone = zone_map.get(zone_name)
                if zone is None:
                    report.add_warning(f"Zone not found: {zone_name}")
                    continue

                # Check if zone already has HVAC
                if skip_existing and self._zone_has_hvac(zone):
                    report.skipped_count += 1
                    report.add_info(f"Skipped (has HVAC): {zone_name}")
                    continue

                # Build HVAC
                build_result = template.build_for_zone(
                    zone=zone,
                    air_loop_name=rule.air_loop,
                    plant_config=plant_config,
                )

                if build_result.success:
                    report.created_count += 1
                    for obj in build_result.created_objects:
                        report.add_info(f"Created: {obj}")
                else:
                    report.add_error(f"Failed for {zone_name}: {', '.join(build_result.errors)}")

                for warning in build_result.warnings:
                    report.add_warning(warning)

        # Summary
        report.add_info(f"Summary: Created HVAC for {report.created_count} zones, "
                       f"skipped {report.skipped_count} zones")

        return report

    def _zone_has_hvac(self, zone: openstudio.model.ThermalZone) -> bool:
        """Check if a zone already has HVAC equipment."""
        # Check for air loop connections
        if zone.airLoopHVAC().is_initialized():
            return True

        # Check for zone equipment
        equipment = zone.equipment()
        if len(equipment) > 0:
            return True

        return False
