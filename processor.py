"""Геообработка без зависимости от диалога."""

from dataclasses import dataclass
from pathlib import Path

from qgis import processing
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsExpression,
    QgsFeatureRequest,
    QgsVectorLayer,
)


@dataclass(frozen=True)
class Params:
    osm_dir: str
    admin_path: str
    field_name: str
    attr_value: str
    epsg: str
    result_dir: str


class Processor:
    @staticmethod
    def process(params):
        admin = QgsVectorLayer(params.admin_path, "admin_boundary", "ogr")
        if not admin.isValid():
            raise ValueError("Не удалось загрузить границу")
        expression = QgsExpression.createFieldEqualityExpression(
            params.field_name, params.attr_value
        )
        admin.selectByExpression(expression)
        if not admin.selectedFeatureCount():
            raise ValueError("Объект не найден")
        boundary = admin.materialize(QgsFeatureRequest().setFilterFids(admin.selectedFeatureIds()))
        outputs = []
        for source in sorted(Path(params.osm_dir).glob("*.shp")):
            clipped = str(Path(params.result_dir) / f"clipped_{source.name}")
            projected = str(Path(params.result_dir) / f"reprojected_{source.name}")
            processing.run("native:clip", {"INPUT": str(source), "OVERLAY": boundary,
                                          "OUTPUT": clipped})
            processing.run("native:reprojectlayer", {"INPUT": clipped,
                "TARGET_CRS": QgsCoordinateReferenceSystem(f"EPSG:{params.epsg}"),
                "OUTPUT": projected})
            outputs.append(projected)
        return outputs
