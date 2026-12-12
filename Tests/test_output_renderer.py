from pathlib import Path
from types import SimpleNamespace

import pytest

from addin_import import import_addin_module


renderer = import_addin_module("commands.postProcessor.output_renderer")
plan_module = import_addin_module("commands.postProcessor.output_plan")
PlannedBody = plan_module.PlannedBody
ResultFilePlan = plan_module.ResultFilePlan


class FakeOperation:
    def __init__(self, name):
        self.name = name
        self.ctx = SimpleNamespace()

    def write_header_start(self, output):
        output.write(f"HEADER {self.name}\n")

    def write_tool_comment(self, output):
        output.write(f"TOOL {self.name}\n")

    def write_header_end(self, output):
        output.write("HEADER END\n")

    def write_body(self, output):
        output.write(
            f"BODY {self.name} rotation={self.ctx.rotationAngle} "
            f"final={self.ctx.isLastOp}\n"
        )

    def write_tail(self, output):
        output.write(f"TAIL {self.name}\n")


def test_renderer_writes_one_complete_file_from_the_plan(tmp_path):
    first = FakeOperation("first")
    second = FakeOperation("second")
    path = tmp_path / "nested" / "job.nc"
    plan = ResultFilePlan(
        (0,),
        (),
        (first, second),
        path,
        first,
        (first, second),
        (
            PlannedBody(first, None, True, False),
            PlannedBody(second, 45, False, True),
        ),
        first,
    )

    written = renderer.render_output_files((plan,), overwrite_files=False)

    assert written == (path,)
    assert path.read_text() == (
        "HEADER first\n"
        "TOOL first\n"
        "TOOL second\n"
        "HEADER END\n"
        "BODY first rotation=None final=False\n"
        "BODY second rotation=45 final=True\n"
        "TAIL first\n"
    )


def test_renderer_carries_a_angle_and_setup_angle_to_later_operations(tmp_path):
    class PatternOperation(FakeOperation):
        def write_body(self, output):
            self.ctx.aAngle = 334.286

    first = PatternOperation("first")
    second = FakeOperation("second")
    plan = ResultFilePlan(
        (0,),
        (),
        (first, second),
        tmp_path / "job.nc",
        bodies=(
            PlannedBody(first, 55.714, False, False, 55.714),
            PlannedBody(second, None, False, True, 55.714),
        ),
    )

    renderer.render_output_files((plan,), overwrite_files=False)

    assert (second.ctx.aAngle, second.ctx.setupAngle) == (334.286, 55.714)


def test_renderer_starts_each_file_with_a_at_the_setup_angle(tmp_path):
    class PatternOperation(FakeOperation):
        def write_body(self, output):
            self.ctx.aAngle = 334.286

    first = PatternOperation("first")
    second = FakeOperation("second")
    plans = (
        ResultFilePlan(
            (0,), (), (first,), tmp_path / "one.nc",
            bodies=(PlannedBody(first, 45, False, True, 45),),
        ),
        ResultFilePlan(
            (1,), (), (second,), tmp_path / "two.nc",
            bodies=(PlannedBody(second, 45, False, True, 45),),
        ),
    )

    renderer.render_output_files(plans, overwrite_files=False)

    assert (second.ctx.aAngle, second.ctx.setupAngle) == (0.0, 45)


def test_renderer_refuses_to_overwrite_before_writing(tmp_path):
    path = tmp_path / "job.nc"
    path.write_text("existing")
    plan = ResultFilePlan((0,), (), (), path=path)

    with pytest.raises(FileExistsError):
        renderer.render_output_files((plan,), overwrite_files=False)

    assert path.read_text() == "existing"


def test_renderer_asks_about_collision_and_continues_after_decline(tmp_path):
    existing_path = tmp_path / "existing.nc"
    existing_path.write_text("existing")
    new_path = tmp_path / "new.nc"
    plans = (
        ResultFilePlan((0,), (), (), path=existing_path),
        ResultFilePlan((1,), (), (), path=new_path),
    )
    prompted = []

    written = renderer.render_output_files(
        plans,
        overwrite_files=False,
        confirm_overwrite=lambda path: prompted.append(path) or False,
    )

    assert prompted == [existing_path]
    assert written == (new_path,)
    assert existing_path.read_text() == "existing"
    assert new_path.read_text() == ""


def test_renderer_overwrites_collision_after_confirmation(tmp_path):
    path = tmp_path / "job.nc"
    path.write_text("existing")
    plan = ResultFilePlan((0,), (), (), path=path)

    written = renderer.render_output_files(
        (plan,),
        overwrite_files=False,
        confirm_overwrite=lambda _path: True,
    )

    assert written == (path,)
    assert path.read_text() == ""
