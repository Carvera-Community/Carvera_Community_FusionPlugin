from pathlib import Path
from types import SimpleNamespace

import pytest

from addin_import import import_addin_module


workflow = import_addin_module("commands.postProcessor.program_workflow")
Constants = import_addin_module(
    "commands.postProcessor.settings.constants"
).Constants


def make_context():
    settings = SimpleNamespace(
        operationsGrouping=Constants.OperationsGroupings.SINGLE_FILE,
        flatFileStructure=False,
        numericName=False,
        clearFolder=False,
        overwriteFiles=True,
    )
    context = SimpleNamespace(
        processingSettings=settings,
        selected=[],
        fileName=None,
        events=[],
        sanitize_filename=lambda name: name,
    )
    context.set_file_extension = lambda value: context.events.append(("extension", value))
    context.set_path = lambda value: context.events.append(("path", value))
    context.set_file_name = lambda value: context.events.append(("name", value))
    return context


def test_render_program_output_prepares_plans_and_renders(tmp_path, monkeypatch):
    context = make_context()
    rendered = []
    monkeypatch.setattr(workflow, "prepare_output_folder", lambda path, clear: True)
    monkeypatch.setattr(workflow, "plan_output_files", lambda *args: ("plan",))
    monkeypatch.setattr(
        workflow,
        "render_output_files",
        lambda plans, overwrite, confirm: rendered.append((plans, overwrite, confirm)),
    )

    workflow.render_program_output(context, tmp_path, "job", ".nc")

    assert context.events == [
        ("extension", ".nc"),
        ("path", tmp_path),
        ("name", "job"),
    ]
    assert rendered == [(('plan',), True, None)]


def test_render_program_output_stops_when_folder_preparation_fails(
    tmp_path,
    monkeypatch,
):
    context = make_context()
    def fail_preparation(_path, _clear):
        raise PermissionError("protected")

    monkeypatch.setattr(workflow, "prepare_output_folder", fail_preparation)

    with pytest.raises(PermissionError, match="protected"):
        workflow.render_program_output(context, tmp_path, "job", ".nc")
    assert context.events == []


def test_single_file_collision_can_stop_before_rendering(tmp_path):
    context = make_context()
    context.processingSettings.overwriteFiles = False
    output = tmp_path / "job.nc"
    output.write_text("existing")
    prompted = []

    should_process = workflow.confirm_single_file_overwrite(
        context,
        tmp_path,
        "job",
        ".nc",
        lambda path: prompted.append(path) or False,
    )

    assert not should_process
    assert prompted == [output]
    assert output.read_text() == "existing"


def test_single_file_preflight_continues_without_collision(tmp_path):
    context = make_context()
    context.processingSettings.overwriteFiles = False

    should_process = workflow.confirm_single_file_overwrite(
        context,
        tmp_path,
        "job",
        ".nc",
        lambda _path: pytest.fail("confirmation should not be requested"),
    )

    assert should_process
