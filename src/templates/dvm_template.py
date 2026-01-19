"""DVM (VRF) Template - Samsung DVM / Variable Refrigerant Flow system."""

import openstudio

from .hvac_builder import HVACTemplateBuilder, HVACBuildResult


class DVMTemplate(HVACTemplateBuilder):
    """
    DVM (Variable Refrigerant Flow) Template.

    Creates VRF system with:
    - AirConditionerVariableRefrigerantFlow (outdoor unit)
    - ZoneHVACTerminalUnitVariableRefrigerantFlow (indoor units per zone)
    """

    name = "DVM"
    description = "Samsung DVM / Variable Refrigerant Flow System"

    # Default parameters
    DEFAULT_COOLING_COP = 3.5
    DEFAULT_HEATING_COP = 4.0
    DEFAULT_MIN_OUTDOOR_TEMP_COOLING = -5.0  # °C
    DEFAULT_MAX_OUTDOOR_TEMP_COOLING = 43.0  # °C
    DEFAULT_MIN_OUTDOOR_TEMP_HEATING = -20.0  # °C
    DEFAULT_MAX_OUTDOOR_TEMP_HEATING = 16.0  # °C

    def __init__(self, model: openstudio.model.Model, config: dict | None = None):
        super().__init__(model, config)
        self._vrf_systems: dict[str, openstudio.model.AirConditionerVariableRefrigerantFlow] = {}

    def get_or_create_vrf_system(self, name: str) -> openstudio.model.AirConditionerVariableRefrigerantFlow:
        """Get existing VRF outdoor unit or create a new one."""
        if name in self._vrf_systems:
            return self._vrf_systems[name]

        # Check if it exists in the model
        for vrf in self.model.getAirConditionerVariableRefrigerantFlows():
            if vrf.name().is_initialized() and vrf.name().get() == name:
                self._vrf_systems[name] = vrf
                return vrf

        # Create new VRF system (outdoor unit)
        vrf = openstudio.model.AirConditionerVariableRefrigerantFlow(self.model)
        vrf.setName(name)

        # Set performance parameters
        vrf.setRatedCoolingCOP(self.get_param('cooling_cop', self.DEFAULT_COOLING_COP))
        vrf.setRatedHeatingCOP(self.get_param('heating_cop', self.DEFAULT_HEATING_COP))

        # Set operating temperature limits
        vrf.setMinimumOutdoorTemperatureinCoolingMode(
            self.get_param('min_outdoor_temp_cooling', self.DEFAULT_MIN_OUTDOOR_TEMP_COOLING)
        )
        vrf.setMaximumOutdoorTemperatureinCoolingMode(
            self.get_param('max_outdoor_temp_cooling', self.DEFAULT_MAX_OUTDOOR_TEMP_COOLING)
        )
        vrf.setMinimumOutdoorTemperatureinHeatingMode(
            self.get_param('min_outdoor_temp_heating', self.DEFAULT_MIN_OUTDOOR_TEMP_HEATING)
        )
        vrf.setMaximumOutdoorTemperatureinHeatingMode(
            self.get_param('max_outdoor_temp_heating', self.DEFAULT_MAX_OUTDOOR_TEMP_HEATING)
        )

        # Set heat pump mode
        vrf.setHeatPumpWasteHeatRecovery(False)

        self._vrf_systems[name] = vrf
        return vrf

    def build_for_zone(
        self,
        zone: openstudio.model.ThermalZone,
        air_loop_name: str | None = None,
        plant_config: dict | None = None,
    ) -> HVACBuildResult:
        """
        Build VRF terminal unit for a zone.

        Args:
            zone: Thermal zone
            air_loop_name: Name for VRF outdoor unit group (optional)
            plant_config: Not used for VRF

        Returns:
            HVACBuildResult
        """
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        result = HVACBuildResult(
            zone_name=zone_name,
            system_type="DVM"
        )

        try:
            # Determine VRF system name
            vrf_name = air_loop_name or f"VRF_{zone_name}"
            if not vrf_name.startswith("VRF_"):
                vrf_name = f"VRF_{vrf_name}"

            # Get or create VRF outdoor unit
            vrf_system = self.get_or_create_vrf_system(vrf_name)
            result.created_objects.append(f"VRF System: {vrf_name}")

            # Create terminal unit (indoor unit)
            terminal = self._create_vrf_terminal(zone, vrf_system)
            result.created_objects.append(f"VRF Terminal: {terminal.name().get()}")

            result.success = True

        except Exception as e:
            result.success = False
            result.errors.append(str(e))

        return result

    def _create_vrf_terminal(
        self,
        zone: openstudio.model.ThermalZone,
        vrf_system: openstudio.model.AirConditionerVariableRefrigerantFlow,
    ) -> openstudio.model.ZoneHVACTerminalUnitVariableRefrigerantFlow:
        """Create a VRF terminal unit for a zone."""
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        # Create cooling coil
        cooling_coil = openstudio.model.CoilCoolingDXVariableRefrigerantFlow(self.model)
        cooling_coil.setName(f"{zone_name}_VRF_Cooling_Coil")

        # Create heating coil
        heating_coil = openstudio.model.CoilHeatingDXVariableRefrigerantFlow(self.model)
        heating_coil.setName(f"{zone_name}_VRF_Heating_Coil")

        # Create fan
        fan = openstudio.model.FanOnOff(self.model)
        fan.setName(f"{zone_name}_VRF_Fan")
        fan.setFanEfficiency(self.get_param('fan_efficiency', 0.6))
        fan.setPressureRise(self.get_param('fan_pressure_rise', 75.0))

        # Create terminal unit
        terminal = openstudio.model.ZoneHVACTerminalUnitVariableRefrigerantFlow(
            self.model,
            cooling_coil,
            heating_coil,
            fan
        )
        terminal.setName(f"{zone_name}_VRF_Terminal")

        # Add terminal to zone
        terminal.addToThermalZone(zone)

        # Add terminal to VRF system
        vrf_system.addTerminal(terminal)

        return terminal
