"""Step Configuration Dialogs - Dialogs for configuring step parameters."""

from typing import Any

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QDoubleSpinBox,
    QCheckBox,
    QPushButton,
    QDialogButtonBox,
    QComboBox,
    QTextEdit,
)
from PySide6.QtCore import Qt


class BaseStepConfigDialog(QDialog):
    """Base class for step configuration dialogs."""

    def __init__(self, step_name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Configure: {step_name}")
        self.setMinimumWidth(400)

        self._args: dict[str, Any] = {}

    def get_args(self) -> dict[str, Any]:
        """Get the configured arguments."""
        return self._args


class NamingRulesConfigDialog(BaseStepConfigDialog):
    """Configuration dialog for Naming Rules step."""

    def __init__(self, parent=None):
        super().__init__("Naming Rules", parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Options group
        options_group = QGroupBox("Options")
        options_layout = QFormLayout(options_group)

        self.auto_rename_check = QCheckBox()
        self.auto_rename_check.setToolTip(
            "Automatically rename non-compliant objects to match the naming convention"
        )
        options_layout.addRow("Auto-rename non-compliant:", self.auto_rename_check)

        self.config_path_edit = QLineEdit()
        self.config_path_edit.setPlaceholderText("(Use default config)")
        options_layout.addRow("Config file:", self.config_path_edit)

        layout.addWidget(options_group)

        # Info
        info_label = QLabel(
            "This step validates zone, surface, and subsurface names\n"
            "against the patterns defined in naming_rules.yaml"
        )
        info_label.setStyleSheet("color: gray; font-style: italic;")
        layout.addWidget(info_label)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self):
        self._args = {
            'auto_rename': self.auto_rename_check.isChecked(),
        }
        config_path = self.config_path_edit.text().strip()
        if config_path:
            self._args['config_path'] = config_path

        self.accept()


class ThermostatConfigDialog(BaseStepConfigDialog):
    """Configuration dialog for Thermostat step."""

    def __init__(self, parent=None):
        super().__init__("Thermostat", parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Setpoints group
        setpoints_group = QGroupBox("Setpoints (°C)")
        setpoints_layout = QFormLayout(setpoints_group)

        self.heating_spin = QDoubleSpinBox()
        self.heating_spin.setRange(-10, 35)
        self.heating_spin.setValue(20.0)
        self.heating_spin.setSuffix(" °C")
        setpoints_layout.addRow("Heating setpoint:", self.heating_spin)

        self.cooling_spin = QDoubleSpinBox()
        self.cooling_spin.setRange(15, 40)
        self.cooling_spin.setValue(26.0)
        self.cooling_spin.setSuffix(" °C")
        setpoints_layout.addRow("Cooling setpoint:", self.cooling_spin)

        self.heating_setback_spin = QDoubleSpinBox()
        self.heating_setback_spin.setRange(-10, 30)
        self.heating_setback_spin.setValue(15.0)
        self.heating_setback_spin.setSuffix(" °C")
        setpoints_layout.addRow("Heating setback (unoccupied):", self.heating_setback_spin)

        self.cooling_setback_spin = QDoubleSpinBox()
        self.cooling_setback_spin.setRange(20, 45)
        self.cooling_setback_spin.setValue(30.0)
        self.cooling_setback_spin.setSuffix(" °C")
        setpoints_layout.addRow("Cooling setback (unoccupied):", self.cooling_setback_spin)

        layout.addWidget(setpoints_group)

        # Options group
        options_group = QGroupBox("Options")
        options_layout = QFormLayout(options_group)

        self.skip_existing_check = QCheckBox()
        self.skip_existing_check.setChecked(True)
        self.skip_existing_check.setToolTip("Skip zones that already have thermostats assigned")
        options_layout.addRow("Skip existing thermostats:", self.skip_existing_check)

        self.zone_filter_edit = QLineEdit()
        self.zone_filter_edit.setPlaceholderText("e.g., Office_.* (regex, leave empty for all)")
        options_layout.addRow("Zone filter:", self.zone_filter_edit)

        layout.addWidget(options_group)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self):
        self._args = {
            'heating_setpoint': self.heating_spin.value(),
            'cooling_setpoint': self.cooling_spin.value(),
            'heating_setback': self.heating_setback_spin.value(),
            'cooling_setback': self.cooling_setback_spin.value(),
            'skip_existing': self.skip_existing_check.isChecked(),
        }
        zone_filter = self.zone_filter_edit.text().strip()
        if zone_filter:
            self._args['zone_filter'] = zone_filter

        self.accept()


class BEMProtocolConfigDialog(BaseStepConfigDialog):
    """Configuration dialog for BEM-Protocol step (preview mode)."""

    def __init__(self, protocol_text: str = "", parent=None):
        super().__init__("BEM-Protocol (Preview)", parent)
        self._protocol_text = protocol_text
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Help
        help_group = QGroupBox("Syntax Help")
        help_layout = QVBoxLayout(help_group)
        help_label = QLabel(
            "Format: (ZoneMask) > Terminal > AirLoop >> PlantLoop > HeatSource > HeatRejection\n\n"
            "Examples:\n"
            "  (Office_.*) > VAV > A_01 >> P_CHW > CH_01 > CT_01\n"
            "  (Restroom_.*) > FCU > A_02 >> P_HW > B_01\n"
            "  (Corridor_.*|Stair_.*) > NONE"
        )
        help_label.setWordWrap(True)
        help_layout.addWidget(help_label)
        layout.addWidget(help_group)

        # Protocol editor
        editor_group = QGroupBox("Protocol Rules")
        editor_layout = QVBoxLayout(editor_group)

        self.protocol_edit = QTextEdit()
        self.protocol_edit.setPlaceholderText("Enter BEM-Protocol rules here...\nOne rule per line.")
        self.protocol_edit.setText(self._protocol_text)
        self.protocol_edit.setMinimumHeight(150)
        editor_layout.addWidget(self.protocol_edit)

        layout.addWidget(editor_group)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self):
        self._args = {
            'protocol_text': self.protocol_edit.toPlainText(),
        }
        self.accept()

    def get_protocol_text(self) -> str:
        """Get the protocol text."""
        return self._args.get('protocol_text', '')


