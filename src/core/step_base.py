"""Base class for all step implementations."""

from abc import ABC, abstractmethod
from typing import Any

import openstudio

from .report import StepReport


class StepBase(ABC):
    """Abstract base class for OSM processing steps."""

    # Step metadata - override in subclasses
    name: str = "BaseStep"
    description: str = ""
    step_number: int = 0

    def __init__(self):
        self.model: openstudio.model.Model | None = None
        self.report: StepReport | None = None

    @abstractmethod
    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """
        Validate input arguments before execution.

        Args:
            args: Dictionary of step arguments

        Returns:
            List of validation error messages (empty if valid)
        """
        pass

    @abstractmethod
    def execute(self, model: openstudio.model.Model, args: dict[str, Any]) -> StepReport:
        """
        Execute the step on the given model.

        Args:
            model: OpenStudio Model object
            args: Dictionary of step arguments

        Returns:
            StepReport with execution results
        """
        pass

    def _create_report(self, args: dict[str, Any]) -> StepReport:
        """Create a new report for this step."""
        report = StepReport(
            step_name=self.name,
            step_number=self.step_number,
        )
        report.applied_args = args.copy()
        return report

    def get_zones(self, model: openstudio.model.Model) -> list:
        """Get all thermal zones from the model."""
        return list(model.getThermalZones())

    def get_spaces(self, model: openstudio.model.Model) -> list:
        """Get all spaces from the model."""
        return list(model.getSpaces())

    def get_surfaces(self, model: openstudio.model.Model) -> list:
        """Get all surfaces from the model."""
        return list(model.getSurfaces())

    def get_subsurfaces(self, model: openstudio.model.Model) -> list:
        """Get all subsurfaces from the model."""
        return list(model.getSubSurfaces())
