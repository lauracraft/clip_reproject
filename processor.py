"""Независимая от интерфейса геообработка."""

from dataclasses import dataclass
from pathlib import Path

from qgis import processing
from qgis.core import QgsProcessingFeedback, QgsProcessingMultiStepFeedback

from .validation import validate_spatial


@dataclass(frozen=True)
class Params:
    """Входные пути, атрибут отбора, целевая CRS и режим отображения."""

    osm_dir: str
    admin_path: str
    field_name: str
    attr_value: str
    epsg: str
    result_dir: str
    show_results: bool = True


class ProcessingCancelled(RuntimeError):
    """Пользователь остановил обработку."""


class Processor:
    """Управляет последовательностью операций геообработки без интерфейса."""

    @staticmethod
    def process(params, feedback=None):
        """Обрезает входные SHP и перепроецирует их в целевую CRS.

        Args:
            params: Параметры обработки Params.
            feedback: Объект QgsProcessingFeedback или None.

        Returns:
            Список путей к перепроецированным SHP.

        Raises:
            ValueError: Некорректные параметры или пространственные данные.
            ProcessingCancelled: Пользователь отменил обработку.
            RuntimeError: Ошибка алгоритма геообработки.
        """
        if feedback is None:
            feedback = QgsProcessingFeedback()
        boundary, target_crs, sources = validate_spatial(params, create_output=True)
        steps = QgsProcessingMultiStepFeedback(2 * len(sources), feedback)
        outputs = []
        for index, source in enumerate(sources):
            if feedback.isCanceled():
                raise ProcessingCancelled("Обработка отменена.")
            clipped = str(Path(params.result_dir) / f"clipped_{source.stem}.shp")
            projected = str(Path(params.result_dir) / f"reprojected_{source.stem}.shp")
            try:
                steps.setCurrentStep(2 * index)
                steps.pushInfo(f"Обрезка: {source.name}")
                processing.run(
                    "native:clip",
                    {"INPUT": str(source), "OVERLAY": boundary, "OUTPUT": clipped},
                    feedback=steps,
                )
                if feedback.isCanceled():
                    raise ProcessingCancelled("Обработка отменена.")
                steps.setProgress(100)
                steps.setCurrentStep(2 * index + 1)
                steps.pushInfo(f"Перепроецирование: {source.name}")
                result = processing.run(
                    "native:reprojectlayer",
                    {"INPUT": clipped, "TARGET_CRS": target_crs, "OUTPUT": projected},
                    feedback=steps,
                )
                if feedback.isCanceled():
                    raise ProcessingCancelled("Обработка отменена.")
                steps.setProgress(100)
            except ProcessingCancelled:
                raise
            except Exception as exc:
                if feedback.isCanceled():
                    raise ProcessingCancelled("Обработка отменена.") from exc
                raise RuntimeError(f"Ошибка геообработки слоя {source.name}.") from exc
            outputs.append(str(result["OUTPUT"]))
        feedback.setProgress(100)
        return outputs
