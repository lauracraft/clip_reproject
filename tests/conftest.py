"""Изолированное окружение QGIS для модульных тестов вне QGIS."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock

import pytest


def mock_module(name, attributes):
    """Создаёт минимальный модуль с явно перечисленными объектами."""
    module = ModuleType(name)
    for attribute in attributes:
        setattr(module, attribute, MagicMock(name=attribute))
    sys.modules[name] = module
    return module


# Не требуем установки QGIS и Qt на GitHub Actions.
qgis = mock_module("qgis", [])
qgis.core = mock_module(
    "qgis.core",
    [
        "Qgis",
        "QgsCoordinateReferenceSystem",
        "QgsExpression",
        "QgsFeatureRequest",
        "QgsMessageLog",
        "QgsProcessingFeedback",
        "QgsProcessingMultiStepFeedback",
        "QgsProject",
        "QgsVectorLayer",
        "QgsWkbTypes",
    ],
)
qgis.core.QgsWkbTypes.PolygonGeometry = 2
qgis.processing = mock_module("qgis.processing", ["run"])
sys.modules["processing"] = qgis.processing
qgis.gui = mock_module("qgis.gui", ["QgsFileWidget"])
qgis.PyQt = mock_module("qgis.PyQt", [])
qgis.PyQt.QtCore = mock_module("qgis.PyQt.QtCore", ["Qt", "QTimer"])
qgis.PyQt.QtGui = mock_module("qgis.PyQt.QtGui", ["QIcon", "QIntValidator"])
qgis.PyQt.QtWidgets = mock_module(
    "qgis.PyQt.QtWidgets", ["QAction", "QMessageBox", "QProgressDialog", "QDialogButtonBox"]
)
qgis.PyQt.uic = mock_module("qgis.PyQt.uic", ["loadUiType"])


class MockDialog:
    """Минимальный базовый класс вместо QDialog."""

    def __init__(self, parent=None):
        self.parent = parent

    def accept(self):
        self.accepted = True

    def reject(self):
        self.rejected = True


class MockForm:
    """Имитирует поля формы, загружаемой из UI."""

    def setupUi(self, dialog):
        for name in (
            "osm_path",
            "adm_shp",
            "result_path",
            "field_name",
            "attr_value",
            "epsg_code",
            "show_results",
            "buttonBox",
            "status_label",
        ):
            setattr(dialog, name, MagicMock(name=name))


qgis.PyQt.QtWidgets.QDialog = MockDialog
qgis.PyQt.uic.loadUiType.return_value = (MockForm, object)

# Репозиторий плоский: clip_reproject.py и __init__.py находятся рядом.
# Регистрируем пакет, чтобы относительные импорты работали как после установки ZIP.
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "clip_reproject", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
)
package = importlib.util.module_from_spec(spec)
sys.modules["clip_reproject"] = package
spec.loader.exec_module(package)


@pytest.fixture
def params(tmp_path):
    """Временные пути и корректные параметры формы."""
    source = tmp_path / "osm"
    source.mkdir()
    (source / "roads.shp").touch()
    admin = tmp_path / "admin.shp"
    admin.touch()
    return SimpleNamespace(
        osm_dir=str(source),
        admin_path=str(admin),
        field_name="ref",
        attr_value="TEST",
        epsg="20914",
        result_dir=str(tmp_path / "out"),
        show_results=True,
    )


@pytest.fixture
def spatial_mocks(monkeypatch):
    """Настраивает слои, CRS и выбранный полигон."""
    core = qgis.core
    crs = MagicMock(name="input_crs")
    crs.isValid.return_value = True
    target = MagicMock(name="target_crs")
    target.isValid.return_value = True
    admin = MagicMock(name="admin")
    admin.isValid.return_value = True
    admin.geometryType.return_value = 2
    admin.crs.return_value = crs
    field = MagicMock()
    field.name.return_value = "ref"
    admin.fields.return_value = [field]
    admin.selectedFeatureCount.return_value = 1
    admin.selectedFeatureIds.return_value = [1]
    boundary = admin.materialize.return_value
    boundary.isValid.return_value = True
    boundary.featureCount.return_value = 1
    source = MagicMock(name="source")
    source.isValid.return_value = True
    source.crs.return_value = crs
    vector = MagicMock(side_effect=[admin, source])
    monkeypatch.setattr(core, "QgsVectorLayer", vector)
    monkeypatch.setattr(core, "QgsCoordinateReferenceSystem", MagicMock())
    core.QgsCoordinateReferenceSystem.fromEpsgId.return_value = target
    monkeypatch.setattr(core, "QgsExpression", MagicMock())
    core.QgsExpression.createFieldEqualityExpression.return_value = "\"ref\" = 'TEST'"
    monkeypatch.setattr(core, "QgsFeatureRequest", MagicMock())
    return SimpleNamespace(
        admin=admin, source=source, target=target, boundary=boundary, vector=vector, crs=crs
    )
