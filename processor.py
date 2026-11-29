"""Геообработка без зависимости от диалога."""

from dataclasses import dataclass
from pathlib import Path

from qgis import processing
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsExpression,
    QgsFeatureRequest,
    QgsProcessingFeedback,
    QgsVectorLayer,
)


from .validation import validate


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
    def process(params, feedback=None):
        feedback = feedback or QgsProcessingFeedback()
        validate(params)
        crs = QgsCoordinateReferenceSystem(f"EPSG:{params.epsg}")
        if not crs.isValid():
            raise ValueError("Неизвестный код EPSG")
        admin = QgsVectorLayer(params.admin_path, "admin_boundary", "ogr")
        if not admin.isValid():
            raise ValueError("Не удалось загрузить границу")
        if admin.fields().indexFromName(params.field_name) < 0:
            raise ValueError("Поле не найдено")
        expression = QgsExpression.createFieldEqualityExpression(
            params.field_name, params.attr_value
        )
        admin.selectByExpression(expression)
        if not admin.selectedFeatureCount():
            raise ValueError("Объект не найден")
        boundary = admin.materialize(QgsFeatureRequest().setFilterFids(admin.selectedFeatureIds()))
        outputs = []
        sources = sorted(Path(params.osm_dir).glob("*.shp"))
        for index, source in enumerate(sources):
            if feedback.isCanceled():
                raise RuntimeError("Обработка отменена")
            feedback.pushInfo(f"Обработка {source.name}")
            clipped = str(Path(params.result_dir) / f"clipped_{source.name}")
            projected = str(Path(params.result_dir) / f"reprojected_{source.name}")
            try:
                processing.run(
                    "native:clip",
                    {"INPUT": str(source), "OVERLAY": boundary, "OUTPUT": clipped},
                    feedback=feedback,
                )
                if feedback.isCanceled():
                    raise RuntimeError("Обработка отменена")
                processing.run(
                    "native:reprojectlayer",
                    {"INPUT": clipped, "TARGET_CRS": crs, "OUTPUT": projected},
                    feedback=feedback,
                )
                if feedback.isCanceled():
                    raise RuntimeError("Обработка отменена")
            except Exception as exc:
                raise RuntimeError(f"Ошибка обработки {source.name}: {exc}") from exc
            feedback.setProgress(100 * (index + 1) / len(sources))
            outputs.append(projected)
        return outputs
