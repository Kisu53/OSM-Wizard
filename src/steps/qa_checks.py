"""QA Checks Step - Quality assurance validation for the model."""

from typing import Any
from dataclasses import dataclass, field

import openstudio

from ..core.step_base import StepBase
from ..core.report import StepReport


@dataclass
class QAIssue:
    """Represents a QA issue found during checks."""
    severity: str  # "error", "warning", "info"
    category: str
    message: str
    object_name: str = ""


class QAChecksStep(StepBase):
    """
    Step 08: Run quality assurance checks on the model.

    Validates:
    - Missing thermostats
    - Missing setpoint schedules
    - Unconnected zones
    - Loop issues
    - Surface/subsurface issues
    - Missing loads
    - Sizing issues
    """

    name = "QAChecks"
    description = "Run quality assurance checks"
    step_number = 8

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """Validate step arguments."""
        return []

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute QA checks."""
        report = self._create_report(args)
        self.model = model

        issues: list[QAIssue] = []

        # Run all checks
        issues.extend(self._check_thermostats(model))
        issues.extend(self._check_hvac_connections(model))
        issues.extend(self._check_plant_loops(model))
        issues.extend(self._check_surfaces(model))
        issues.extend(self._check_internal_loads(model))
        issues.extend(self._check_schedules(model))
        issues.extend(self._check_sizing(model))

        # Categorize and report issues
        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]
        infos = [i for i in issues if i.severity == "info"]

        # Add to report
        for issue in errors:
            report.add_error(f"[{issue.category}] {issue.message}")

        for issue in warnings:
            report.add_warning(f"[{issue.category}] {issue.message}")

        for issue in infos:
            report.add_info(f"[{issue.category}] {issue.message}")

        # Summary
        report.add_info("=" * 50)
        report.add_info("QA Summary")
        report.add_info("=" * 50)
        report.add_info(f"Errors: {len(errors)}")
        report.add_info(f"Warnings: {len(warnings)}")
        report.add_info(f"Info: {len(infos)}")

        if len(errors) > 0:
            report.success = False
        else:
            report.add_info("Model passed QA checks (no critical errors)")

        return report

    def _check_thermostats(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for missing or incomplete thermostats."""
        issues = []
        zones = self.get_zones(model)

        zones_without_thermostat = []
        zones_without_heating_schedule = []
        zones_without_cooling_schedule = []

        for zone in zones:
            zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

            # Check for thermostat
            thermostat = zone.thermostatSetpointDualSetpoint()
            if thermostat.empty():
                zones_without_thermostat.append(zone_name)
                continue

            tstat = thermostat.get()

            # Check for heating schedule
            heating_schedule = tstat.heatingSetpointTemperatureSchedule()
            if heating_schedule.empty():
                zones_without_heating_schedule.append(zone_name)

            # Check for cooling schedule
            cooling_schedule = tstat.coolingSetpointTemperatureSchedule()
            if cooling_schedule.empty():
                zones_without_cooling_schedule.append(zone_name)

        if zones_without_thermostat:
            issues.append(QAIssue(
                severity="warning",
                category="Thermostat",
                message=f"{len(zones_without_thermostat)} zones without thermostat: "
                       f"{', '.join(zones_without_thermostat[:5])}"
                       f"{'...' if len(zones_without_thermostat) > 5 else ''}"
            ))

        if zones_without_heating_schedule:
            issues.append(QAIssue(
                severity="error",
                category="Thermostat",
                message=f"{len(zones_without_heating_schedule)} zones without heating setpoint schedule"
            ))

        if zones_without_cooling_schedule:
            issues.append(QAIssue(
                severity="error",
                category="Thermostat",
                message=f"{len(zones_without_cooling_schedule)} zones without cooling setpoint schedule"
            ))

        return issues

    def _check_hvac_connections(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for HVAC connection issues."""
        issues = []
        zones = self.get_zones(model)

        zones_without_hvac = []
        zones_with_multiple_air_loops = []

        for zone in zones:
            zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

            # Check for HVAC
            has_air_loop = zone.airLoopHVAC().is_initialized()
            has_equipment = len(zone.equipment()) > 0

            if not has_air_loop and not has_equipment:
                # Check if it should be conditioned (not in unconditioned list)
                if not self._is_unconditioned_space(zone_name):
                    zones_without_hvac.append(zone_name)

        if zones_without_hvac:
            issues.append(QAIssue(
                severity="warning",
                category="HVAC",
                message=f"{len(zones_without_hvac)} conditioned zones without HVAC: "
                       f"{', '.join(zones_without_hvac[:5])}"
                       f"{'...' if len(zones_without_hvac) > 5 else ''}"
            ))

        # Check air loops
        air_loops = list(model.getAirLoopHVACs())
        for air_loop in air_loops:
            loop_name = air_loop.name().get() if air_loop.name().is_initialized() else "Unnamed"

            # Check supply components
            supply_components = air_loop.supplyComponents()
            if len(supply_components) < 3:  # Minimum: inlet node, outlet node, something
                issues.append(QAIssue(
                    severity="warning",
                    category="HVAC",
                    message=f"Air loop '{loop_name}' may be incomplete (few supply components)"
                ))

            # Check demand components
            demand_components = air_loop.demandComponents()
            if len(demand_components) < 3:
                issues.append(QAIssue(
                    severity="warning",
                    category="HVAC",
                    message=f"Air loop '{loop_name}' has no demand connections"
                ))

        return issues

    def _check_plant_loops(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for plant loop issues."""
        issues = []
        plant_loops = list(model.getPlantLoops())

        for plant_loop in plant_loops:
            loop_name = plant_loop.name().get() if plant_loop.name().is_initialized() else "Unnamed"

            # Check supply side
            supply_components = plant_loop.supplyComponents()
            has_supply_equipment = False
            for comp in supply_components:
                comp_type = comp.iddObjectType().valueName()
                if 'Chiller' in comp_type or 'Boiler' in comp_type or 'WaterHeater' in comp_type:
                    has_supply_equipment = True
                    break

            if not has_supply_equipment and len(supply_components) > 2:
                issues.append(QAIssue(
                    severity="warning",
                    category="Plant",
                    message=f"Plant loop '{loop_name}' has no supply equipment (chiller/boiler)"
                ))

            # Check demand side
            demand_components = plant_loop.demandComponents()
            if len(demand_components) <= 2:  # Just nodes
                issues.append(QAIssue(
                    severity="info",
                    category="Plant",
                    message=f"Plant loop '{loop_name}' has no demand connections"
                ))

            # Check sizing
            sizing = plant_loop.sizingPlant()
            if sizing.loopType() == "":
                issues.append(QAIssue(
                    severity="warning",
                    category="Plant",
                    message=f"Plant loop '{loop_name}' has no loop type set"
                ))

        return issues

    def _check_surfaces(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for surface issues."""
        issues = []
        surfaces = self.get_surfaces(model)

        surfaces_without_construction = []
        surfaces_with_wrong_boundary = []

        for surface in surfaces:
            surface_name = surface.name().get() if surface.name().is_initialized() else "Unnamed"

            # Check construction
            if surface.construction().empty():
                surfaces_without_construction.append(surface_name)

        if surfaces_without_construction:
            issues.append(QAIssue(
                severity="warning",
                category="Surfaces",
                message=f"{len(surfaces_without_construction)} surfaces without construction"
            ))

        # Check subsurfaces
        subsurfaces = self.get_subsurfaces(model)
        subsurfaces_without_construction = []

        for subsurface in subsurfaces:
            sub_name = subsurface.name().get() if subsurface.name().is_initialized() else "Unnamed"

            if subsurface.construction().empty():
                subsurfaces_without_construction.append(sub_name)

        if subsurfaces_without_construction:
            issues.append(QAIssue(
                severity="warning",
                category="Surfaces",
                message=f"{len(subsurfaces_without_construction)} subsurfaces without construction"
            ))

        return issues

    def _check_internal_loads(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for internal load issues."""
        issues = []
        spaces = self.get_spaces(model)

        spaces_without_loads = []

        for space in spaces:
            space_name = space.name().get() if space.name().is_initialized() else "Unnamed"

            has_people = len(space.people()) > 0
            has_lights = len(space.lights()) > 0
            has_equipment = len(space.electricEquipment()) > 0

            # Skip storage, mechanical, etc.
            if self._is_low_load_space(space_name):
                continue

            if not has_people and not has_lights and not has_equipment:
                spaces_without_loads.append(space_name)

        if spaces_without_loads:
            issues.append(QAIssue(
                severity="info",
                category="Loads",
                message=f"{len(spaces_without_loads)} spaces without internal loads: "
                       f"{', '.join(spaces_without_loads[:5])}"
                       f"{'...' if len(spaces_without_loads) > 5 else ''}"
            ))

        return issues

    def _check_schedules(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for schedule issues."""
        issues = []

        # Check for always-on schedules being used incorrectly
        schedules = list(model.getScheduleRulesets())

        if len(schedules) == 0:
            issues.append(QAIssue(
                severity="info",
                category="Schedules",
                message="No schedule rulesets found in model"
            ))

        return issues

    def _check_sizing(self, model: openstudio.model.Model) -> list[QAIssue]:
        """Check for sizing issues."""
        issues = []

        sim_control = model.getSimulationControl()

        if not sim_control.doZoneSizingCalculation():
            issues.append(QAIssue(
                severity="warning",
                category="Sizing",
                message="Zone sizing calculation is disabled"
            ))

        if not sim_control.doSystemSizingCalculation():
            issues.append(QAIssue(
                severity="warning",
                category="Sizing",
                message="System sizing calculation is disabled"
            ))

        # Check for design days
        design_days = list(model.getDesignDays())
        if len(design_days) == 0:
            issues.append(QAIssue(
                severity="warning",
                category="Sizing",
                message="No design days found - sizing may not work correctly"
            ))
        else:
            has_heating = any('heat' in dd.name().get().lower() for dd in design_days if dd.name().is_initialized())
            has_cooling = any('cool' in dd.name().get().lower() for dd in design_days if dd.name().is_initialized())

            if not has_heating:
                issues.append(QAIssue(
                    severity="warning",
                    category="Sizing",
                    message="No heating design day found"
                ))

            if not has_cooling:
                issues.append(QAIssue(
                    severity="warning",
                    category="Sizing",
                    message="No cooling design day found"
                ))

        return issues

    def _is_unconditioned_space(self, zone_name: str) -> bool:
        """Check if a zone is expected to be unconditioned."""
        unconditioned_keywords = ['stair', 'shaft', 'plenum', 'attic', 'parking']
        name_lower = zone_name.lower()
        return any(kw in name_lower for kw in unconditioned_keywords)

    def _is_low_load_space(self, space_name: str) -> bool:
        """Check if a space is expected to have minimal loads."""
        low_load_keywords = ['storage', 'mechanical', 'electrical', 'shaft', 'stair', 'corridor']
        name_lower = space_name.lower()
        return any(kw in name_lower for kw in low_load_keywords)
