from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


TOUR_STEPS = [
    (
        "1. Open a form",
        "Choose Try sample to open the included two-page example, or Open my form to select "
        "your own PDF or scanned image. The original file is never edited.",
    ),
    (
        "2. Detect the fields",
        "Choose Detect fields. The app looks for existing PDF form fields, common printed labels "
        "and text in scanned pages using offline OCR in the Windows build. Blue boxes are "
        "suggestions; detection is not perfect.",
    ),
    (
        "3. Review the blue boxes",
        "Click a field in the left Fields list or on the page. Drag the box to move it and drag "
        "its lower-right corner to resize it. Remove boxes that do not belong.",
    ),
    (
        "4. Use customer data",
        "Choose Try sample or More → Use demo customer data to practise without Excel. To use "
        "your own customers, choose More → Create starter Excel file, replace the fictional "
        "rows, then choose More → Load my Excel / CSV.",
    ),
    (
        "5. Check field mappings",
        "Select each field and check its Master-data column on the right. The column name must "
        "match the heading in your Excel sheet. Account numbers and CNICs should be stored as text.",
    ),
    (
        "6. Save and generate",
        "Choose Save template to reuse the layout. Choose Generate PDF to fill the selected "
        "customer row and preview the flattened result. Print at Actual Size / 100%. Use the "
        "More menu to export all rows as a ZIP.",
    ),
]


class GuidedTourDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Bank Form Automation — guided tour")
        self.setMinimumWidth(560)
        self.setModal(True)
        self.index = 0

        self.heading = QLabel()
        self.heading.setStyleSheet("font-size:18px;font-weight:700;color:#17324D;")
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setMinimumHeight(110)
        self.progress = QLabel()
        self.progress.setStyleSheet("color:#666;")

        self.back_button = QPushButton("Back")
        self.next_button = QPushButton("Next")
        self.finish_button = QPushButton("Finish")
        self.back_button.clicked.connect(self.go_back)
        self.next_button.clicked.connect(self.go_next)
        self.finish_button.clicked.connect(self.accept)

        buttons = QHBoxLayout()
        buttons.addWidget(self.back_button)
        buttons.addStretch(1)
        buttons.addWidget(self.next_button)
        buttons.addWidget(self.finish_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.heading)
        layout.addWidget(self.body)
        layout.addWidget(self.progress)
        layout.addLayout(buttons)
        self._render()

    def _render(self) -> None:
        title, body = TOUR_STEPS[self.index]
        self.heading.setText(title)
        self.body.setText(body)
        self.progress.setText(f"Step {self.index + 1} of {len(TOUR_STEPS)}")
        self.back_button.setEnabled(self.index > 0)
        last = self.index == len(TOUR_STEPS) - 1
        self.next_button.setVisible(not last)
        self.finish_button.setVisible(last)

    def go_back(self) -> None:
        self.index = max(0, self.index - 1)
        self._render()

    def go_next(self) -> None:
        self.index = min(len(TOUR_STEPS) - 1, self.index + 1)
        self._render()


def show_guided_tour(parent=None) -> None:
    GuidedTourDialog(parent).exec()
