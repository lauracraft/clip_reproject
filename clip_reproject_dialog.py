"""Диалог и проверка пользовательского ввода."""

from pathlib import Path

from qgis.PyQt import QtWidgets, uic
from qgis.PyQt.QtGui import QIntValidator
from qgis.core import QgsCoordinateReferenceSystem
from qgis.gui import QgsFileWidget

from .processor import Params
from .validation import validate

FORM_CLASS, _ = uic.loadUiType(str(Path(__file__).with_name("clip_reproject_dialog_base.ui")))


class ClipReprojectDialog(QtWidgets.QDialog, FORM_CLASS):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.epsg_code.setValidator(QIntValidator(1, 999999, self))
        self.osm_path.setStorageMode(QgsFileWidget.GetDirectory)
        self.result_path.setStorageMode(QgsFileWidget.GetDirectory)
        self.adm_shp.setFilter("Shapefile (*.shp)")

    def parameters(self):
        return Params(
            self.osm_path.filePath().strip(),
            self.adm_shp.filePath().strip(),
            self.field_name.text().strip(),
            self.attr_value.text().strip(),
            self.epsg_code.text().strip(),
            self.result_path.filePath().strip(),
        )

    def accept(self):
        try:
            params = self.parameters()
            validate(params)
            if not QgsCoordinateReferenceSystem(f"EPSG:{params.epsg}").isValid():
                raise ValueError("Неизвестный код EPSG")
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, "Ошибка ввода", str(exc))
            return
        super().accept()
