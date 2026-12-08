"""Подключение плагина, запуск и обратная связь с пользователем."""

import traceback
from pathlib import Path

from qgis.core import Qgis, QgsMessageLog, QgsProcessingFeedback, QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox, QProgressDialog

from .clip_reproject_dialog import ClipReprojectDialog
from .processor import ProcessingCancelled, Processor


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
        parent = self.iface.mainWindow()
        progress = None
        message = None
        try:
            dialog = ClipReprojectDialog(parent)
            if not dialog.exec_():
                return
            params = dialog.parameters()
            feedback = QgsProcessingFeedback()
            progress = QProgressDialog("Обрезка и перепроецирование…", "Отмена", 0, 100, parent)
            progress.setWindowTitle("Clip Reproject — обработка")
            progress.setWindowModality(Qt.WindowModal)
            progress.setMinimumDuration(0)
            progress.setAutoClose(False)
            progress.setAutoReset(False)
            feedback.progressChanged.connect(
                lambda value, widget=progress: widget.setValue(int(value))
            )
            progress.canceled.connect(feedback.cancel)
            progress.setValue(0)
            progress.show()
            outputs = Processor.process(params, feedback)
            progress.close()
            progress = None
            added = 0
            failed = []
            if params.show_results:
                for path in outputs:
                    layer = QgsVectorLayer(path, Path(path).stem, "ogr")
                    if layer.isValid():
                        QgsProject.instance().addMapLayer(layer)
                        added += 1
                    else:
                        failed.append(Path(path).name)
            QgsMessageLog.logMessage(
                f"Готово: {len(outputs)} слоёв. Добавлено на карту: {added}.", "Clip Reproject"
            )
            details = f"Обработано слоёв: {len(outputs)}.\nПапка: {params.result_dir}"
            if params.show_results:
                details += f"\nДобавлено на карту: {added}"
            if failed:
                QgsMessageLog.logMessage(
                    "Не удалось добавить слои: " + ", ".join(failed), "Clip Reproject", Qgis.Warning
                )
                message = (QMessageBox.warning, "Обработка завершена с предупреждением", details)
            else:
                message = (QMessageBox.information, "Обработка завершена", details)
        except ProcessingCancelled:
            QgsMessageLog.logMessage("Обработка отменена пользователем.", "Clip Reproject")
            message = (
                QMessageBox.information,
                "Отмена",
                "Обработка отменена. Возможны частичные файлы.",
            )
        except Exception as exc:
            QgsMessageLog.logMessage(traceback.format_exc(), "Clip Reproject", Qgis.Critical)
            text = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "Сбой обработки."
            message = (
                QMessageBox.critical,
                "Ошибка",
                f"{text}\nПодробности: журнал Clip Reproject.",
            )
        finally:
            if progress is not None:
                progress.close()
        if message is not None:
            show, title, text = message
            show(parent, title, text)
