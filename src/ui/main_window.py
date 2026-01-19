"""Main Window - Primary application window with wizard-style interface."""

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QTabWidget,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QLabel,
    QGroupBox,
    QTextEdit,
    QProgressBar,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor

from ..core.step_runner import StepRunner
from ..core.report import StepReport
from ..steps.naming_rules import NamingRulesStep
from ..steps.thermostat import ThermostatStep
from ..steps.hvac_system import HVACSystemStep
from ..steps.schedules import SchedulesStep
from ..steps.internal_loads import InternalLoadsStep
from ..steps.sizing import SizingStep
from ..steps.qa_checks import QAChecksStep
from ..protocols.bem_protocol import (
    BEMProtocolParser,
    generate_preview_table,
    suggest_protocol_from_zones,
)
from .step_panel import StepListPanel, StepStatus
from .report_viewer import ReportViewer
from .step_config_dialog import get_step_config_dialog


class MainWindow(QMainWindow):
    """Main application window for BEM-OSM Patcher."""

    # Signals
    osm_loaded = Signal(str)  # Emits OSM file path
    step_completed = Signal(object)  # Emits StepReport

    def __init__(self):
        super().__init__()

        self.runner: Optional[StepRunner] = None
        self.current_osm_path: Optional[Path] = None
        self.zone_names: list[str] = []  # Cache zone names for protocol validation

        self._setup_ui()
        self._setup_menu()
        self._setup_statusbar()

    def _setup_ui(self):
        """Initialize the main UI layout."""
        self.setWindowTitle("BEM-OSM Patcher")
        self.setMinimumSize(1200, 800)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)

        # Main layout with splitter
        layout = QHBoxLayout(central)
        splitter = QSplitter(Qt.Horizontal)

        # Left panel - Step list and execution
        left_panel = self._create_left_panel()
        splitter.addWidget(left_panel)

        # Right panel - Tabs for different functions
        right_panel = self._create_right_panel()
        splitter.addWidget(right_panel)

        # Set initial splitter sizes (30% left, 70% right)
        splitter.setSizes([300, 700])

        layout.addWidget(splitter)

    def _create_left_panel(self) -> QWidget:
        """Create the left panel with step list and controls."""
        panel = QWidget()
        layout = QVBoxLayout(panel)

        # File section
        file_group = QGroupBox("OSM File")
        file_layout = QVBoxLayout(file_group)

        self.file_label = QLabel("No file loaded")
        self.file_label.setWordWrap(True)
        file_layout.addWidget(self.file_label)

        file_buttons = QHBoxLayout()
        self.load_btn = QPushButton("Load OSM")
        self.load_btn.clicked.connect(self._on_load_osm)
        file_buttons.addWidget(self.load_btn)

        self.save_btn = QPushButton("Save OSM")
        self.save_btn.clicked.connect(self._on_save_osm)
        self.save_btn.setEnabled(False)
        file_buttons.addWidget(self.save_btn)

        file_layout.addLayout(file_buttons)
        layout.addWidget(file_group)

        # Steps section
        steps_group = QGroupBox("Processing Steps")
        steps_layout = QVBoxLayout(steps_group)

        self.step_panel = StepListPanel()
        self.step_panel.step_selected.connect(self._on_step_selected)
        self.step_panel.step_run_requested.connect(self._on_run_step)
        steps_layout.addWidget(self.step_panel)

        # Run buttons
        run_buttons = QHBoxLayout()
        self.run_selected_btn = QPushButton("Run Selected")
        self.run_selected_btn.clicked.connect(self._on_run_selected)
        self.run_selected_btn.setEnabled(False)
        run_buttons.addWidget(self.run_selected_btn)

        self.run_all_btn = QPushButton("Run All")
        self.run_all_btn.clicked.connect(self._on_run_all)
        self.run_all_btn.setEnabled(False)
        run_buttons.addWidget(self.run_all_btn)

        steps_layout.addLayout(run_buttons)
        layout.addWidget(steps_group)

        # Progress section
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout(progress_group)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        progress_layout.addWidget(self.progress_bar)

        self.progress_label = QLabel("")
        progress_layout.addWidget(self.progress_label)

        layout.addWidget(progress_group)

        layout.addStretch()
        return panel

    def _create_right_panel(self) -> QWidget:
        """Create the right panel with tabs."""
        panel = QWidget()
        layout = QVBoxLayout(panel)

        # Tab widget
        self.tabs = QTabWidget()

        # Geometry tab
        geometry_tab = self._create_geometry_tab()
        self.tabs.addTab(geometry_tab, "Geometry")

        # HVAC tab (protocol editor)
        hvac_tab = self._create_hvac_tab()
        self.tabs.addTab(hvac_tab, "HVAC")

        # Schedules tab (placeholder)
        schedules_tab = self._create_placeholder_tab("Schedules configuration will be here")
        self.tabs.addTab(schedules_tab, "Schedules")

        # Loads tab (placeholder)
        loads_tab = self._create_placeholder_tab("Internal loads configuration will be here")
        self.tabs.addTab(loads_tab, "Loads")

        # Sizing tab (placeholder)
        sizing_tab = self._create_placeholder_tab("Sizing parameters will be here")
        self.tabs.addTab(sizing_tab, "Sizing")

        # QA tab (placeholder)
        qa_tab = self._create_placeholder_tab("QA checks and validation will be here")
        self.tabs.addTab(qa_tab, "QA")

        # Report tab
        self.report_viewer = ReportViewer()
        self.tabs.addTab(self.report_viewer, "Report")

        layout.addWidget(self.tabs)
        return panel

    def _create_geometry_tab(self) -> QWidget:
        """Create the geometry information tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Summary info
        summary_group = QGroupBox("Model Summary")
        summary_layout = QHBoxLayout(summary_group)

        self.zones_count_label = QLabel("Zones: -")
        self.spaces_count_label = QLabel("Spaces: -")
        self.surfaces_count_label = QLabel("Surfaces: -")
        self.subsurfaces_count_label = QLabel("SubSurfaces: -")

        summary_layout.addWidget(self.zones_count_label)
        summary_layout.addWidget(self.spaces_count_label)
        summary_layout.addWidget(self.surfaces_count_label)
        summary_layout.addWidget(self.subsurfaces_count_label)
        summary_layout.addStretch()

        layout.addWidget(summary_group)

        # Zone table
        zones_group = QGroupBox("Thermal Zones")
        zones_layout = QVBoxLayout(zones_group)

        self.zone_table = QTableWidget()
        self.zone_table.setColumnCount(3)
        self.zone_table.setHorizontalHeaderLabels(["Zone Name", "Floor", "System Code"])
        self.zone_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.zone_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.zone_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.zone_table.setSelectionBehavior(QTableWidget.SelectRows)
        zones_layout.addWidget(self.zone_table)

        layout.addWidget(zones_group)

        return tab

    def _create_hvac_tab(self) -> QWidget:
        """Create the HVAC protocol editor tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Help section
        help_group = QGroupBox("BEM-Protocol Help")
        help_layout = QVBoxLayout(help_group)

        help_text = QLabel(
            "Format: (ZoneMask) > Terminal > AirLoop >> PlantLoop > HeatSource > HeatRejection\n\n"
            "Terminal Types: VAV, FCU, DVM, SAC, AHU, EIAC, GIAC, NONE\n\n"
            "Examples:\n"
            "  (.*_DVM_.*) > DVM                    # All DVM zones\n"
            "  (.*_AHU[0-9]+) > AHU > AHU_01        # AHU zones to AHU_01\n"
            "  (.*_FCU[0-9]+) > FCU                 # FCU zones\n"
            "  (.*Corridor.*|.*Stair.*) > NONE     # Unconditioned"
        )
        help_text.setWordWrap(True)
        help_layout.addWidget(help_text)
        layout.addWidget(help_group)

        # Protocol editor with buttons
        editor_group = QGroupBox("Protocol Editor")
        editor_layout = QVBoxLayout(editor_group)

        # Button row
        btn_layout = QHBoxLayout()

        self.suggest_btn = QPushButton("Auto-Suggest from Zones")
        self.suggest_btn.clicked.connect(self._on_suggest_protocol)
        self.suggest_btn.setEnabled(False)
        btn_layout.addWidget(self.suggest_btn)

        btn_layout.addStretch()

        self.validate_btn = QPushButton("Validate")
        self.validate_btn.clicked.connect(self._on_validate_protocol)
        btn_layout.addWidget(self.validate_btn)

        self.preview_btn = QPushButton("Preview Assignments")
        self.preview_btn.clicked.connect(self._on_apply_protocol)
        self.preview_btn.setEnabled(False)
        btn_layout.addWidget(self.preview_btn)

        editor_layout.addLayout(btn_layout)

        # Editor
        self.protocol_editor = QTextEdit()
        self.protocol_editor.setPlaceholderText(
            "Enter BEM-Protocol rules here...\n"
            "One rule per line.\n\n"
            "# Comments start with #"
        )
        self.protocol_editor.setMinimumHeight(150)
        editor_layout.addWidget(self.protocol_editor)

        layout.addWidget(editor_group)

        # Validation output
        validation_group = QGroupBox("Validation & Preview")
        validation_layout = QVBoxLayout(validation_group)

        self.protocol_output = QTextEdit()
        self.protocol_output.setReadOnly(True)
        self.protocol_output.setFontFamily("Consolas")
        validation_layout.addWidget(self.protocol_output)

        layout.addWidget(validation_group)

        return tab

    def _create_placeholder_tab(self, text: str) -> QWidget:
        """Create a placeholder tab with a label."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        label = QLabel(text)
        label.setAlignment(Qt.AlignCenter)
        layout.addWidget(label)
        return tab

    def _setup_menu(self):
        """Set up the menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("File")

        open_action = QAction("Open OSM...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self._on_load_osm)
        file_menu.addAction(open_action)

        save_action = QAction("Save OSM", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self._on_save_osm)
        file_menu.addAction(save_action)

        save_as_action = QAction("Save OSM As...", self)
        save_as_action.setShortcut("Ctrl+Shift+S")
        save_as_action.triggered.connect(self._on_save_osm_as)
        file_menu.addAction(save_as_action)

        file_menu.addSeparator()

        export_manifest = QAction("Export Manifest...", self)
        export_manifest.triggered.connect(self._on_export_manifest)
        file_menu.addAction(export_manifest)

        file_menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Help menu
        help_menu = menubar.addMenu("Help")

        about_action = QAction("About", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _setup_statusbar(self):
        """Set up the status bar."""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        self.statusbar.showMessage("Ready")

    # Event handlers

    def _on_load_osm(self):
        """Handle OSM file loading."""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Open OSM File",
            "",
            "OpenStudio Model (*.osm);;All Files (*)"
        )

        if not filepath:
            return

        try:
            self.runner = StepRunner()
            model = self.runner.load_osm(filepath)
            self.current_osm_path = Path(filepath)

            self.file_label.setText(f"Loaded: {self.current_osm_path.name}")
            self.save_btn.setEnabled(True)
            self.run_selected_btn.setEnabled(True)
            self.run_all_btn.setEnabled(True)
            self.suggest_btn.setEnabled(True)
            self.preview_btn.setEnabled(True)

            # Reset step status
            self.step_panel.reset_all_status()

            self._update_geometry_info(model)
            self.osm_loaded.emit(filepath)
            self.statusbar.showMessage(f"Loaded: {filepath}")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load OSM file:\n{str(e)}")

    def _on_save_osm(self):
        """Handle OSM file saving."""
        if self.runner is None or self.current_osm_path is None:
            return

        try:
            self.runner.save_osm(self.current_osm_path)
            self.statusbar.showMessage(f"Saved: {self.current_osm_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save OSM file:\n{str(e)}")

    def _on_save_osm_as(self):
        """Handle Save As dialog."""
        if self.runner is None:
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Save OSM File",
            "",
            "OpenStudio Model (*.osm);;All Files (*)"
        )

        if not filepath:
            return

        try:
            self.runner.save_osm(filepath)
            self.current_osm_path = Path(filepath)
            self.file_label.setText(f"Loaded: {self.current_osm_path.name}")
            self.statusbar.showMessage(f"Saved: {filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save OSM file:\n{str(e)}")

    def _on_export_manifest(self):
        """Export project manifest."""
        if self.runner is None:
            QMessageBox.warning(self, "Warning", "No project to export")
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Export Manifest",
            "project_manifest.json",
            "JSON Files (*.json);;All Files (*)"
        )

        if not filepath:
            return

        try:
            self.runner.generate_manifest(filepath)
            self.statusbar.showMessage(f"Exported manifest: {filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to export manifest:\n{str(e)}")

    def _on_step_selected(self, step_name: str):
        """Handle step selection in the list."""
        self.statusbar.showMessage(f"Selected step: {step_name}")

    def _on_run_step(self, step_id: str):
        """Handle request to run a specific step."""
        if self.runner is None:
            QMessageBox.warning(self, "Warning", "Please load an OSM file first")
            return

        # Get step instance and config dialog
        step = self._get_step_instance(step_id)
        if step is None:
            QMessageBox.warning(self, "Warning", f"Step not implemented: {step_id}")
            return

        # Prepare kwargs for dialog
        dialog_kwargs = {'parent': self}

        # For HVAC step, pass current protocol text from editor
        if step_id == '04_HVAC':
            dialog_kwargs['protocol_text'] = self.protocol_editor.toPlainText()

        # Show config dialog
        dialog = get_step_config_dialog(step_id, **dialog_kwargs)
        if dialog is None:
            # No config needed, use defaults
            args = {}
        else:
            if dialog.exec() != dialog.Accepted:
                return
            args = dialog.get_args()

        # Run the step
        self._execute_step(step_id, step, args)

    def _get_step_instance(self, step_id: str):
        """Get a step instance by ID."""
        step_map = {
            '01_NamingRules': NamingRulesStep,
            '02_Thermostat': ThermostatStep,
            '04_HVAC': HVACSystemStep,
            '05_Schedules': SchedulesStep,
            '06_Loads': InternalLoadsStep,
            '07_Sizing': SizingStep,
            '08_QA': QAChecksStep,
        }
        step_class = step_map.get(step_id)
        if step_class:
            return step_class()
        return None

    def _execute_step(self, step_id: str, step, args: dict):
        """Execute a step and update UI."""
        self.step_panel.set_step_status(step_id, StepStatus.RUNNING)
        self.progress_label.setText(f"Running: {step.name}...")
        self.statusbar.showMessage(f"Running step: {step.name}")

        try:
            # Set output directory
            if self.current_osm_path:
                self.runner.output_dir = self.current_osm_path.parent / "output"

            report = self.runner.run_step(step, args)

            # Update UI based on result
            if report.success:
                self.step_panel.set_step_status(step_id, StepStatus.COMPLETED)
                self.progress_label.setText(f"Completed: {step.name}")
                self.statusbar.showMessage(f"Step completed: {step.name}")
            else:
                self.step_panel.set_step_status(step_id, StepStatus.FAILED)
                self.progress_label.setText(f"Failed: {step.name}")
                self.statusbar.showMessage(f"Step failed: {step.name}")

            # Add report to viewer
            self.report_viewer.add_report(report)

            # Switch to report tab
            self.tabs.setCurrentWidget(self.report_viewer)

            self.step_completed.emit(report)

        except Exception as e:
            self.step_panel.set_step_status(step_id, StepStatus.FAILED)
            self.progress_label.setText(f"Error: {step.name}")
            QMessageBox.critical(self, "Step Error", f"Error executing step:\n{str(e)}")

    def _on_run_selected(self):
        """Run the currently selected step."""
        step_id = self.step_panel.get_selected_step()
        if step_id:
            self._on_run_step(step_id)

    def _on_run_all(self):
        """Run all steps in sequence."""
        self.statusbar.showMessage("Running all steps...")
        # TODO: Implement sequential step execution

    def _on_suggest_protocol(self):
        """Auto-suggest protocol rules from zone names."""
        if not self.zone_names:
            self.protocol_output.setText("No zones loaded. Please load an OSM file first.")
            return

        suggested = suggest_protocol_from_zones(self.zone_names)
        self.protocol_editor.setText(suggested)
        self.protocol_output.setText("Protocol rules suggested based on zone naming patterns.\nReview and modify as needed.")

    def _on_validate_protocol(self):
        """Validate protocol syntax without zone matching."""
        protocol_text = self.protocol_editor.toPlainText()
        if not protocol_text.strip():
            self.protocol_output.setText("No protocol rules entered.")
            return

        parser = BEMProtocolParser()
        result = parser.parse(protocol_text)

        output_lines = ["Syntax Validation Results", "=" * 40, ""]

        if result.errors:
            output_lines.append("ERRORS:")
            for err in result.errors:
                output_lines.append(f"  ✗ {err}")
            output_lines.append("")

        if result.warnings:
            output_lines.append("WARNINGS:")
            for warn in result.warnings:
                output_lines.append(f"  ⚠ {warn}")
            output_lines.append("")

        if result.is_valid:
            output_lines.append(f"✓ {len(result.rules)} valid rules parsed")
        else:
            output_lines.append("✗ Validation failed - fix errors above")

        self.protocol_output.setText("\n".join(output_lines))

    def _on_apply_protocol(self):
        """Apply BEM-Protocol (preview mode with zone matching)."""
        protocol_text = self.protocol_editor.toPlainText()
        if not protocol_text.strip():
            self.protocol_output.setText("No protocol rules entered.")
            return

        if not self.zone_names:
            self.protocol_output.setText("No zones loaded. Please load an OSM file first.")
            return

        # Parse and validate with zone matching
        parser = BEMProtocolParser()
        result = parser.validate(protocol_text, self.zone_names)

        # Generate preview
        zone_assignments = {}
        for rule in result.rules:
            for zone in rule.matched_zones:
                zone_assignments[zone] = rule

        preview = generate_preview_table(result, zone_assignments)
        self.protocol_output.setText(preview)

    def _on_about(self):
        """Show about dialog."""
        QMessageBox.about(
            self,
            "About BEM-OSM Patcher",
            "BEM-OSM Patcher v1.0\n\n"
            "Internal tool for applying step-by-step scripts\n"
            "to geometry-only OSM files.\n\n"
            "OpenStudio 3.9"
        )

    def _update_geometry_info(self, model):
        """Update geometry information display."""
        try:
            zones = list(model.getThermalZones())
            spaces = list(model.getSpaces())
            surfaces = list(model.getSurfaces())
            subsurfaces = list(model.getSubSurfaces())

            # Update summary labels
            self.zones_count_label.setText(f"Zones: {len(zones)}")
            self.spaces_count_label.setText(f"Spaces: {len(spaces)}")
            self.surfaces_count_label.setText(f"Surfaces: {len(surfaces)}")
            self.subsurfaces_count_label.setText(f"SubSurfaces: {len(subsurfaces)}")

            # Cache zone names
            self.zone_names = []
            for zone in zones:
                if zone.name().is_initialized():
                    self.zone_names.append(zone.name().get())

            # Populate zone table
            self.zone_table.setRowCount(len(zones))

            for i, zone in enumerate(zones):
                name = zone.name().get() if zone.name().is_initialized() else "Unnamed"
                self.zone_names.append(name) if name not in self.zone_names else None

                # Parse zone name to extract floor and system code
                floor, system_code = self._parse_zone_name(name)

                # Zone name
                name_item = QTableWidgetItem(name)
                self.zone_table.setItem(i, 0, name_item)

                # Floor
                floor_item = QTableWidgetItem(floor)
                floor_item.setTextAlignment(Qt.AlignCenter)
                self.zone_table.setItem(i, 1, floor_item)

                # System code
                system_item = QTableWidgetItem(system_code)
                system_item.setTextAlignment(Qt.AlignCenter)

                # Color code by system type
                color = self._get_system_color(system_code)
                if color:
                    system_item.setBackground(color)

                self.zone_table.setItem(i, 2, system_item)

        except Exception as e:
            self.zones_count_label.setText(f"Error: {str(e)}")

    def _parse_zone_name(self, name: str) -> tuple[str, str]:
        """Parse zone name to extract floor and system code."""
        import re

        # Pattern: {Floor}_{SpaceType}_{SystemCode}
        # Examples: B5_Corridor_DVM_G1, 3F_OpenOffice_AHU2

        parts = name.split('_')
        if len(parts) >= 2:
            floor = parts[0]
            # System code is typically in the last part(s)
            system_code = '_'.join(parts[-1:]) if len(parts) > 2 else ""

            # Try to extract system type
            system_match = re.search(r'(DVM|AHU|FCU|SAC|EIAC|GIAC)[_]?.*$', name)
            if system_match:
                system_code = system_match.group(0)

            return floor, system_code

        return "", ""

    def _get_system_color(self, system_code: str) -> QColor | None:
        """Get color for system type visualization."""
        if not system_code:
            return None

        system_code_upper = system_code.upper()

        if 'DVM' in system_code_upper:
            return QColor(200, 230, 255)  # Light blue
        elif 'AHU' in system_code_upper:
            return QColor(200, 255, 200)  # Light green
        elif 'FCU' in system_code_upper:
            return QColor(255, 230, 200)  # Light orange
        elif 'SAC' in system_code_upper:
            return QColor(255, 200, 255)  # Light purple
        elif 'EIAC' in system_code_upper or 'GIAC' in system_code_upper:
            return QColor(255, 255, 200)  # Light yellow

        return None
