"""Step List Panel - Widget for displaying and managing processing steps."""

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QHBoxLayout,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QBrush


class StepStatus:
    """Step execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class StepListPanel(QWidget):
    """Panel displaying the list of processing steps."""

    # Signals
    step_selected = Signal(str)  # Emits step name
    step_run_requested = Signal(str)  # Emits step name

    # Available steps with their display names
    STEPS = [
        ("01_NamingRules", "01. Naming Rules", "Enforce naming conventions"),
        ("02_Thermostat", "02. Thermostat", "Create dual setpoint thermostats"),
        ("03_BEMProtocol", "03. BEM-Protocol (Preview)", "Parse and preview HVAC rules"),
        ("04_HVAC", "04. HVAC Systems", "Build HVAC systems from protocol"),
        ("05_Schedules", "05. Operating Schedules", "Apply operation schedules"),
        ("06_Loads", "06. Internal Loads", "Apply ASHRAE-based loads"),
        ("07_Sizing", "07. Sizing Parameters", "Set sizing parameters"),
        ("08_QA", "08. QA Checks", "Run quality assurance checks"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)

        self.step_status: dict[str, str] = {}
        self._setup_ui()

    def _setup_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Step list
        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)

        # Populate steps
        for step_id, display_name, description in self.STEPS:
            item = QListWidgetItem(f"{display_name}\n  {description}")
            item.setData(Qt.UserRole, step_id)
            self.step_status[step_id] = StepStatus.PENDING
            self._update_item_style(item, StepStatus.PENDING)
            self.list_widget.addItem(item)

        layout.addWidget(self.list_widget)

    def _update_item_style(self, item: QListWidgetItem, status: str):
        """Update item visual style based on status."""
        colors = {
            StepStatus.PENDING: QColor(200, 200, 200),    # Gray
            StepStatus.RUNNING: QColor(255, 200, 100),    # Orange
            StepStatus.COMPLETED: QColor(150, 220, 150),  # Green
            StepStatus.FAILED: QColor(255, 150, 150),     # Red
            StepStatus.SKIPPED: QColor(180, 180, 220),    # Light purple
        }

        color = colors.get(status, colors[StepStatus.PENDING])
        item.setBackground(QBrush(color))

    def _on_item_clicked(self, item: QListWidgetItem):
        """Handle item click."""
        step_id = item.data(Qt.UserRole)
        self.step_selected.emit(step_id)

    def _on_item_double_clicked(self, item: QListWidgetItem):
        """Handle item double-click - run the step."""
        step_id = item.data(Qt.UserRole)
        self.step_run_requested.emit(step_id)

    def get_selected_step(self) -> str:
        """Get the currently selected step ID."""
        current = self.list_widget.currentItem()
        if current:
            return current.data(Qt.UserRole)
        return ""

    def set_step_status(self, step_id: str, status: str):
        """Update the status of a step."""
        self.step_status[step_id] = status

        # Find and update the item
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.data(Qt.UserRole) == step_id:
                self._update_item_style(item, status)
                break

    def reset_all_status(self):
        """Reset all steps to pending status."""
        for step_id in self.step_status:
            self.set_step_status(step_id, StepStatus.PENDING)
