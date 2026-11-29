"""Проверки параметров, не требующие QGIS."""

from pathlib import Path


def validate(params):
    if not all(str(value).strip() for value in vars(params).values()):
        raise ValueError("Заполните все поля")
    if not Path(params.osm_dir).is_dir():
        raise ValueError("Папка OSM не существует")
    if not list(Path(params.osm_dir).glob("*.shp")):
        raise ValueError("В папке OSM нет файлов .shp")
    if not Path(params.admin_path).is_file():
        raise ValueError("Файл границы не существует")
    if not Path(params.result_dir).is_dir():
        raise ValueError("Папка результатов не существует")
    if not params.epsg.isascii() or not params.epsg.isdecimal() or int(params.epsg) <= 0:
        raise ValueError("Введите положительный числовой код EPSG")
    if Path(params.osm_dir).resolve() == Path(params.result_dir).resolve():
        raise ValueError("Выберите отдельную папку результатов")
