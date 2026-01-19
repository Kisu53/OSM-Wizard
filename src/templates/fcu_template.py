"""FCU Template - Fan Coil Unit system."""

import openstudio

from .hvac_builder import HVACTemplateBuilder, HVACBuildResult


class FCUTemplate(HVACTemplateBuilder):
    """
    FCU (Fan Coil Unit) Template.

    Creates ZoneHVACFourPipeFanCoil per zone with:
    - Cooling coil (CHW or DX)
    - Heating coil (HW or Electric)
    - Fan
    - Optional connection to CHW/HW plant loops
    """

    name = "FCU"
    description = "Four Pipe Fan Coil Unit"

    # Default parameters
    DEFAULT_FAN_EFFICIENCY = 0.6
    DEFAULT_FAN_PRESSURE_RISE = 75.0  # Pa
    DEFAULT_MAX_SUPPLY_AIR_TEMP = 40.0  # °C
    DEFAULT_MIN_SUPPLY_AIR_TEMP = 15.0  # °C

    def build_for_zone(
        self,
        zone: openstudio.model.ThermalZone,
        air_loop_name: str | None = None,
        plant_config: dict | None = None,
    ) -> HVACBuildResult:
        """
        Build FCU for a zone.

        Args:
            zone: Thermal zone
            air_loop_name: Not used for FCU (zone equipment)
            plant_config: Plant loop configuration (chw_loop, hw_loop names)

        Returns:
            HVACBuildResult
        """
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"
        plant_config = plant_config or {}

        result = HVACBuildResult(
            zone_name=zone_name,
            system_type="FCU"
        )

        try:
            fcu = self._create_fcu(zone, plant_config)
            result.created_objects.append(f"FCU: {fcu.name().get()}")
            result.success = True

        except Exception as e:
            result.success = False
            result.errors.append(str(e))

        return result

    def _create_fcu(
        self,
        zone: openstudio.model.ThermalZone,
        plant_config: dict,
    ) -> openstudio.model.ZoneHVACFourPipeFanCoil:
        """Create a four-pipe fan coil unit for a zone."""
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        # Create fan
        fan = openstudio.model.FanOnOff(self.model)
        fan.setName(f"{zone_name}_FCU_Fan")
        fan.setFanEfficiency(self.get_param('fan_efficiency', self.DEFAULT_FAN_EFFICIENCY))
        fan.setPressureRise(self.get_param('fan_pressure_rise', self.DEFAULT_FAN_PRESSURE_RISE))

        # Create cooling coil
        chw_loop_name = plant_config.get('chw_loop')
        if chw_loop_name:
            chw_loop = self.get_or_create_plant_loop(chw_loop_name, "chw")
            cooling_coil = openstudio.model.CoilCoolingWater(self.model)
            cooling_coil.setName(f"{zone_name}_FCU_Cooling_Coil")
            chw_loop.addDemandBranchForComponent(cooling_coil)
        else:
            # Use DX cooling if no CHW plant
            cooling_coil = openstudio.model.CoilCoolingDXSingleSpeed(self.model)
            cooling_coil.setName(f"{zone_name}_FCU_DX_Cooling_Coil")

        # Create heating coil
        hw_loop_name = plant_config.get('hw_loop')
        if hw_loop_name:
            hw_loop = self.get_or_create_plant_loop(hw_loop_name, "hw")
            heating_coil = openstudio.model.CoilHeatingWater(self.model)
            heating_coil.setName(f"{zone_name}_FCU_Heating_Coil")
            hw_loop.addDemandBranchForComponent(heating_coil)
        else:
            heating_coil = openstudio.model.CoilHeatingElectric(self.model)
            heating_coil.setName(f"{zone_name}_FCU_Electric_Heating_Coil")

        # Create FCU
        fcu = openstudio.model.ZoneHVACFourPipeFanCoil(
            self.model,
            self.model.alwaysOnDiscreteSchedule(),
            fan,
            cooling_coil,
            heating_coil
        )
        fcu.setName(f"{zone_name}_FCU")
        fcu.setMaximumSupplyAirTemperature(
            self.get_param('max_supply_air_temp', self.DEFAULT_MAX_SUPPLY_AIR_TEMP)
        )
        fcu.setMinimumSupplyAirTemperature(
            self.get_param('min_supply_air_temp', self.DEFAULT_MIN_SUPPLY_AIR_TEMP)
        )

        # Add to zone
        fcu.addToThermalZone(zone)

        return fcu


class SACTemplate(HVACTemplateBuilder):
    """
    SAC (Split Air Conditioner) Template.

    Creates PTAC (Packaged Terminal Air Conditioner) per zone.
    """

    name = "SAC"
    description = "Split Air Conditioner / PTAC"

    DEFAULT_FAN_EFFICIENCY = 0.5
    DEFAULT_COOLING_COP = 3.0

    def build_for_zone(
        self,
        zone: openstudio.model.ThermalZone,
        air_loop_name: str | None = None,
        plant_config: dict | None = None,
    ) -> HVACBuildResult:
        """Build PTAC for a zone."""
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        result = HVACBuildResult(
            zone_name=zone_name,
            system_type="SAC"
        )

        try:
            ptac = self._create_ptac(zone)
            result.created_objects.append(f"PTAC: {ptac.name().get()}")
            result.success = True

        except Exception as e:
            result.success = False
            result.errors.append(str(e))

        return result

    def _create_ptac(
        self,
        zone: openstudio.model.ThermalZone,
    ) -> openstudio.model.ZoneHVACPackagedTerminalAirConditioner:
        """Create a PTAC unit for a zone."""
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        # Create fan
        fan = openstudio.model.FanOnOff(self.model)
        fan.setName(f"{zone_name}_PTAC_Fan")
        fan.setFanEfficiency(self.get_param('fan_efficiency', self.DEFAULT_FAN_EFFICIENCY))

        # Create cooling coil
        cooling_coil = openstudio.model.CoilCoolingDXSingleSpeed(self.model)
        cooling_coil.setName(f"{zone_name}_PTAC_Cooling_Coil")
        cooling_coil.setRatedCOP(self.get_param('cooling_cop', self.DEFAULT_COOLING_COP))

        # Create heating coil
        heating_coil = openstudio.model.CoilHeatingElectric(self.model)
        heating_coil.setName(f"{zone_name}_PTAC_Heating_Coil")

        # Create PTAC
        ptac = openstudio.model.ZoneHVACPackagedTerminalAirConditioner(
            self.model,
            self.model.alwaysOnDiscreteSchedule(),
            fan,
            heating_coil,
            cooling_coil
        )
        ptac.setName(f"{zone_name}_PTAC")

        # Add to zone
        ptac.addToThermalZone(zone)

        return ptac


class EIACTemplate(SACTemplate):
    """EIAC (Individual AC) - alias for SAC."""
    name = "EIAC"
    description = "Individual Air Conditioner (alias for SAC)"


class GIACTemplate(SACTemplate):
    """GIAC (Individual AC) - alias for SAC."""
    name = "GIAC"
    description = "Individual Air Conditioner (alias for SAC)"
