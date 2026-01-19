"""Thermostat Step - Create and assign dual setpoint thermostats to zones."""

from typing import Any

import openstudio

from ..core.step_base import StepBase
from ..core.report import StepReport


class ThermostatStep(StepBase):
    """
    Step 02: Create and assign ThermostatSetpointDualSetpoint to thermal zones.

    Creates heating and cooling setpoint schedules and assigns thermostats
    to all thermal zones that don't already have one.
    """

    name = "Thermostat"
    description = "Create and assign dual setpoint thermostats to zones"
    step_number = 2

    # Default setpoints (°C)
    DEFAULT_HEATING_SETPOINT = 20.0
    DEFAULT_COOLING_SETPOINT = 26.0
    DEFAULT_HEATING_SETBACK = 15.0  # Unoccupied heating
    DEFAULT_COOLING_SETBACK = 30.0  # Unoccupied cooling

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """
        Validate step arguments.

        Expected args:
            - heating_setpoint (float): Occupied heating setpoint in °C
            - cooling_setpoint (float): Occupied cooling setpoint in °C
            - heating_setback (float): Unoccupied heating setpoint in °C
            - cooling_setback (float): Unoccupied cooling setpoint in °C
            - skip_existing (bool): Whether to skip zones that already have thermostats
            - zone_filter (str): Regex pattern to filter zones by name
        """
        errors = []

        # Validate setpoint values
        heating = args.get('heating_setpoint', self.DEFAULT_HEATING_SETPOINT)
        cooling = args.get('cooling_setpoint', self.DEFAULT_COOLING_SETPOINT)

        if not isinstance(heating, (int, float)):
            errors.append("heating_setpoint must be a number")
        if not isinstance(cooling, (int, float)):
            errors.append("cooling_setpoint must be a number")

        if isinstance(heating, (int, float)) and isinstance(cooling, (int, float)):
            if heating >= cooling:
                errors.append(
                    f"heating_setpoint ({heating}°C) must be less than "
                    f"cooling_setpoint ({cooling}°C)"
                )

        return errors

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute thermostat creation and assignment."""
        report = self._create_report(args)
        self.model = model

        # Get parameters
        heating_setpoint = args.get('heating_setpoint', self.DEFAULT_HEATING_SETPOINT)
        cooling_setpoint = args.get('cooling_setpoint', self.DEFAULT_COOLING_SETPOINT)
        heating_setback = args.get('heating_setback', self.DEFAULT_HEATING_SETBACK)
        cooling_setback = args.get('cooling_setback', self.DEFAULT_COOLING_SETBACK)
        skip_existing = args.get('skip_existing', True)
        zone_filter = args.get('zone_filter', None)

        # Create schedules
        heating_schedule = self._create_setpoint_schedule(
            model,
            "Heating_Setpoint_Schedule",
            heating_setpoint,
            heating_setback,
            report
        )

        cooling_schedule = self._create_setpoint_schedule(
            model,
            "Cooling_Setpoint_Schedule",
            cooling_setpoint,
            cooling_setback,
            report
        )

        # Get zones to process
        zones = self._get_filtered_zones(model, zone_filter)

        if not zones:
            report.add_warning("No zones found to process")
            return report

        report.add_info(f"Processing {len(zones)} zones")

        # Process each zone
        for zone in zones:
            zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

            # Check if zone already has a thermostat
            existing_thermostat = zone.thermostatSetpointDualSetpoint()
            if not existing_thermostat.empty() and skip_existing:
                report.skipped_count += 1
                report.add_info(f"Skipped zone with existing thermostat: {zone_name}")
                continue

            # Create and assign thermostat
            thermostat = openstudio.model.ThermostatSetpointDualSetpoint(model)
            thermostat.setName(f"{zone_name}_Thermostat")

            # Set schedules
            thermostat.setHeatingSetpointTemperatureSchedule(heating_schedule)
            thermostat.setCoolingSetpointTemperatureSchedule(cooling_schedule)

            # Assign to zone
            zone.setThermostatSetpointDualSetpoint(thermostat)

            report.created_count += 1
            report.add_info(f"Created thermostat for zone: {zone_name}")

        # Summary
        report.add_info(
            f"Summary: Created {report.created_count} thermostats, "
            f"skipped {report.skipped_count} zones"
        )

        return report

    def _create_setpoint_schedule(
        self,
        model: openstudio.model.Model,
        name: str,
        occupied_value: float,
        unoccupied_value: float,
        report: StepReport
    ) -> openstudio.model.ScheduleRuleset:
        """
        Create a setpoint schedule with occupied/unoccupied values.

        Default schedule:
        - Occupied (7:00-22:00): occupied_value
        - Unoccupied (22:00-7:00): unoccupied_value
        """
        # Check if schedule already exists
        existing = model.getScheduleRulesetByName(name)
        if not existing.empty():
            report.add_info(f"Using existing schedule: {name}")
            return existing.get()

        # Create new schedule
        schedule = openstudio.model.ScheduleRuleset(model)
        schedule.setName(name)

        # Set schedule type limits for temperature
        type_limits = openstudio.model.ScheduleTypeLimits(model)
        type_limits.setName(f"{name}_TypeLimits")
        type_limits.setLowerLimitValue(-50.0)
        type_limits.setUpperLimitValue(100.0)
        type_limits.setNumericType("Continuous")
        type_limits.setUnitType("Temperature")
        schedule.setScheduleTypeLimits(type_limits)

        # Default day schedule (unoccupied)
        default_day = schedule.defaultDaySchedule()
        default_day.setName(f"{name}_Default")
        default_day.clearValues()
        default_day.addValue(openstudio.Time(0, 24, 0, 0), unoccupied_value)

        # Create occupied schedule rule (Monday-Friday, 7:00-22:00)
        occupied_rule = openstudio.model.ScheduleRule(schedule)
        occupied_rule.setName(f"{name}_Occupied_Rule")
        occupied_rule.setApplyMonday(True)
        occupied_rule.setApplyTuesday(True)
        occupied_rule.setApplyWednesday(True)
        occupied_rule.setApplyThursday(True)
        occupied_rule.setApplyFriday(True)
        occupied_rule.setApplySaturday(False)
        occupied_rule.setApplySunday(False)

        occupied_day = occupied_rule.daySchedule()
        occupied_day.setName(f"{name}_Occupied_Day")
        occupied_day.clearValues()
        occupied_day.addValue(openstudio.Time(0, 7, 0, 0), unoccupied_value)
        occupied_day.addValue(openstudio.Time(0, 22, 0, 0), occupied_value)
        occupied_day.addValue(openstudio.Time(0, 24, 0, 0), unoccupied_value)

        report.created_count += 1
        report.add_info(f"Created schedule: {name}")

        return schedule

    def _get_filtered_zones(
        self,
        model: openstudio.model.Model,
        zone_filter: str | None
    ) -> list:
        """Get zones, optionally filtered by regex pattern."""
        import re

        zones = self.get_zones(model)

        if zone_filter is None:
            return zones

        try:
            pattern = re.compile(zone_filter)
        except re.error as e:
            # Invalid regex, return all zones
            return zones

        filtered = []
        for zone in zones:
            name = zone.name().get() if zone.name().is_initialized() else ""
            if pattern.match(name):
                filtered.append(zone)

        return filtered
