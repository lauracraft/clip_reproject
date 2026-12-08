"""Проверки интерфейсной логики и журналирования с моками Qt/QGIS."""

from unittest.mock import MagicMock

import pytest
from clip_reproject.processor import ProcessingCancelled

from clip_reproject import clip_reproject as plugin
from clip_reproject import clip_reproject_dialog as ui


def test_dialog_valid_invalid_and_unexpected(monkeypatch):
    validator = MagicMock(side_effect=[ValueError("пустое поле"), None, RuntimeError("сбой")])
    monkeypatch.setattr(ui, "validate_spatial", validator)
    dialog = ui.ClipReprojectDialog()
    dialog.ok_button.setEnabled.assert_called_with(False)
    dialog.status_label.setText.assert_called_with("пустое поле")
    dialog.schedule_check()
    dialog.timer.start.assert_called_once()
    assert dialog.check_inputs()
    dialog.ok_button.setEnabled.assert_called_with(True)
    assert not dialog.check_inputs()
    dialog.ok_button.setEnabled.assert_called_with(False)
    assert "Traceback" in ui.QgsMessageLog.logMessage.call_args.args[0]


def test_dialog_parameters_and_accept(monkeypatch):
    validator = MagicMock()
    monkeypatch.setattr(ui, "validate_spatial", validator)
    dialog = ui.ClipReprojectDialog()
    dialog.osm_path.filePath.return_value = " input "
    dialog.adm_shp.filePath.return_value = " admin.shp "
    dialog.field_name.text.return_value = " ref "
    dialog.attr_value.text.return_value = " TEST "
    dialog.epsg_code.text.return_value = " 20914 "
    dialog.result_path.filePath.return_value = " output "
    dialog.show_results.isChecked.return_value = False
    params = dialog.parameters()
    assert (params.osm_dir, params.admin_path, params.field_name) == ("input", "admin.shp", "ref")
    assert (params.attr_value, params.epsg, params.result_dir) == ("TEST", "20914", "output")
    assert not params.show_results
    dialog.accept()
    assert dialog.accepted
    validator.side_effect = ValueError("bad input")
    dialog.accepted = False
    dialog.accept()
    assert not dialog.accepted
    ui.QtWidgets.QMessageBox.warning.assert_called()


@pytest.fixture
def plugin_case(monkeypatch, params):
    iface = MagicMock()
    dialog = MagicMock()
    dialog.exec_.return_value = True
    dialog.parameters.return_value = params
    monkeypatch.setattr(plugin, "ClipReprojectDialog", MagicMock(return_value=dialog))
    process = MagicMock(return_value=["out/reprojected_roads.shp"])
    monkeypatch.setattr(plugin.Processor, "process", process)
    monkeypatch.setattr(plugin, "QMessageBox", MagicMock())
    monkeypatch.setattr(plugin, "QgsMessageLog", MagicMock())
    monkeypatch.setattr(plugin, "QgsProject", MagicMock())
    monkeypatch.setattr(plugin, "QgsVectorLayer", MagicMock())
    return plugin.ClipReproject(iface), dialog, process, params


@pytest.mark.parametrize("show_results, valid_layer", [(True, True), (False, True), (True, False)])
def test_plugin_completion(plugin_case, show_results, valid_layer):
    instance, _, process, params = plugin_case
    params.show_results = show_results
    plugin.QgsVectorLayer.return_value.isValid.return_value = valid_layer
    instance.run()
    process.assert_called_once()
    add_layer = plugin.QgsProject.instance.return_value.addMapLayer
    assert add_layer.call_count == int(show_results and valid_layer)
    if show_results and not valid_layer:
        plugin.QMessageBox.warning.assert_called_once()
    else:
        plugin.QMessageBox.information.assert_called_once()


def test_plugin_dismissed(plugin_case):
    instance, dialog, process, _ = plugin_case
    dialog.exec_.return_value = False
    instance.run()
    process.assert_not_called()


@pytest.mark.parametrize("error", [RuntimeError("failure"), TypeError("unexpected")])
def test_plugin_exception_logs_traceback(plugin_case, error):
    instance, _, process, _ = plugin_case
    process.side_effect = error
    instance.run()
    plugin.QMessageBox.critical.assert_called_once()
    log = plugin.QgsMessageLog.logMessage.call_args.args[0]
    assert "Traceback" in log
    assert type(error).__name__ in log
    assert str(error) in log


def test_plugin_cancel(plugin_case):
    instance, _, process, _ = plugin_case
    process.side_effect = ProcessingCancelled("cancelled")
    instance.run()
    plugin.QMessageBox.information.assert_called_once()


def test_plugin_menu_lifecycle(plugin_case):
    instance, _, _, _ = plugin_case
    instance.initGui()
    instance.iface.addPluginToMenu.assert_called_once()
    instance.iface.addToolBarIcon.assert_called_once()
    instance.unload()
    instance.iface.removePluginMenu.assert_called_once()
    instance.iface.removeToolBarIcon.assert_called_once()
