"""Интерфейс и предварительная проверка всех параметров."""

import traceback
from pathlib import Path

from qgis.core import Qgis, QgsMessageLog
from qgis.gui import QgsFileWidget
from qgis.PyQt import QtWidgets, uic
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIntValidator

from .processor import Params
from .validation import validate_spatial

FORM_CLASS, _ = uic.loadUiType(str(Path(__file__).with_name("clip_reproject_dialog_base.ui")))


class ClipReprojectDialog(QtWidgets.QDialog, FORM_CLASS):
    """Диалог ввода параметров с предварительной валидацией."""

    def __init__(self, parent=None):
        """Настраивает поля, валидатор и сигналы формы."""
        super().__init__(parent)
        self.setupUi(self)
        self.epsg_code.setValidator(QIntValidator(1, 2147483647, self))
        self.osm_path.setStorageMode(QgsFileWidget.GetDirectory)
        self.result_path.setStorageMode(QgsFileWidget.GetDirectory)
        self.adm_shp.setStorageMode(QgsFileWidget.GetFile)
        self.adm_shp.setFilter("Shapefile (*.shp)")
        self.ok_button = self.buttonBox.button(QtWidgets.QDialogButtonBox.Ok)
        self.ok_button.setEnabled(False)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(350)
        self.timer.timeout.connect(self.check_inputs)
        for widget in (self.osm_path, self.adm_shp, self.result_path):
            widget.fileChanged.connect(self.schedule_check)
        for widget in (self.field_name, self.attr_value, self.epsg_code):
            widget.textChanged.connect(self.schedule_check)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        self.check_inputs()

    def parameters(self):
        """Считывает форму и удаляет внешние пробелы.

        Returns:
            Объект Params с текущими значениями полей.
        """
        return Params(
            self.osm_path.filePath().strip(),
            self.adm_shp.filePath().strip(),
            self.field_name.text().strip(),
            self.attr_value.text().strip(),
            self.epsg_code.text().strip(),
            self.result_path.filePath().strip(),
            self.show_results.isChecked(),
        )

    def schedule_check(self, *_):
        """Блокирует запуск и планирует проверку после изменения формы."""
        self.ok_button.setEnabled(False)
        self.status_label.setText("Проверка входных данных…")
        self.status_label.setStyleSheet("")
        self.timer.start()

    def check_inputs(self):
        """Проверяет поля, отображает статус и управляет кнопкой OK.

        Returns:
            True, если параметры корректны; иначе False.
        """
        try:
            validate_spatial(self.parameters())
        except ValueError as exc:
            self.status_label.setText(str(exc))
            self.status_label.setStyleSheet("color: #b54835;")
            self.ok_button.setEnabled(False)
            return False
        except Exception:
            QgsMessageLog.logMessage(traceback.format_exc(), "Clip Reproject", Qgis.Critical)
            self.status_label.setText("Ошибка проверки. Подробности в журнале Clip Reproject.")
            self.status_label.setStyleSheet("color: #b54835;")
            self.ok_button.setEnabled(False)
            return False
        self.status_label.setText("Все параметры корректны. Можно запускать обработку.")
        self.status_label.setStyleSheet("color: #25834b;")
        self.ok_button.setEnabled(True)
        return True

    def accept(self):
        """Повторно проверяет форму перед подтверждением диалога."""
        self.timer.stop()
        if not self.check_inputs():
            QtWidgets.QMessageBox.warning(self, "Ошибка ввода", self.status_label.text())
            return
        super().accept()
