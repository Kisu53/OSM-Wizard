"""Internal Loads Step - Apply ASHRAE-based internal loads to spaces."""

from typing import Any

import openstudio

from ..core.step_base import StepBase
from ..core.report import StepReport


class InternalLoadsStep(StepBase):
    """
    Step 06: Apply ASHRAE-based internal loads to spaces.

    Creates and assigns:
    - People (occupancy density)
    - Lights (lighting power density)
    - Electric Equipment (equipment power density)
    """

    name = "InternalLoads"
    description = "Apply ASHRAE-based internal loads"
    step_number = 6

    # ASHRAE 90.1 based load densities
    # Reference: ASHRAE 90.1-2019 Table G3.1
    SPACE_TYPE_LOADS = {
        'Office': {
            'people_per_area': 0.0538,  # people/m² (5 people/1000ft²)
            'lpd': 10.76,  # W/m² (1.0 W/ft²)
            'epd': 10.76,  # W/m² (1.0 W/ft²)
        },
        'OpenOffice': {
            'people_per_area': 0.0538,
            'lpd': 10.76,
            'epd': 10.76,
        },
        'ClosedOffice': {
            'people_per_area': 0.0538,
            'lpd': 11.84,  # W/m² (1.1 W/ft²)
            'epd': 10.76,
        },
        'Conference': {
            'people_per_area': 0.538,  # 50 people/1000ft²
            'lpd': 13.99,  # W/m² (1.3 W/ft²)
            'epd': 10.76,
        },
        'Lobby': {
            'people_per_area': 0.1076,
            'lpd': 13.99,
            'epd': 2.69,
        },
        'Corridor': {
            'people_per_area': 0.0,
            'lpd': 5.38,  # W/m² (0.5 W/ft²)
            'epd': 0.0,
        },
        'Restroom': {
            'people_per_area': 0.0,
            'lpd': 9.69,  # W/m² (0.9 W/ft²)
            'epd': 2.15,
        },
        'Breakroom': {
            'people_per_area': 0.538,
            'lpd': 8.07,
            'epd': 21.53,  # Higher for appliances
        },
        'Kitchen': {
            'people_per_area': 0.215,
            'lpd': 12.92,
            'epd': 118.4,  # Commercial kitchen
        },
        'Retail': {
            'people_per_area': 0.161,  # 15 people/1000ft²
            'lpd': 17.22,  # W/m² (1.6 W/ft²)
            'epd': 5.38,
        },
        'Storage': {
            'people_per_area': 0.0,
            'lpd': 6.46,
            'epd': 1.08,
        },
        'Mechanical': {
            'people_per_area': 0.0,
            'lpd': 5.38,
            'epd': 5.38,
        },
        'Electrical': {
            'people_per_area': 0.0,
            'lpd': 5.38,
            'epd': 10.76,
        },
        'IT_room': {
            'people_per_area': 0.0269,
            'lpd': 10.76,
            'epd': 430.56,  # High density servers
        },
        'Data Center': {
            'people_per_area': 0.0108,
            'lpd': 10.76,
            'epd': 1076.4,  # Very high density
        },
        'Lounge': {
            'people_per_area': 0.323,
            'lpd': 8.07,
            'epd': 5.38,
        },
        'Elevator_Lobby': {
            'people_per_area': 0.0,
            'lpd': 7.53,
            'epd': 0.0,
        },
    }

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """Validate step arguments."""
        errors = []
        return errors

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute internal loads creation and assignment."""
        report = self._create_report(args)
        self.model = model

        skip_existing = args.get('skip_existing', True)

        # Get all spaces
        spaces = self.get_spaces(model)
        report.add_info(f"Processing {len(spaces)} spaces")

        for space in spaces:
            space_name = space.name().get() if space.name().is_initialized() else "Unnamed"

            # Determine space type from name
            space_type = self._extract_space_type(space_name)
            loads = self.SPACE_TYPE_LOADS.get(
                space_type,
                self.SPACE_TYPE_LOADS['Office']  # Default
            )

            # Check existing loads
            if skip_existing:
                has_people = len(space.people()) > 0
                has_lights = len(space.lights()) > 0
                has_equipment = len(space.electricEquipment()) > 0

                if has_people and has_lights and has_equipment:
                    report.skipped_count += 1
                    continue

            # Create People
            if not skip_existing or len(space.people()) == 0:
                if loads['people_per_area'] > 0:
                    self._create_people(model, space, space_name, loads['people_per_area'])
                    report.add_info(f"Added people to: {space_name}")

            # Create Lights
            if not skip_existing or len(space.lights()) == 0:
                if loads['lpd'] > 0:
                    self._create_lights(model, space, space_name, loads['lpd'])
                    report.add_info(f"Added lights to: {space_name}")

            # Create Electric Equipment
            if not skip_existing or len(space.electricEquipment()) == 0:
                if loads['epd'] > 0:
                    self._create_equipment(model, space, space_name, loads['epd'])
                    report.add_info(f"Added equipment to: {space_name}")

            report.created_count += 1

        report.add_info(f"Summary: Applied loads to {report.created_count} spaces, "
                       f"skipped {report.skipped_count}")
        return report

    def _extract_space_type(self, space_name: str) -> str:
        """Extract space type from space name."""
        import re

        # Remove _Space suffix if present
        name = space_name.replace('_Space', '')

        parts = name.split('_')
        if len(parts) >= 2:
            space_type = parts[1]
            space_type = re.sub(r'\d+$', '', space_type)

            for known_type in self.SPACE_TYPE_LOADS.keys():
                if known_type.lower() in space_type.lower():
                    return known_type

            return space_type

        return "Office"

    def _get_or_create_schedule(
        self,
        model: openstudio.model.Model,
        name: str,
    ) -> openstudio.model.Schedule:
        """Get existing schedule or create a constant schedule."""
        existing = model.getScheduleRulesetByName(name)
        if not existing.empty():
            return existing.get()

        # Try constant schedule
        existing_const = model.getScheduleConstantByName(name)
        if not existing_const.empty():
            return existing_const.get()

        # Create new constant schedule
        schedule = openstudio.model.ScheduleConstant(model)
        schedule.setName(name)
        schedule.setValue(1.0)
        return schedule

    def _create_people(
        self,
        model: openstudio.model.Model,
        space: openstudio.model.Space,
        space_name: str,
        people_per_area: float,
    ) -> None:
        """Create People object for a space."""
        # Get or create people definition
        def_name = f"{space_name}_People_Def"
        people_def = openstudio.model.PeopleDefinition(model)
        people_def.setName(def_name)
        people_def.setPeopleperSpaceFloorArea(people_per_area)

        # Set activity level (typical office work ~120W)
        activity_schedule = self._get_or_create_schedule(model, "Activity_Schedule")
        if isinstance(activity_schedule, openstudio.model.ScheduleConstant):
            activity_schedule.setValue(120.0)

        # Create People object
        people = openstudio.model.People(people_def)
        people.setName(f"{space_name}_People")
        people.setSpace(space)

        # Set schedules
        occupancy_schedule = self._get_or_create_schedule(model, f"Schedule_{self._extract_space_type(space_name)}")
        people.setNumberofPeopleSchedule(occupancy_schedule)
        people.setActivityLevelSchedule(activity_schedule)

    def _create_lights(
        self,
        model: openstudio.model.Model,
        space: openstudio.model.Space,
        space_name: str,
        lpd: float,
    ) -> None:
        """Create Lights object for a space."""
        def_name = f"{space_name}_Lights_Def"
        lights_def = openstudio.model.LightsDefinition(model)
        lights_def.setName(def_name)
        lights_def.setWattsperSpaceFloorArea(lpd)

        lights = openstudio.model.Lights(lights_def)
        lights.setName(f"{space_name}_Lights")
        lights.setSpace(space)

        schedule = self._get_or_create_schedule(model, f"Schedule_{self._extract_space_type(space_name)}")
        lights.setSchedule(schedule)

    def _create_equipment(
        self,
        model: openstudio.model.Model,
        space: openstudio.model.Space,
        space_name: str,
        epd: float,
    ) -> None:
        """Create ElectricEquipment object for a space."""
        def_name = f"{space_name}_Equipment_Def"
        equip_def = openstudio.model.ElectricEquipmentDefinition(model)
        equip_def.setName(def_name)
        equip_def.setWattsperSpaceFloorArea(epd)

        equipment = openstudio.model.ElectricEquipment(equip_def)
        equipment.setName(f"{space_name}_Equipment")
        equipment.setSpace(space)

        schedule = self._get_or_create_schedule(model, f"Schedule_{self._extract_space_type(space_name)}")
        equipment.setSchedule(schedule)
