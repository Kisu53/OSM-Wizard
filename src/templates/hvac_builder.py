"""HVAC Template Builder - Base class and utilities for building HVAC systems."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from pathlib import Path

import openstudio
import yaml


@dataclass
class HVACBuildResult:
    """Result of building HVAC for a zone."""
    zone_name: str
    system_type: str
    success: bool = True
    created_objects: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class PlantLoopInfo:
    """Information about a plant loop."""
    name: str
    loop_type: str  # "chw", "hw", "cw"
    loop: Any = None  # openstudio.model.PlantLoop


class HVACTemplateBuilder(ABC):
    """Abstract base class for HVAC template builders."""

    # Template metadata
    name: str = "BaseTemplate"
    description: str = ""

    def __init__(self, model: openstudio.model.Model, config: dict | None = None):
        """
        Initialize the builder.

        Args:
            model: OpenStudio model to modify
            config: Optional configuration overrides
        """
        self.model = model
        self.config = config or {}
        self.defaults = self._load_defaults()

        # Cache for created loops
        self._air_loops: dict[str, openstudio.model.AirLoopHVAC] = {}
        self._plant_loops: dict[str, PlantLoopInfo] = {}

    def _load_defaults(self) -> dict:
        """Load default parameters from hvac_templates.yaml."""
        config_path = Path(__file__).parent.parent.parent / "config" / "hvac_templates.yaml"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                all_config = yaml.safe_load(f)
                templates = all_config.get('templates', {})
                return templates.get(self.name, {}).get('defaults', {})
        return {}

    def get_param(self, key: str, default: Any = None) -> Any:
        """Get a parameter value, checking config overrides first."""
        if key in self.config:
            return self.config[key]
        if key in self.defaults:
            return self.defaults[key]
        return default

    @abstractmethod
    def build_for_zone(
        self,
        zone: openstudio.model.ThermalZone,
        air_loop_name: str | None = None,
        plant_config: dict | None = None,
    ) -> HVACBuildResult:
        """
        Build HVAC system for a single zone.

        Args:
            zone: Thermal zone to add HVAC to
            air_loop_name: Name for air loop (if applicable)
            plant_config: Plant loop configuration

        Returns:
            HVACBuildResult with created objects and status
        """
        pass

    def get_or_create_air_loop(self, name: str) -> openstudio.model.AirLoopHVAC:
        """Get existing air loop or create a new one."""
        if name in self._air_loops:
            return self._air_loops[name]

        # Check if it already exists in the model
        existing = self.model.getAirLoopHVACByName(name)
        if not existing.empty():
            loop = existing.get()
            self._air_loops[name] = loop
            return loop

        # Create new
        loop = openstudio.model.AirLoopHVAC(self.model)
        loop.setName(name)
        self._air_loops[name] = loop
        return loop

    def get_or_create_plant_loop(
        self,
        name: str,
        loop_type: str,
    ) -> openstudio.model.PlantLoop:
        """Get existing plant loop or create a new one."""
        if name in self._plant_loops:
            return self._plant_loops[name].loop

        # Check if it already exists
        existing = self.model.getPlantLoopByName(name)
        if not existing.empty():
            loop = existing.get()
            self._plant_loops[name] = PlantLoopInfo(name=name, loop_type=loop_type, loop=loop)
            return loop

        # Create new plant loop
        loop = openstudio.model.PlantLoop(self.model)
        loop.setName(name)

        # Set sizing based on type
        sizing = loop.sizingPlant()
        if loop_type == "chw":
            sizing.setLoopType("Cooling")
            sizing.setDesignLoopExitTemperature(self.get_param('chw_temp', 6.7))
            sizing.setLoopDesignTemperatureDifference(5.0)
        elif loop_type == "hw":
            sizing.setLoopType("Heating")
            sizing.setDesignLoopExitTemperature(self.get_param('hw_temp', 60.0))
            sizing.setLoopDesignTemperatureDifference(10.0)
        elif loop_type == "cw":
            sizing.setLoopType("Condenser")
            sizing.setDesignLoopExitTemperature(29.4)
            sizing.setLoopDesignTemperatureDifference(5.6)

        self._plant_loops[name] = PlantLoopInfo(name=name, loop_type=loop_type, loop=loop)
        return loop

    def create_setpoint_manager_scheduled(
        self,
        name: str,
        setpoint: float,
    ) -> openstudio.model.SetpointManagerScheduled:
        """Create a scheduled setpoint manager."""
        schedule = openstudio.model.ScheduleConstant(self.model)
        schedule.setName(f"{name}_Schedule")
        schedule.setValue(setpoint)

        spm = openstudio.model.SetpointManagerScheduled(self.model, schedule)
        spm.setName(name)
        return spm


class NoneTemplate(HVACTemplateBuilder):
    """Template for unconditioned zones (no HVAC)."""

    name = "NONE"
    description = "No HVAC (unconditioned space)"

    def build_for_zone(
        self,
        zone: openstudio.model.ThermalZone,
        air_loop_name: str | None = None,
        plant_config: dict | None = None,
    ) -> HVACBuildResult:
        """Mark zone as unconditioned."""
        zone_name = zone.name().get() if zone.name().is_initialized() else "Unnamed"

        result = HVACBuildResult(
            zone_name=zone_name,
            system_type="NONE",
            success=True
        )
        result.created_objects.append(f"Zone {zone_name} marked as unconditioned")

        return result
