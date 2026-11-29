"""Подключение плагина и запуск обработки."""

from pathlib import Path

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox, QProgressDialog
from qgis.core import Qgis, QgsMessageLog, QgsProcessingFeedback

from .clip_reproject_dialog import ClipReprojectDialog
from .processor import Processor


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
        params = dlg.parameters()
        progress = QProgressDialog("Геообработка…", "Отмена", 0, 100, dlg)
        progress.setMinimumDuration(0)
        feedback = QgsProcessingFeedback()
        feedback.progressChanged.connect(lambda value: progress.setValue(int(value)))
        progress.canceled.connect(feedback.cancel)
        progress.show()
        try:
            outputs = Processor.process(params, feedback)
        except Exception as exc:
            QgsMessageLog.logMessage(str(exc), "Clip Reproject", Qgis.Critical)
            QMessageBox.critical(dlg, "Ошибка", str(exc))
        else:
            QgsMessageLog.logMessage(f"Готово: {len(outputs)} слоёв", "Clip Reproject")
            QMessageBox.information(
                dlg, "Успех", f"Обработано слоёв: {len(outputs)}"
            )
        finally:
            progress.close()
