"""Проверки последовательности геообработки и обработки исключений."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from clip_reproject import processor


@pytest.fixture
def processing_case(monkeypatch, params):
    """Подменяет валидатор и вызовы Processing, не запуская QGIS."""
    sources = [Path(params.osm_dir) / "roads.shp", Path(params.osm_dir) / "landuse.shp"]
    boundary = MagicMock()
    target = MagicMock()
    feedback = MagicMock()
    feedback.isCanceled.return_value = False
    steps = MagicMock()
    validate = MagicMock(return_value=(boundary, target, sources))
    monkeypatch.setattr(processor, "validate_spatial", validate)
    monkeypatch.setattr(processor, "QgsProcessingMultiStepFeedback", MagicMock(return_value=steps))
    monkeypatch.setattr(processor, "QgsProcessingFeedback", MagicMock(return_value=feedback))
    run = MagicMock(side_effect=lambda algorithm, options, **kwargs: {"OUTPUT": options["OUTPUT"]})
    monkeypatch.setattr(processor.processing, "run", run)
    return params, feedback, steps, run, boundary, target, validate


def test_clip_then_reproject(processing_case):
    params, feedback, steps, run, boundary, target, validate = processing_case
    outputs = processor.Processor.process(params, feedback)
    validate.assert_called_once_with(params, create_output=True)
    calls = run.call_args_list
    assert [c.args[0] for c in calls] == ["native:clip", "native:reprojectlayer"] * 2
    assert len(outputs) == 2
    for index, name in enumerate(("roads", "landuse")):
        clip, project = calls[index * 2 : index * 2 + 2]
        assert clip.args[1] == {
            "INPUT": str(Path(params.osm_dir) / f"{name}.shp"),
            "OVERLAY": boundary,
            "OUTPUT": str(Path(params.result_dir) / f"clipped_{name}.shp"),
        }
        assert project.args[1] == {
            "INPUT": clip.args[1]["OUTPUT"],
            "TARGET_CRS": target,
            "OUTPUT": outputs[index],
        }
        assert Path(outputs[index]).name == f"reprojected_{name}.shp"
        assert clip.kwargs["feedback"] is steps
        assert project.kwargs["feedback"] is steps
    assert [c.args[0] for c in steps.setCurrentStep.call_args_list] == [0, 1, 2, 3]
    feedback.setProgress.assert_called_once_with(100)


def test_default_feedback(processing_case):
    params, _, _, run, _, _, _ = processing_case
    assert len(processor.Processor.process(params)) == 2
    assert run.call_count == 4
    processor.QgsProcessingFeedback.assert_called_once_with()


def test_cancel_before_processing(processing_case):
    params, feedback, _, run, _, _, _ = processing_case
    feedback.isCanceled.return_value = True
    with pytest.raises(processor.ProcessingCancelled):
        processor.Processor.process(params, feedback)
    run.assert_not_called()


@pytest.mark.parametrize("checks, calls", [([False, True], 1), ([False, False, True], 2)])
def test_cancel_during_processing(processing_case, checks, calls):
    params, feedback, _, run, _, _, _ = processing_case
    feedback.isCanceled.side_effect = checks
    with pytest.raises(processor.ProcessingCancelled):
        processor.Processor.process(params, feedback)
    assert run.call_count == calls


def test_processing_error_retains_cause(processing_case):
    params, feedback, _, run, _, _, _ = processing_case
    original = OSError("diagnostic")
    run.side_effect = original
    with pytest.raises(RuntimeError, match="roads.shp") as error:
        processor.Processor.process(params, feedback)
    assert error.value.__cause__ is original
    feedback.setProgress.assert_not_called()


def test_processing_error_with_cancellation(processing_case):
    params, feedback, _, run, _, _, _ = processing_case
    feedback.isCanceled.side_effect = [False, True]
    run.side_effect = OSError("cancelled")
    with pytest.raises(processor.ProcessingCancelled):
        processor.Processor.process(params, feedback)


def test_validation_failure_stops_processing(processing_case):
    params, feedback, _, run, _, _, validate = processing_case
    validate.side_effect = ValueError("bad input")
    with pytest.raises(ValueError, match="bad input"):
        processor.Processor.process(params, feedback)
    run.assert_not_called()
