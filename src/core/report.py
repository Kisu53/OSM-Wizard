"""Step Report - JSON report generation for each step execution."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
import json


@dataclass
class StepReport:
    """Report generated after each step execution."""

    step_name: str
    step_number: int
    success: bool = True

    # Counts
    created_count: int = 0
    modified_count: int = 0
    deleted_count: int = 0
    skipped_count: int = 0

    # Messages
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)

    # Applied arguments/parameters
    applied_args: dict[str, Any] = field(default_factory=dict)

    # Timing
    start_time: datetime = field(default_factory=datetime.now)
    end_time: datetime | None = None

    # Input/Output files
    input_osm: str = ""
    output_osm: str = ""

    def add_error(self, message: str) -> None:
        """Add an error message and mark as failed."""
        self.errors.append(message)
        self.success = False

    def add_warning(self, message: str) -> None:
        """Add a warning message."""
        self.warnings.append(message)

    def add_info(self, message: str) -> None:
        """Add an info message."""
        self.info.append(message)

    def finish(self) -> None:
        """Mark the report as finished."""
        self.end_time = datetime.now()

    @property
    def duration_seconds(self) -> float:
        """Get execution duration in seconds."""
        if self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time).total_seconds()

    def to_dict(self) -> dict[str, Any]:
        """Convert report to dictionary for JSON serialization."""
        return {
            "step_name": self.step_name,
            "step_number": self.step_number,
            "success": self.success,
            "counts": {
                "created": self.created_count,
                "modified": self.modified_count,
                "deleted": self.deleted_count,
                "skipped": self.skipped_count,
            },
            "messages": {
                "errors": self.errors,
                "warnings": self.warnings,
                "info": self.info,
            },
            "applied_args": self.applied_args,
            "timing": {
                "start": self.start_time.isoformat(),
                "end": self.end_time.isoformat() if self.end_time else None,
                "duration_seconds": self.duration_seconds,
            },
            "files": {
                "input_osm": self.input_osm,
                "output_osm": self.output_osm,
            },
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert report to JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def save(self, filepath: str) -> None:
        """Save report to JSON file."""
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(self.to_json())
