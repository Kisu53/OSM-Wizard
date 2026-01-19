"""Report Viewer - Widget for displaying step execution reports."""

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTextEdit,
    QComboBox,
    QLabel,
    QGroupBox,
    QPushButton,
    QFileDialog,
)
from PySide6.QtCore import Qt

from ..core.report import StepReport


class ReportViewer(QWidget):
    """Widget for viewing step execution reports."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.reports: list[StepReport] = []
        self._setup_ui()

    def _setup_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)

        # Report selector
        selector_layout = QHBoxLayout()
        selector_layout.addWidget(QLabel("Report:"))

        self.report_combo = QComboBox()
        self.report_combo.currentIndexChanged.connect(self._on_report_selected)
        selector_layout.addWidget(self.report_combo, 1)

        self.export_btn = QPushButton("Export JSON")
        self.export_btn.clicked.connect(self._on_export)
        self.export_btn.setEnabled(False)
        selector_layout.addWidget(self.export_btn)

        layout.addLayout(selector_layout)

        # Summary section
        summary_group = QGroupBox("Summary")
        summary_layout = QHBoxLayout(summary_group)

        self.status_label = QLabel("Status: -")
        summary_layout.addWidget(self.status_label)

        self.counts_label = QLabel("Created: - | Modified: - | Skipped: -")
        summary_layout.addWidget(self.counts_label)

        self.duration_label = QLabel("Duration: -")
        summary_layout.addWidget(self.duration_label)

        layout.addWidget(summary_group)

        # Messages section
        messages_group = QGroupBox("Messages")
        messages_layout = QVBoxLayout(messages_group)

        self.messages_text = QTextEdit()
        self.messages_text.setReadOnly(True)
        messages_layout.addWidget(self.messages_text)

        layout.addWidget(messages_group)

        # Raw JSON section
        json_group = QGroupBox("Raw JSON")
        json_layout = QVBoxLayout(json_group)

        self.json_text = QTextEdit()
        self.json_text.setReadOnly(True)
        self.json_text.setFontFamily("Consolas")
        json_layout.addWidget(self.json_text)

        layout.addWidget(json_group)

    def add_report(self, report: StepReport):
        """Add a report to the viewer."""
        self.reports.append(report)
        self.report_combo.addItem(
            f"Step {report.step_number}: {report.step_name}",
            len(self.reports) - 1
        )
        self.report_combo.setCurrentIndex(len(self.reports) - 1)
        self.export_btn.setEnabled(True)

    def clear_reports(self):
        """Clear all reports."""
        self.reports.clear()
        self.report_combo.clear()
        self._clear_display()
        self.export_btn.setEnabled(False)

    def _clear_display(self):
        """Clear the display fields."""
        self.status_label.setText("Status: -")
        self.counts_label.setText("Created: - | Modified: - | Skipped: -")
        self.duration_label.setText("Duration: -")
        self.messages_text.clear()
        self.json_text.clear()

    def _on_report_selected(self, index: int):
        """Handle report selection."""
        if index < 0 or index >= len(self.reports):
            self._clear_display()
            return

        report = self.reports[index]

        # Update summary
        status = "✓ Success" if report.success else "✗ Failed"
        status_color = "green" if report.success else "red"
        self.status_label.setText(f"Status: <span style='color:{status_color}'>{status}</span>")
        self.status_label.setTextFormat(Qt.RichText)

        self.counts_label.setText(
            f"Created: {report.created_count} | "
            f"Modified: {report.modified_count} | "
            f"Skipped: {report.skipped_count}"
        )

        self.duration_label.setText(f"Duration: {report.duration_seconds:.2f}s")

        # Update messages
        messages = []

        if report.errors:
            messages.append("=== ERRORS ===")
            for err in report.errors:
                messages.append(f"  ✗ {err}")
            messages.append("")

        if report.warnings:
            messages.append("=== WARNINGS ===")
            for warn in report.warnings:
                messages.append(f"  ⚠ {warn}")
            messages.append("")

        if report.info:
            messages.append("=== INFO ===")
            for info in report.info:
                messages.append(f"  • {info}")

        self.messages_text.setText("\n".join(messages))

        # Update JSON
        self.json_text.setText(report.to_json())

    def _on_export(self):
        """Export the current report to JSON file."""
        index = self.report_combo.currentIndex()
        if index < 0 or index >= len(self.reports):
            return

        report = self.reports[index]

        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Export Report",
            f"Step{report.step_number:02d}_{report.step_name}.json",
            "JSON Files (*.json);;All Files (*)"
        )

        if filepath:
            report.save(filepath)
