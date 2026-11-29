"""Подключение плагина и запуск обработки."""

from pathlib import Path

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox

from .clip_reproject_dialog import ClipReprojectDialog
from .processor import Params, Processor


class ClipReproject:
    def __init__(self, iface):
        self.iface = iface
        self.menu = "&Clip Reproject"

    def initGui(self):
        icon = QIcon(str(Path(__file__).with_name("icon.png")))
        self.action = QAction(icon, "Clip Reproject", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(self.menu, self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        self.iface.removePluginMenu(self.menu, self.action)
        self.iface.removeToolBarIcon(self.action)

    def run(self):
        dlg = ClipReprojectDialog(self.iface.mainWindow())
        if not dlg.exec_():
            return
        params = Params(
            dlg.osm_path.filePath(),
            dlg.adm_shp.filePath(),
            dlg.field_name.text(),
            dlg.attr_value.text(),
            dlg.epsg_code.text(),
            dlg.result_path.filePath(),
        )
        try:
            Processor.process(params)
        except Exception as exc:
            QMessageBox.critical(dlg, "Ошибка", str(exc))
        else:
            QMessageBox.information(dlg, "Успех", "Обработка завершена!")
