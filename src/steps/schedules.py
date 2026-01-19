"""Operating Schedules Step - Apply operation schedules to zones."""

from typing import Any
from pathlib import Path

import openstudio
import yaml

from ..core.step_base import StepBase
from ..core.report import StepReport


class SchedulesStep(StepBase):
    """
    Step 05: Apply operating schedules to thermal zones.

    Creates and assigns schedules for:
    - Occupancy
    - Lighting
    - Equipment
    - HVAC operation
    """

    name = "Schedules"
    description = "Apply operating schedules to zones"
    step_number = 5

    # Default schedule patterns (fraction of peak)
    DEFAULT_WEEKDAY = [
        0.0, 0.0, 0.0, 0.0, 0.0, 0.0,  # 00:00-06:00
        0.1, 0.2, 0.5, 0.9, 1.0, 1.0,  # 06:00-12:00
        0.9, 1.0, 1.0, 1.0, 1.0, 0.9,  # 12:00-18:00
        0.5, 0.3, 0.1, 0.0, 0.0, 0.0,  # 18:00-24:00
    ]

    DEFAULT_WEEKEND = [
        0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
        0.0, 0.0, 0.1, 0.1, 0.1, 0.1,
        0.1, 0.1, 0.1, 0.1, 0.0, 0.0,
        0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    ]

    # Space type to schedule mapping
    SPACE_TYPE_SCHEDULES = {
        'Office': {'start': 8, 'end': 18, 'peak': 1.0},
        'OpenOffice': {'start': 8, 'end': 18, 'peak': 1.0},
        'ClosedOffice': {'start': 8, 'end': 18, 'peak': 1.0},
        'Conference': {'start': 8, 'end': 20, 'peak': 0.8},
        'Lobby': {'start': 7, 'end': 22, 'peak': 0.6},
        'Corridor': {'start': 7, 'end': 22, 'peak': 0.3},
        'Restroom': {'start': 7, 'end': 22, 'peak': 0.5},
        'Breakroom': {'start': 7, 'end': 20, 'peak': 0.7},
        'Kitchen': {'start': 7, 'end': 20, 'peak': 0.8},
        'Retail': {'start': 9, 'end': 21, 'peak': 1.0},
        'Storage': {'start': 8, 'end': 18, 'peak': 0.1},
        'Mechanical': {'start': 0, 'end': 24, 'peak': 0.1},
        'Electrical': {'start': 0, 'end': 24, 'peak': 0.1},
        'IT_room': {'start': 0, 'end': 24, 'peak': 1.0},
        'Data Center': {'start': 0, 'end': 24, 'peak': 1.0},
        'Lounge': {'start': 8, 'end': 20, 'peak': 0.6},
        'Elevator_Lobby': {'start': 7, 'end': 22, 'peak': 0.4},
    }

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """Validate step arguments."""
        errors = []
        # No required args - uses defaults or config file
        return errors

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute schedule creation and assignment."""
        report = self._create_report(args)
        self.model = model

        config_path = args.get('config_path')
        schedule_config = self._load_config(config_path) if config_path else {}

        # Create standard schedule type limits
        fraction_limits = self._get_or_create_schedule_type_limits(
            model, "Fraction", 0.0, 1.0, "Continuous", "Dimensionless"
        )

        # Process each zone
        zones = self.get_zones(model)
        report.add_info(f"Processing {len(zones)} zones")

        created_schedules: dict[str, openstudio.model.ScheduleRuleset] = {}

        for zone in zones:
            zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

            # Determine space type from zone name
            space_type = self._extract_space_type(zone_name)
            schedule_params = self.SPACE_TYPE_SCHEDULES.get(
                space_type,
                {'start': 8, 'end': 18, 'peak': 0.5}
            )

            # Create or get schedule for this space type
            schedule_name = f"Schedule_{space_type}"
            if schedule_name not in created_schedules:
                schedule = self._create_schedule(
                    model,
                    schedule_name,
                    schedule_params,
                    fraction_limits
                )
                created_schedules[schedule_name] = schedule
                report.created_count += 1
                report.add_info(f"Created schedule: {schedule_name}")

            # Note: Schedules are typically assigned through SpaceType or directly
            # to loads. This step creates the schedules; Internal Loads step assigns them.

        report.add_info(f"Summary: Created {report.created_count} schedules for {len(zones)} zones")
        return report

    def _load_config(self, config_path: str) -> dict:
        """Load schedule configuration from file."""
        path = Path(config_path)
        if not path.exists():
            return {}

        with open(path, 'r', encoding='utf-8') as f:
            if path.suffix in ('.yaml', '.yml'):
                return yaml.safe_load(f)
            elif path.suffix == '.json':
                import json
                return json.load(f)
        return {}

    def _extract_space_type(self, zone_name: str) -> str:
        """Extract space type from zone name."""
        # Pattern: {Floor}_{SpaceType}_{SystemCode}
        # Examples: B1_Kitchen1_AHU1, 3F_OpenOffice_AHU2

        parts = zone_name.split('_')
        if len(parts) >= 2:
            # Second part is typically the space type
            space_type = parts[1]

            # Remove trailing numbers (e.g., Kitchen1 -> Kitchen)
            import re
            space_type = re.sub(r'\d+$', '', space_type)

            # Handle compound names
            for known_type in self.SPACE_TYPE_SCHEDULES.keys():
                if known_type.lower() in space_type.lower():
                    return known_type

            return space_type

        return "Office"  # Default

    def _get_or_create_schedule_type_limits(
        self,
        model: openstudio.model.Model,
        name: str,
        lower: float,
        upper: float,
        numeric_type: str,
        unit_type: str,
    ) -> openstudio.model.ScheduleTypeLimits:
        """Get or create schedule type limits."""
        existing = model.getScheduleTypeLimitsByName(name)
        if not existing.empty():
            return existing.get()

        limits = openstudio.model.ScheduleTypeLimits(model)
        limits.setName(name)
        limits.setLowerLimitValue(lower)
        limits.setUpperLimitValue(upper)
        limits.setNumericType(numeric_type)
        limits.setUnitType(unit_type)
        return limits

    def _create_schedule(
        self,
        model: openstudio.model.Model,
        name: str,
        params: dict,
        type_limits: openstudio.model.ScheduleTypeLimits,
    ) -> openstudio.model.ScheduleRuleset:
        """Create a schedule ruleset based on parameters."""
        # Check if schedule already exists
        existing = model.getScheduleRulesetByName(name)
        if not existing.empty():
            return existing.get()

        schedule = openstudio.model.ScheduleRuleset(model)
        schedule.setName(name)
        schedule.setScheduleTypeLimits(type_limits)

        start_hour = params.get('start', 8)
        end_hour = params.get('end', 18)
        peak = params.get('peak', 1.0)

        # Default day schedule (weekday)
        default_day = schedule.defaultDaySchedule()
        default_day.setName(f"{name}_Weekday")
        self._set_day_schedule_values(default_day, start_hour, end_hour, peak)

        # Weekend rule
        weekend_rule = openstudio.model.ScheduleRule(schedule)
        weekend_rule.setName(f"{name}_Weekend_Rule")
        weekend_rule.setApplyMonday(False)
        weekend_rule.setApplyTuesday(False)
        weekend_rule.setApplyWednesday(False)
        weekend_rule.setApplyThursday(False)
        weekend_rule.setApplyFriday(False)
        weekend_rule.setApplySaturday(True)
        weekend_rule.setApplySunday(True)

        weekend_day = weekend_rule.daySchedule()
        weekend_day.setName(f"{name}_Weekend")
        # Weekend has reduced occupancy
        self._set_day_schedule_values(weekend_day, start_hour + 1, end_hour - 2, peak * 0.1)

        return schedule

    def _set_day_schedule_values(
        self,
        day_schedule: openstudio.model.ScheduleDay,
        start_hour: int,
        end_hour: int,
        peak: float,
    ) -> None:
        """Set hourly values for a day schedule."""
        day_schedule.clearValues()

        # Before start: low value
        if start_hour > 0:
            day_schedule.addValue(openstudio.Time(0, start_hour, 0, 0), 0.0)

        # Ramp up (1 hour)
        day_schedule.addValue(openstudio.Time(0, start_hour + 1, 0, 0), peak * 0.5)

        # Peak hours
        day_schedule.addValue(openstudio.Time(0, end_hour - 1, 0, 0), peak)

        # Ramp down
        day_schedule.addValue(openstudio.Time(0, end_hour, 0, 0), peak * 0.5)

        # After end: low value
        day_schedule.addValue(openstudio.Time(0, 24, 0, 0), 0.0)
