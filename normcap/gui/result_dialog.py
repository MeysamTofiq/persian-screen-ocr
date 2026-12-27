"""Review captured text and tables before searching or exporting."""

import csv
import io
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from normcap.detection.ocr.models import OcrTable
from normcap.gui import emerald
from normcap.gui.localization import _
from normcap.office import (
    google_search_url,
    is_rtl,
    normalize_persian,
    save_excel,
    save_word,
    table_from_words,
)


class ResultDialog(QtWidgets.QDialog):
    CAPTURE_AGAIN = 2
    on_import_pdf = QtCore.Signal()

    def __init__(
        self,
        text: str,
        words: list[dict] | None = None,
        *,
        table: OcrTable | None = None,
        persian: bool = False,
        source_image: QtGui.QImage | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("capture_result")
        self.setWindowTitle(_("Capture result — NormCap"))
        self.resize(1000, 680)
        emerald.apply(self)
        if persian:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
        self.last_file: Path | None = None
        text = normalize_persian(text) if persian else text
        rtl = is_rtl(text)

        # QTextEdit honors per-block direction and visual alignment, including
        # paragraphs that start with an English product name.
        self.editor = QtWidgets.QTextEdit()
        self.editor.setObjectName("result_text")
        self.editor.setAcceptRichText(False)
        self.editor.setFont(QtGui.QFont("Vazirmatn", 13))
        self.editor.setPlainText(text)
        self._align_paragraphs()

        self.table = QtWidgets.QTableWidget()
        self.table.setObjectName("result_table")
        self.table.setAlternatingRowColors(True)
        self.table.setFont(QtGui.QFont("Vazirmatn", 12))
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.horizontalHeader().setMinimumSectionSize(110)
        self.table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Interactive
        )
        self.table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.ContiguousSelection
        )
        self.rtl_checkbox = QtWidgets.QCheckBox(_("Right-to-left table"))
        self.rtl_checkbox.setChecked(rtl)
        self.rtl_checkbox.toggled.connect(self._set_table_direction)
        self._set_table_direction(rtl)
        rows = (
            table.rows(rtl=rtl)
            if table is not None
            else table_from_words(words or [], rtl=rtl)
        )
        self._fill_table(rows or [[line] for line in text.splitlines()] or [[""]])
        if table is not None:
            self._mark_uncertain(table, rtl=rtl)

        table_page = self._create_table_page()
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self.editor, _("Text"))
        self.tabs.addTab(table_page, _("Table / Excel"))
        if source_image is not None:
            preview = QtWidgets.QLabel()
            preview.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            preview.setPixmap(QtGui.QPixmap.fromImage(source_image))
            scroll = QtWidgets.QScrollArea()
            scroll.setWidget(preview)
            scroll.setWidgetResizable(True)
            self.tabs.addTab(scroll, _("Source image"))
        self._create_layout()

    def _mark_uncertain(self, table: OcrTable, *, rtl: bool) -> None:
        for cell in table.cells:
            column = (
                table.column_count - cell.column - cell.column_span
                if rtl
                else cell.column
            )
            item = self.table.item(cell.row, column)
            if item and cell.confidence < 70:  # noqa: PLR2004
                item.setBackground(QtGui.QColor("#ffe59b"))
                item.setToolTip(_("Check this value against the source image."))

    def _align_paragraphs(self) -> None:
        # Leave ordinary blocks on Qt's automatic direction so that editing,
        # undo and pasting don't insert any formatting into the undo history.
        document = self.editor.document()
        block = document.begin()
        rtl = QtCore.Qt.LayoutDirection.RightToLeft
        while block.isValid():
            if block.textDirection() != rtl and is_rtl(block.text()):
                fmt = block.blockFormat()
                fmt.setLayoutDirection(rtl)
                QtGui.QTextCursor(block).setBlockFormat(fmt)
            block = block.next()
        document.clearUndoRedoStacks()

    def _create_layout(self) -> None:
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)
        heading = QtWidgets.QLabel("Persian Screen OCR")
        heading.setObjectName("review_heading")
        import_pdf_button = QtWidgets.QPushButton(_("Add PDF file…"))
        import_pdf_button.setObjectName("import_pdf")
        import_pdf_button.setAutoDefault(False)
        import_pdf_button.setToolTip(_("Convert all PDF pages to an Excel workbook"))
        import_pdf_button.clicked.connect(self.on_import_pdf.emit)
        header = QtWidgets.QHBoxLayout()
        header.addWidget(heading)
        header.addStretch()
        header.addWidget(import_pdf_button)
        layout.addLayout(header)
        shell = QtWidgets.QFrame()
        shell.setObjectName("review_shell")
        shell_layout = QtWidgets.QVBoxLayout(shell)
        shell_layout.setContentsMargins(20, 16, 20, 20)
        shell_layout.setSpacing(16)
        shell_layout.addWidget(self.tabs)
        shell_layout.addLayout(self._create_buttons())
        layout.addWidget(shell, 1)
        layout.addLayout(self._create_status())

    def _create_table_page(self) -> QtWidgets.QWidget:
        table_page = QtWidgets.QWidget()
        table_layout = QtWidgets.QVBoxLayout(table_page)
        note = QtWidgets.QLabel(
            _(
                "Table detection is a draft. Check columns, empty cells and numbers "
                "before saving. "
                "Merged cells and wrapped rows may need correction."
            )
        )
        note.setWordWrap(True)
        table_layout.addWidget(note)
        table_tools = QtWidgets.QHBoxLayout()
        table_tools.addWidget(self.rtl_checkbox)
        for label, callback in [
            (_("Reverse columns"), self._reverse_columns),
            (_("Add row"), lambda: self.table.insertRow(self.table.rowCount())),
            (
                _("Add column"),
                lambda: self.table.insertColumn(self.table.columnCount()),
            ),
            (_("Remove row"), lambda: self.table.removeRow(self.table.currentRow())),
            (
                _("Remove column"),
                lambda: self.table.removeColumn(self.table.currentColumn()),
            ),
        ]:
            button = QtWidgets.QPushButton(label)
            button.clicked.connect(callback)
            table_tools.addWidget(button)
        table_layout.addLayout(table_tools)
        table_layout.addWidget(self.table)
        return table_page

    def _create_buttons(self) -> QtWidgets.QHBoxLayout:
        buttons = QtWidgets.QHBoxLayout()
        for name, label, callback in [
            ("copy_result", _("Copy"), self._copy),
            ("search_google", _("Search Google"), self._search),
            ("export_word", _("Save Word (.docx)"), self._save_word),
            ("export_excel", _("Save Excel (.xlsx)"), self._save_excel),
            (
                "capture_again",
                _("Capture again"),
                lambda: self.done(self.CAPTURE_AGAIN),
            ),
            ("close_result", _("Close"), self.accept),
        ]:
            button = QtWidgets.QPushButton(label)
            button.setObjectName(name)
            button.setAutoDefault(False)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        return buttons

    def _create_status(self) -> QtWidgets.QHBoxLayout:
        self.status = QtWidgets.QLabel(
            _(
                "OCR runs locally. Google receives text only when you click "
                "Search Google."
            )
        )
        self.status.setWordWrap(True)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.open_button = QtWidgets.QPushButton(_("Open saved file"))
        self.open_button.setEnabled(False)
        self.open_button.clicked.connect(self._open_saved_file)
        status_layout = QtWidgets.QHBoxLayout()
        status_layout.addWidget(self.status, 1)
        status_layout.addWidget(self.open_button)
        return status_layout

    def _fill_table(self, rows: list[list[str]]) -> None:
        self.table.clearContents()
        self.table.setRowCount(len(rows))
        self.table.setColumnCount(max(map(len, rows), default=1))
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                self.table.setItem(r, c, QtWidgets.QTableWidgetItem(text))
        self.table.resizeColumnsToContents()

    def table_rows(self) -> list[list[str]]:
        return [
            [
                item.text() if (item := self.table.item(r, c)) is not None else ""
                for c in range(self.table.columnCount())
            ]
            for r in range(self.table.rowCount())
        ]

    def _set_table_direction(self, rtl: bool) -> None:
        self.table.setLayoutDirection(
            QtCore.Qt.LayoutDirection.RightToLeft
            if rtl
            else QtCore.Qt.LayoutDirection.LeftToRight
        )

    def _reverse_columns(self) -> None:
        for row in range(self.table.rowCount()):
            items = [
                self.table.takeItem(row, col) for col in range(self.table.columnCount())
            ]
            for col, item in enumerate(reversed(items)):
                if item is not None:
                    self.table.setItem(row, col, item)
        self.table.resizeColumnsToContents()

    def _copy(self) -> None:
        text = self.editor.toPlainText()
        if self.tabs.currentIndex() == 1:
            buffer = io.StringIO()
            csv.writer(buffer, delimiter="\t", lineterminator="\n").writerows(
                self.table_rows()
            )
            text = buffer.getvalue()
        QtWidgets.QApplication.clipboard().setText(text)
        self.status.setText(_("Copied to clipboard."))

    def _search(self) -> None:
        selected = self.editor.textCursor().selectedText().replace("\u2029", "\n")
        text = selected or self.editor.toPlainText()
        if self.tabs.currentIndex() == 1:
            text = " ".join(item.text() for item in self.table.selectedItems())
            text = text or " ".join(cell for row in self.table_rows() for cell in row)
        if not text.strip():
            self.status.setText(_("No text to search."))
            return
        if not QtGui.QDesktopServices.openUrl(QtCore.QUrl(google_search_url(text))):
            self.status.setText(_("Could not open the browser."))

    def _save_word(self) -> None:
        self._save("docx")

    def _save_excel(self) -> None:
        self.tabs.setCurrentIndex(1)
        self._save("xlsx")

    def _save(self, extension: str) -> None:
        file_filter = "Excel (*.xlsx)" if extension == "xlsx" else "Word (*.docx)"
        filename, _filter = QtWidgets.QFileDialog.getSaveFileName(
            self, _("Save result"), f"capture.{extension}", file_filter
        )
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != f".{extension}":
            path = Path(f"{path}.{extension}")
            if (
                path.exists()
                and QtWidgets.QMessageBox.question(
                    self, _("Replace file?"), _("This file already exists. Replace it?")
                )
                != QtWidgets.QMessageBox.StandardButton.Yes
            ):
                return
        try:
            if extension == "xlsx":
                save_excel(path, self.table_rows(), rtl=self.rtl_checkbox.isChecked())
            else:
                save_word(
                    path,
                    self.editor.toPlainText(),
                    rows=self.table_rows() if self.tabs.currentIndex() == 1 else None,
                    rtl=self.rtl_checkbox.isChecked(),
                )
        except (OSError, ValueError, ImportError) as error:
            QtWidgets.QMessageBox.warning(self, _("Could not save file"), str(error))
            return
        self.last_file = path
        self.open_button.setEnabled(True)
        self.status.setText(_("Saved: {path}").format(path=path))

    def _open_saved_file(self) -> None:
        if self.last_file and not QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(str(self.last_file.resolve()))
        ):
            self.status.setText(_("Could not open the saved file."))