class HVACSystemConfigDialog(BaseStepConfigDialog):
    """Configuration dialog for HVAC System step."""

    def __init__(self, protocol_text: str = "", parent=None):
        super().__init__("HVAC System", parent)
        self._protocol_text = protocol_text
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        self.setMinimumWidth(600)
        self.setMinimumHeight(500)

        # Protocol editor
        protocol_group = QGroupBox("BEM-Protocol Rules")
        protocol_layout = QVBoxLayout(protocol_group)

        help_label = QLabel(
            "Format: (ZoneMask) > Terminal > AirLoop >> PlantLoop\n"
            "Terminal Types: VAV, AHU, FCU, DVM, SAC, EIAC, GIAC, NONE"
        )
        help_label.setStyleSheet("color: gray;")
        protocol_layout.addWidget(help_label)

        self.protocol_edit = QTextEdit()
        self.protocol_edit.setPlaceholderText(
            "Enter BEM-Protocol rules here...\n\n"
            "Examples:\n"
            "(.*_DVM_.*) > DVM\n"
            "(.*_AHU[0-9]+.*) > AHU > AHU_Main\n"
            "(.*_FCU[0-9]+) > FCU\n"
            "(.*Corridor.*) > NONE"
        )
        self.protocol_edit.setText(self._protocol_text)
        self.protocol_edit.setMinimumHeight(200)
        protocol_layout.addWidget(self.protocol_edit)

        layout.addWidget(protocol_group)

        # Plant loops group
        plant_group = QGroupBox("Default Plant Loops")
        plant_layout = QFormLayout(plant_group)

        self.chw_loop_edit = QLineEdit()
        self.chw_loop_edit.setText("CHW_Loop")
        self.chw_loop_edit.setToolTip("Default chilled water loop name for cooling coils")
        plant_layout.addRow("CHW Loop:", self.chw_loop_edit)

        self.hw_loop_edit = QLineEdit()
        self.hw_loop_edit.setText("HW_Loop")
        self.hw_loop_edit.setToolTip("Default hot water loop name for heating coils")
        plant_layout.addRow("HW Loop:", self.hw_loop_edit)

        layout.addWidget(plant_group)

        # Options group
        options_group = QGroupBox("Options")
        options_layout = QFormLayout(options_group)

        self.skip_existing_check = QCheckBox()
        self.skip_existing_check.setChecked(True)
        self.skip_existing_check.setToolTip("Skip zones that already have HVAC equipment")
        options_layout.addRow("Skip existing HVAC:", self.skip_existing_check)

        layout.addWidget(options_group)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self):
        protocol_text = self.protocol_edit.toPlainText().strip()
        if not protocol_text:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Warning", "Please enter BEM-Protocol rules")
            return

        self._args = {
            'protocol_text': protocol_text,
            'default_chw_loop': self.chw_loop_edit.text().strip() or "CHW_Loop",
            'default_hw_loop': self.hw_loop_edit.text().strip() or "HW_Loop",
            'skip_existing': self.skip_existing_check.isChecked(),
        }
        self.accept()


