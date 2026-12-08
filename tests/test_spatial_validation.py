"""Проверки всех основных ветвей пространственной валидации."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from clip_reproject import validation


def test_valid_spatial(params, spatial_mocks):
    boundary, target, sources = validation.validate_spatial(params, create_output=True)
    assert boundary is spatial_mocks.boundary
    assert target is spatial_mocks.target
    assert [p.name for p in sources] == ["roads.shp"]
    spatial_mocks.admin.selectByExpression.assert_called_once_with("\"ref\" = 'TEST'")
    assert Path(params.result_dir).is_dir()


@pytest.mark.parametrize(
    "attribute, value, message",
    [
        ("target.isValid", False, "Неизвестный код EPSG"),
        ("admin.isValid", False, "Не удалось открыть слой"),
        ("admin.geometryType", 1, "полигональным"),
        ("admin.fields", [], "отсутствует поле"),
        ("admin.selectedFeatureCount", 0, "объектов: 0"),
        ("admin.selectedFeatureCount", 2, "объектов: 2"),
        ("source.isValid", False, "Не удалось открыть входной слой"),
        ("boundary.isValid", False, "Не удалось подготовить"),
        ("boundary.featureCount", 2, "Не удалось подготовить"),
    ],
)
def test_spatial_errors(params, spatial_mocks, attribute, value, message):
    layer, method = attribute.split(".")
    getattr(getattr(spatial_mocks, layer), method).return_value = value
    with pytest.raises(ValueError, match=message):
        validation.validate_spatial(params)


def test_admin_invalid_crs(params, spatial_mocks):
    spatial_mocks.crs.isValid.return_value = False
    with pytest.raises(ValueError, match="корректная CRS"):
        validation.validate_spatial(params)


@pytest.mark.parametrize("valid", [True, False])
def test_input_crs_mismatch(params, spatial_mocks, valid):
    wrong_crs = MagicMock()
    wrong_crs.isValid.return_value = valid
    spatial_mocks.source.crs.return_value = wrong_crs
    with pytest.raises(ValueError, match="не совпадает"):
        validation.validate_spatial(params)


def test_existing_output(params, spatial_mocks):
    output = Path(params.result_dir)
    output.mkdir()
    (output / "clipped_roads.shp").touch()
    with pytest.raises(ValueError, match="уже существует"):
        validation.validate_spatial(params)


@pytest.mark.parametrize("value", ["", "abc", "12.5", "-1", "0", "9999999999999"])
def test_bad_epsg(params, value):
    params.epsg = value
    with pytest.raises(ValueError):
        validation.validate(params)


@pytest.mark.parametrize(
    "field", ["osm_dir", "admin_path", "field_name", "attr_value", "result_dir"]
)
def test_required_fields(params, field):
    setattr(params, field, " ")
    with pytest.raises(ValueError, match="Укажите"):
        validation.validate(params)


def test_write_error(params, monkeypatch):
    def fail(*args, **kwargs):
        raise PermissionError("test")

    monkeypatch.setattr(validation, "NamedTemporaryFile", fail)
    with pytest.raises(ValueError, match="недоступна для записи"):
        validation.check_output(params.result_dir)
