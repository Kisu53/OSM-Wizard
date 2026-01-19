"""Sizing Parameters Step - Set sizing parameters for simulation."""

from typing import Any

import openstudio

from ..core.step_base import StepBase
from ..core.report import StepReport


class SizingStep(StepBase):
    """
    Step 07: Set sizing parameters for zones and systems.

    Configures:
    - Zone sizing parameters
    - System sizing parameters
    - Design days (optional)
    - Simulation control settings
    """

    name = "Sizing"
    description = "Set sizing parameters for simulation"
    step_number = 7

    # Default sizing parameters
    DEFAULT_ZONE_COOLING_SIZING_FACTOR = 1.15
    DEFAULT_ZONE_HEATING_SIZING_FACTOR = 1.25
    DEFAULT_SYSTEM_COOLING_SIZING_FACTOR = 1.15
    DEFAULT_SYSTEM_HEATING_SIZING_FACTOR = 1.25

    DEFAULT_COOLING_DESIGN_SUPPLY_TEMP = 12.8  # °C
    DEFAULT_HEATING_DESIGN_SUPPLY_TEMP = 40.0  # °C
    DEFAULT_COOLING_DESIGN_SUPPLY_HUMIDITY = 0.008  # kg/kg
    DEFAULT_HEATING_DESIGN_SUPPLY_HUMIDITY = 0.008  # kg/kg

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """Validate step arguments."""
        errors = []

        # Validate sizing factors if provided
        for key in ['zone_cooling_factor', 'zone_heating_factor',
                    'system_cooling_factor', 'system_heating_factor']:
            if key in args:
                value = args[key]
                if not isinstance(value, (int, float)) or value < 1.0 or value > 2.0:
                    errors.append(f"{key} must be between 1.0 and 2.0")

        return errors

    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """Execute sizing parameter configuration."""
        report = self._create_report(args)
        self.model = model

        # Get sizing factors
        zone_cooling_factor = args.get('zone_cooling_factor', self.DEFAULT_ZONE_COOLING_SIZING_FACTOR)
        zone_heating_factor = args.get('zone_heating_factor', self.DEFAULT_ZONE_HEATING_SIZING_FACTOR)
        system_cooling_factor = args.get('system_cooling_factor', self.DEFAULT_SYSTEM_COOLING_SIZING_FACTOR)
        system_heating_factor = args.get('system_heating_factor', self.DEFAULT_SYSTEM_HEATING_SIZING_FACTOR)

        # Configure simulation control
        self._configure_simulation_control(model, report)

        # Configure sizing parameters
        self._configure_sizing_parameters(model, report)

        # Configure zone sizing for all zones
        zones = self.get_zones(model)
        report.add_info(f"Configuring sizing for {len(zones)} zones")

        for zone in zones:
            zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

            sizing = zone.sizingZone()

            # Set cooling sizing
            sizing.setZoneCoolingSizingFactor(zone_cooling_factor)
            sizing.setCoolingDesignAirFlowMethod("DesignDay")

            # Set heating sizing
            sizing.setZoneHeatingSizingFactor(zone_heating_factor)
            sizing.setHeatingDesignAirFlowMethod("DesignDay")

            # Set design temperatures
            sizing.setZoneCoolingDesignSupplyAirTemperature(
                args.get('cooling_supply_temp', self.DEFAULT_COOLING_DESIGN_SUPPLY_TEMP)
            )
            sizing.setZoneHeatingDesignSupplyAirTemperature(
                args.get('heating_supply_temp', self.DEFAULT_HEATING_DESIGN_SUPPLY_TEMP)
            )

            # Set humidity ratios
            sizing.setZoneCoolingDesignSupplyAirHumidityRatio(
                self.DEFAULT_COOLING_DESIGN_SUPPLY_HUMIDITY
            )
            sizing.setZoneHeatingDesignSupplyAirHumidityRatio(
                self.DEFAULT_HEATING_DESIGN_SUPPLY_HUMIDITY
            )

            report.modified_count += 1

        # Configure air loop sizing
        air_loops = list(model.getAirLoopHVACs())
        report.add_info(f"Configuring sizing for {len(air_loops)} air loops")

        for air_loop in air_loops:
            loop_name = air_loop.name().get() if air_loop.name().is_initialized() else "Unnamed"

            sizing = air_loop.sizingSystem()
            sizing.setCentralCoolingDesignSupplyAirTemperature(
                args.get('cooling_supply_temp', self.DEFAULT_COOLING_DESIGN_SUPPLY_TEMP)
            )
            sizing.setCentralHeatingDesignSupplyAirTemperature(
                args.get('heating_supply_temp', self.DEFAULT_HEATING_DESIGN_SUPPLY_TEMP)
            )

            report.add_info(f"Configured air loop sizing: {loop_name}")

        # Configure plant loop sizing
        plant_loops = list(model.getPlantLoops())
        report.add_info(f"Configuring sizing for {len(plant_loops)} plant loops")

        for plant_loop in plant_loops:
            loop_name = plant_loop.name().get() if plant_loop.name().is_initialized() else "Unnamed"
            sizing = plant_loop.sizingPlant()

            # Determine loop type from name
            if 'CHW' in loop_name.upper() or 'CHILL' in loop_name.upper():
                sizing.setLoopType("Cooling")
                sizing.setDesignLoopExitTemperature(args.get('chw_temp', 6.7))
                sizing.setLoopDesignTemperatureDifference(5.0)
            elif 'HW' in loop_name.upper() or 'HOT' in loop_name.upper():
                sizing.setLoopType("Heating")
                sizing.setDesignLoopExitTemperature(args.get('hw_temp', 60.0))
                sizing.setLoopDesignTemperatureDifference(10.0)
            elif 'CW' in loop_name.upper() or 'CONDENSER' in loop_name.upper():
                sizing.setLoopType("Condenser")
                sizing.setDesignLoopExitTemperature(29.4)
                sizing.setLoopDesignTemperatureDifference(5.6)

            report.add_info(f"Configured plant loop sizing: {loop_name}")

        report.add_info(f"Summary: Modified {report.modified_count} zone sizing parameters")
        return report

    def _configure_simulation_control(
        self,
        model: openstudio.model.Model,
        report: StepReport
    ) -> None:
        """Configure simulation control settings."""
        sim_control = model.getSimulationControl()

        # Enable sizing calculations
        sim_control.setDoZoneSizingCalculation(True)
        sim_control.setDoSystemSizingCalculation(True)
        sim_control.setDoPlantSizingCalculation(True)

        # Set run period control
        sim_control.setRunSimulationforSizingPeriods(True)
        sim_control.setRunSimulationforWeatherFileRunPeriods(False)

        report.add_info("Configured simulation control for sizing")

    def _configure_sizing_parameters(
        self,
        model: openstudio.model.Model,
        report: StepReport
    ) -> None:
        """Configure global sizing parameters."""
        sizing_params = model.getSizingParameters()

        # Set heating/cooling sizing factors
        sizing_params.setHeatingSizingFactor(self.DEFAULT_SYSTEM_HEATING_SIZING_FACTOR)
        sizing_params.setCoolingSizingFactor(self.DEFAULT_SYSTEM_COOLING_SIZING_FACTOR)

        report.add_info("Configured global sizing parameters")
