"""Step Runner - Core engine for loading, applying, and saving OSM models."""

from pathlib import Path
from typing import Any

import openstudio

from .step_base import StepBase
from .report import StepReport


class StepRunner:
    """
    Core engine that orchestrates step execution.

    Workflow: Load OSM → Apply Step Script → Validate → Save OSM + JSON report
    """

    def __init__(self, output_dir: str | Path | None = None):
        """
        Initialize the step runner.

        Args:
            output_dir: Directory for output files. If None, uses input file directory.
        """
        self.output_dir = Path(output_dir) if output_dir else None
        self.model: openstudio.model.Model | None = None
        self.current_osm_path: Path | None = None
        self.steps_executed: list[StepReport] = []

    def load_osm(self, filepath: str | Path) -> openstudio.model.Model:
        """
        Load an OSM file.

        Args:
            filepath: Path to the OSM file

        Returns:
            Loaded OpenStudio Model

        Raises:
            FileNotFoundError: If the file doesn't exist
            ValueError: If the file cannot be loaded
        """
        filepath = Path(filepath)

        if not filepath.exists():
            raise FileNotFoundError(f"OSM file not found: {filepath}")

        # Load the model using OpenStudio
        translator = openstudio.osversion.VersionTranslator()
        model_optional = translator.loadModel(openstudio.path(str(filepath)))

        if model_optional.empty():
            raise ValueError(f"Failed to load OSM file: {filepath}")

        self.model = model_optional.get()
        self.current_osm_path = filepath

        return self.model

    def save_osm(self, filepath: str | Path | None = None) -> Path:
        """
        Save the current model to an OSM file.

        Args:
            filepath: Path for the output file. If None, generates based on step.

        Returns:
            Path to the saved file

        Raises:
            RuntimeError: If no model is loaded
        """
        if self.model is None:
            raise RuntimeError("No model loaded. Call load_osm() first.")

        if filepath is None:
            raise ValueError("Output filepath must be specified")

        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        # Save the model
        self.model.save(openstudio.path(str(filepath)), True)

        return filepath

    def run_step(
        self,
        step: StepBase,
        args: dict[str, Any] | None = None,
        save_output: bool = True,
    ) -> StepReport:
        """
        Execute a single step on the current model.

        Args:
            step: Step instance to execute
            args: Arguments for the step
            save_output: Whether to save OSM and report after execution

        Returns:
            StepReport with execution results
        """
        if self.model is None:
            raise RuntimeError("No model loaded. Call load_osm() first.")

        args = args or {}

        # Validate arguments
        validation_errors = step.validate_args(args)
        if validation_errors:
            report = step._create_report(args)
            for error in validation_errors:
                report.add_error(f"Validation: {error}")
            report.finish()
            return report

        # Set input file path
        input_osm = str(self.current_osm_path) if self.current_osm_path else ""

        # Execute the step
        report = step.execute(self.model, args)
        report.input_osm = input_osm
        report.finish()

        # Save outputs if requested
        if save_output:
            output_dir = self.output_dir or (self.current_osm_path.parent if self.current_osm_path else Path.cwd())
            output_dir = Path(output_dir)

            # Generate output filenames
            step_prefix = f"Step{step.step_number:02d}_{step.name}"
            osm_path = output_dir / f"{step_prefix}.osm"
            json_path = output_dir / f"{step_prefix}.json"

            # Save OSM
            self.save_osm(osm_path)
            report.output_osm = str(osm_path)
            self.current_osm_path = osm_path

            # Save report
            report.save(str(json_path))

        self.steps_executed.append(report)
        return report

    def run_steps(
        self,
        steps: list[tuple[StepBase, dict[str, Any] | None]],
        stop_on_error: bool = True,
    ) -> list[StepReport]:
        """
        Execute multiple steps in sequence.

        Args:
            steps: List of (step, args) tuples
            stop_on_error: Whether to stop execution on first error

        Returns:
            List of StepReports
        """
        reports = []

        for step, args in steps:
            report = self.run_step(step, args)
            reports.append(report)

            if not report.success and stop_on_error:
                break

        return reports

    def generate_manifest(self, filepath: str | Path) -> None:
        """
        Generate a project manifest with all executed steps.

        Args:
            filepath: Path for the manifest file
        """
        import json

        manifest = {
            "project": "BEM-OSM Patcher",
            "version": "1.0",
            "steps": [report.to_dict() for report in self.steps_executed],
            "total_steps": len(self.steps_executed),
            "all_successful": all(r.success for r in self.steps_executed),
        }

        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