class SizingConfigDialog(BaseStepConfigDialog):
    """Configuration dialog for Sizing step."""

    def __init__(self, parent=None):
        super().__init__("Sizing Parameters", parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Sizing factors
        factors_group = QGroupBox("Sizing Factors")
        factors_layout = QFormLayout(factors_group)

        self.zone_cooling_spin = QDoubleSpinBox()
        self.zone_cooling_spin.setRange(1.0, 2.0)
        self.zone_cooling_spin.setValue(1.15)
        self.zone_cooling_spin.setSingleStep(0.05)
        factors_layout.addRow("Zone Cooling Factor:", self.zone_cooling_spin)

        self.zone_heating_spin = QDoubleSpinBox()
        self.zone_heating_spin.setRange(1.0, 2.0)
        self.zone_heating_spin.setValue(1.25)
        self.zone_heating_spin.setSingleStep(0.05)
        factors_layout.addRow("Zone Heating Factor:", self.zone_heating_spin)

        layout.addWidget(factors_group)

        # Temperatures
        temps_group = QGroupBox("Design Temperatures (°C)")
        temps_layout = QFormLayout(temps_group)

        self.cooling_supply_spin = QDoubleSpinBox()
        self.cooling_supply_spin.setRange(10.0, 20.0)
        self.cooling_supply_spin.setValue(12.8)
        self.cooling_supply_spin.setSuffix(" °C")
        temps_layout.addRow("Cooling Supply Air:", self.cooling_supply_spin)

        self.heating_supply_spin = QDoubleSpinBox()
        self.heating_supply_spin.setRange(30.0, 50.0)
        self.heating_supply_spin.setValue(40.0)
        self.heating_supply_spin.setSuffix(" °C")
        temps_layout.addRow("Heating Supply Air:", self.heating_supply_spin)

        self.chw_temp_spin = QDoubleSpinBox()
        self.chw_temp_spin.setRange(4.0, 12.0)
        self.chw_temp_spin.setValue(6.7)
        self.chw_temp_spin.setSuffix(" °C")
        temps_layout.addRow("CHW Temperature:", self.chw_temp_spin)

        self.hw_temp_spin = QDoubleSpinBox()
        self.hw_temp_spin.setRange(40.0, 80.0)
        self.hw_temp_spin.setValue(60.0)
        self.hw_temp_spin.setSuffix(" °C")
        temps_layout.addRow("HW Temperature:", self.hw_temp_spin)

        layout.addWidget(temps_group)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self):
        self._args = {
            'zone_cooling_factor': self.zone_cooling_spin.value(),
            'zone_heating_factor': self.zone_heating_spin.value(),
            'cooling_supply_temp': self.cooling_supply_spin.value(),
            'heating_supply_temp': self.heating_supply_spin.value(),
            'chw_temp': self.chw_temp_spin.value(),
            'hw_temp': self.hw_temp_spin.value(),
        }
        self.accept()


class InternalLoadsConfigDialog(BaseStepConfigDialog):
    """Configuration dialog for Internal Loads step."""

    def __init__(self, parent=None):
        super().__init__("Internal Loads", parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Info
        info_label = QLabel(
            "This step applies ASHRAE 90.1-based internal loads:\n"
            "- People (occupancy density)\n"
            "- Lights (lighting power density)\n"
            "- Electric Equipment (equipment power density)\n\n"
            "Loads are assigned based on space type extracted from zone names."
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        # Options
        options_group = QGroupBox("Options")
        options_layout = QFormLayout(options_group)

        self.skip_existing_check = QCheckBox()
        self.skip_existing_check.setChecked(True)
        options_layout.addRow("Skip existing loads:", self.skip_existing_check)

        layout.addWidget(options_group)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self):
        self._args = {
            'skip_existing': self.skip_existing_check.isChecked(),
        }
        self.accept()


def get_step_config_dialog(step_id: str, **kwargs) -> BaseStepConfigDialog | None:
    """Factory function to get the appropriate config dialog for a step."""
    dialogs = {
        '01_NamingRules': NamingRulesConfigDialog,
        '02_Thermostat': ThermostatConfigDialog,
        '03_BEMProtocol': BEMProtocolConfigDialog,
        '04_HVAC': HVACSystemConfigDialog,
        '06_Loads': InternalLoadsConfigDialog,
        '07_Sizing': SizingConfigDialog,
        # '05_Schedules' and '08_QA' use defaults (no dialog needed)
    }

    dialog_class = dialogs.get(step_id)
    if dialog_class:
        return dialog_class(**kwargs)
    return None
