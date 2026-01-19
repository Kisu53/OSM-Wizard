"""AHU Template - Air Handling Unit with VAV terminals."""

import openstudio

from .hvac_builder import HVACTemplateBuilder, HVACBuildResult


class AHUTemplate(HVACTemplateBuilder):
    """
    AHU (Air Handling Unit) Template with VAV terminals.

    Creates:
    - AirLoopHVAC with supply/return fans
    - Cooling coil (CHW or DX)
    - Heating coil (HW or Electric)
    - VAV terminal per zone with reheat
    - Optional connection to CHW/HW plant loops
    """

    name = "AHU"
    description = "Air Handling Unit with VAV terminals"

    # Default parameters
    DEFAULT_SUPPLY_AIR_TEMP = 12.8  # °C
    DEFAULT_FAN_EFFICIENCY = 0.7
    DEFAULT_FAN_PRESSURE_RISE = 1000.0  # Pa
    DEFAULT_VAV_MIN_FLOW_FRACTION = 0.3

    def __init__(self, model: openstudio.model.Model, config: dict | None = None):
        super().__init__(model, config)
        self._configured_air_loops: set[str] = set()

    def build_for_zone(
        self,
        zone: openstudio.model.ThermalZone,
        air_loop_name: str | None = None,
        plant_config: dict | None = None,
    ) -> HVACBuildResult:
        """
        Build VAV terminal and connect to AHU for a zone.

        Args:
            zone: Thermal zone
            air_loop_name: Name of AHU air loop
            plant_config: Plant loop configuration (chw_loop, hw_loop names)

        Returns:
            HVACBuildResult
        """
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"
        plant_config = plant_config or {}

        result = HVACBuildResult(
            zone_name=zone_name,
            system_type="AHU"
        )

        try:
            # Determine air loop name
            loop_name = air_loop_name or f"AHU_{zone_name}"
            if not loop_name.startswith("AHU"):
                loop_name = f"AHU_{loop_name}"

            # Get or create air loop
            air_loop = self.get_or_create_air_loop(loop_name)

            # Configure air loop if not already done
            if loop_name not in self._configured_air_loops:
                self._configure_air_loop(air_loop, plant_config)
                self._configured_air_loops.add(loop_name)
                result.created_objects.append(f"Air Loop: {loop_name}")

            # Create VAV terminal for zone
            terminal = self._create_vav_terminal(zone, plant_config)
            result.created_objects.append(f"VAV Terminal: {terminal.name().get()}")

            # Add zone to air loop
            air_loop.addBranchForZone(zone, terminal)

            result.success = True

        except Exception as e:
            result.success = False
            result.errors.append(str(e))

        return result

    def _configure_air_loop(
        self,
        air_loop: openstudio.model.AirLoopHVAC,
        plant_config: dict,
    ) -> None:
        """Configure the air loop with fans, coils, and setpoint managers."""
        loop_name = air_loop.name().get() if air_loop.name().is_initialized() else "AHU"

        # Get supply outlet node
        supply_outlet = air_loop.supplyOutletNode()

        # Create supply fan
        supply_fan = openstudio.model.FanVariableVolume(self.model)
        supply_fan.setName(f"{loop_name}_Supply_Fan")
        supply_fan.setFanEfficiency(self.get_param('fan_efficiency', self.DEFAULT_FAN_EFFICIENCY))
        supply_fan.setPressureRise(self.get_param('fan_pressure_rise', self.DEFAULT_FAN_PRESSURE_RISE))
        supply_fan.addToNode(supply_outlet)

        # Create cooling coil
        chw_loop_name = plant_config.get('chw_loop')
        if chw_loop_name:
            # Water cooling coil connected to CHW plant
            chw_loop = self.get_or_create_plant_loop(chw_loop_name, "chw")
            cooling_coil = openstudio.model.CoilCoolingWater(self.model)
            cooling_coil.setName(f"{loop_name}_Cooling_Coil")
            cooling_coil.addToNode(supply_outlet)
            chw_loop.addDemandBranchForComponent(cooling_coil)
        else:
            # DX cooling coil
            cooling_coil = openstudio.model.CoilCoolingDXSingleSpeed(self.model)
            cooling_coil.setName(f"{loop_name}_DX_Cooling_Coil")
            cooling_coil.addToNode(supply_outlet)

        # Create heating coil
        hw_loop_name = plant_config.get('hw_loop')
        if hw_loop_name:
            # Water heating coil connected to HW plant
            hw_loop = self.get_or_create_plant_loop(hw_loop_name, "hw")
            heating_coil = openstudio.model.CoilHeatingWater(self.model)
            heating_coil.setName(f"{loop_name}_Heating_Coil")
            heating_coil.addToNode(supply_outlet)
            hw_loop.addDemandBranchForComponent(heating_coil)
        else:
            # Electric heating coil
            heating_coil = openstudio.model.CoilHeatingElectric(self.model)
            heating_coil.setName(f"{loop_name}_Electric_Heating_Coil")
            heating_coil.addToNode(supply_outlet)

        # Create outdoor air system
        oa_controller = openstudio.model.ControllerOutdoorAir(self.model)
        oa_controller.setName(f"{loop_name}_OA_Controller")
        oa_system = openstudio.model.AirLoopHVACOutdoorAirSystem(self.model, oa_controller)
        oa_system.setName(f"{loop_name}_OA_System")
        oa_system.addToNode(supply_outlet)

        # Create setpoint manager for supply air temperature
        supply_temp = self.get_param('supply_air_temp', self.DEFAULT_SUPPLY_AIR_TEMP)
        spm = self.create_setpoint_manager_scheduled(f"{loop_name}_SAT_SPM", supply_temp)
        spm.addToNode(supply_outlet)

        # Set sizing parameters
        sizing = air_loop.sizingSystem()
        sizing.setCentralCoolingDesignSupplyAirTemperature(supply_temp)
        sizing.setCentralHeatingDesignSupplyAirTemperature(
            self.get_param('supply_air_temp_heating', 16.0)
        )

    def _create_vav_terminal(
        self,
        zone: openstudio.model.ThermalZone,
        plant_config: dict,
    ) -> openstudio.model.AirTerminalSingleDuctVAVReheat:
        """Create a VAV terminal with reheat for a zone."""
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        # Create reheat coil
        hw_loop_name = plant_config.get('hw_loop')
        if hw_loop_name:
            hw_loop = self.get_or_create_plant_loop(hw_loop_name, "hw")
            reheat_coil = openstudio.model.CoilHeatingWater(self.model)
            reheat_coil.setName(f"{zone_name}_VAV_Reheat_Coil")
            hw_loop.addDemandBranchForComponent(reheat_coil)
        else:
            reheat_coil = openstudio.model.CoilHeatingElectric(self.model)
            reheat_coil.setName(f"{zone_name}_VAV_Reheat_Coil")

        # Create VAV terminal
        terminal = openstudio.model.AirTerminalSingleDuctVAVReheat(self.model, self.model.alwaysOnDiscreteSchedule(), reheat_coil)
        terminal.setName(f"{zone_name}_VAV_Terminal")
        terminal.setZoneMinimumAirFlowInputMethod("Constant")
        terminal.setConstantMinimumAirFlowFraction(
            self.get_param('vav_min_flow_fraction', self.DEFAULT_VAV_MIN_FLOW_FRACTION)
        )

        return terminal


class VAVTemplate(AHUTemplate):
    """Alias for AHU template (VAV system)."""
    name = "VAV"
    description = "Variable Air Volume system (alias for AHU)"
