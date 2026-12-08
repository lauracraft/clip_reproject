"""Проверки параметров и пространственных данных."""

from pathlib import Path
from tempfile import NamedTemporaryFile


def shapefiles(directory):
    """Находит SHP непосредственно в каталоге и сортирует их по имени.

    Args:
        directory: Путь к существующему каталогу.

    Returns:
        Список объектов Path для найденных SHP.
    """
    return sorted(
        p for p in Path(directory).iterdir() if p.is_file() and p.suffix.lower() == ".shp"
    )


def validate(params):
    """Проверяет обязательные параметры и пути без обращения к QGIS.

    Args:
        params: Параметры обработки с путями и значениями формы.

    Raises:
        ValueError: Не заполнено поле или некорректен путь либо код EPSG.
    """
    for value, label in (
        (params.osm_dir, "папку OSM"),
        (params.admin_path, "файл границы"),
        (params.field_name, "название поля"),
        (params.attr_value, "значение атрибута"),
        (params.epsg, "код EPSG"),
        (params.result_dir, "папку результатов"),
    ):
        if not str(value).strip():
            raise ValueError(f"Укажите {label}.")
    source_dir = Path(params.osm_dir)
    if not source_dir.is_dir():
        raise ValueError("Папка OSM не существует.")
    if not shapefiles(source_dir):
        raise ValueError("В папке OSM нет файлов .shp.")
    if not Path(params.admin_path).is_file():
        raise ValueError("Файл границы не существует.")
    epsg = str(params.epsg)
    if not epsg.isascii() or not epsg.isdecimal() or not 1 <= int(epsg) <= 2147483647:
        raise ValueError("Введите положительный целочисленный код EPSG.")
    result_dir = Path(params.result_dir)
    if source_dir.resolve() == result_dir.resolve():
        raise ValueError("Выберите отдельную папку результатов.")
    if result_dir.exists() and not result_dir.is_dir():
        raise ValueError("Путь результатов не является папкой.")


def check_output(directory, create=False):
    """Проверяет возможность записи временного файла.

    Args:
        directory: Путь к выходному каталогу.
        create: Создавать ли отсутствующий каталог.

    Raises:
        ValueError: Каталог нельзя создать или использовать для записи.
    """
    directory = Path(directory)
    try:
        if create:
            directory.mkdir(parents=True, exist_ok=True)
        probe_dir = directory
        while not probe_dir.exists():
            if probe_dir == probe_dir.parent:
                raise OSError("Не найден существующий родительский каталог")
            probe_dir = probe_dir.parent
        if not probe_dir.is_dir():
            raise OSError("Путь не является каталогом")
        with NamedTemporaryFile(prefix=".clip_reproject_", dir=probe_dir) as probe:
            probe.write(b"test")
            probe.flush()
    except OSError as exc:
        raise ValueError("Папка результатов недоступна для записи или создания.") from exc


def validate_spatial(params, create_output=False):
    """Проверяет пространственные данные и подготавливает границу обрезки.

    Args:
        params: Параметры обработки.
        create_output: Создавать ли каталог результата.

    Returns:
        Кортеж из выбранной границы, целевой CRS и списка входных путей.

    Raises:
        ValueError: Некорректные слои, атрибуты, CRS или выходной каталог.
    """
    from qgis.core import (
        QgsCoordinateReferenceSystem,
        QgsExpression,
        QgsFeatureRequest,
        QgsVectorLayer,
        QgsWkbTypes,
    )

    validate(params)
    target_crs = QgsCoordinateReferenceSystem.fromEpsgId(int(params.epsg))
    if not target_crs.isValid():
        raise ValueError("Неизвестный код EPSG.")
    admin = QgsVectorLayer(params.admin_path, "admin_boundary", "ogr")
    if not admin.isValid():
        raise ValueError("Не удалось открыть слой административной границы.")
    if admin.geometryType() != QgsWkbTypes.PolygonGeometry:
        raise ValueError("Административная граница должна быть полигональным слоем.")
    if not admin.crs().isValid():
        raise ValueError("У административной границы не задана корректная CRS.")
    if params.field_name not in [field.name() for field in admin.fields()]:
        raise ValueError(f"В слое границы отсутствует поле «{params.field_name}».")
    expression = QgsExpression.createFieldEqualityExpression(params.field_name, params.attr_value)
    admin.selectByExpression(expression)
    count = admin.selectedFeatureCount()
    if count != 1:
        raise ValueError(f"По атрибуту найдено объектов: {count}. Требуется ровно один.")
    files = shapefiles(params.osm_dir)
    output = Path(params.result_dir)
    for source in files:
        layer = QgsVectorLayer(str(source), source.stem, "ogr")
        if not layer.isValid():
            raise ValueError(f"Не удалось открыть входной слой: {source.name}.")
        if not layer.crs().isValid() or layer.crs() != admin.crs():
            raise ValueError(f"CRS слоя {source.name} не совпадает с CRS границы.")
        for prefix in ("clipped_", "reprojected_"):
            target = output / f"{prefix}{source.stem}.shp"
            if target.exists():
                raise ValueError(f"Файл {target.name} уже существует. Выберите новую папку.")
            if target.resolve() == Path(params.admin_path).resolve():
                raise ValueError("Путь результата совпадает с исходной границей.")
    check_output(output, create=create_output)
    boundary = admin.materialize(QgsFeatureRequest().setFilterFids(admin.selectedFeatureIds()))
    if not boundary.isValid() or boundary.featureCount() != 1:
        raise ValueError("Не удалось подготовить выбранную административную границу.")
    return boundary, target_crs, files
