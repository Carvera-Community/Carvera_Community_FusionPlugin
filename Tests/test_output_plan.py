from pathlib import Path
from types import SimpleNamespace

import pytest

from addin_import import import_addin_module


module = import_addin_module("commands.postProcessor.output_plan")
Constants = import_addin_module("commands.postProcessor.settings.constants").Constants


def operation(has_body=True):
    return SimpleNamespace(has_body=has_body, ctx=SimpleNamespace(isLastOp=False))


def setup(*operations):
    return SimpleNamespace(ctx=SimpleNamespace(operations=list(operations)))


def test_single_file_plan_contains_all_body_operations_in_order():
    first, ignored, last = operation(), operation(False), operation()
    setups = [setup(first, ignored), setup(last)]

    plans = module.plan_result_files(setups, Constants.OperationsGroupings.SINGLE_FILE)
    module.assign_final_operations(setups, plans)

    assert len(plans) == 1
    assert plans[0].operations == (first, last)
    assert [first.ctx.isLastOp, ignored.ctx.isLastOp, last.ctx.isLastOp] == [False, False, True]


def test_setup_and_split_plans_express_result_file_membership():
    first, second, third = operation(), operation(), operation()
    setups = [setup(first, second), setup(third)]

    per_setup = module.plan_result_files(setups, Constants.OperationsGroupings.SETUP)
    split = module.plan_result_files(setups, Constants.OperationsGroupings.PER_OPERATION)

    assert [plan.operations for plan in per_setup] == [(first, second), (third,)]
    assert [plan.operations for plan in split] == [(first,), (second,), (third,)]


def test_setup_and_tool_membership_groups_only_consecutive_equal_tools():
    first = FullOperation("first", 1)
    second = FullOperation("second", 1)
    third = FullOperation("third", 2)
    fourth = FullOperation("fourth", 1)
    setups = [FullSetup(0, "Top", Path("output"), [first, second, third, fourth])]

    plans = module.plan_result_files(
        setups,
        Constants.OperationsGroupings.SETUP_AND_TOOL,
    )

    assert [plan.operations for plan in plans] == [
        (first, second),
        (third,),
        (fourth,),
    ]


class FullOperation:
    def __init__(self, name, tool_id, *, header=True, tail=True):
        self.name = name
        self.tool_id = tool_id
        self.has_body = True
        self.has_header = header
        self.has_tail = tail
        self.ctx = SimpleNamespace(isLastOp=False)


class FullOperations:
    def __init__(self, path, operations):
        self._items = operations
        self.ctx = SimpleNamespace(
            path=path,
            file_extension=".nc",
            operation_with_tail=next((item for item in operations if item.has_tail), None),
        )

    def __iter__(self):
        return iter(self._items)

    def __len__(self):
        return len(self._items)


class FullSetup:
    def __init__(self, index, name, path, operations, angle=0):
        self.index = index
        self.name = name
        self.ctx = SimpleNamespace(operations=FullOperations(path, operations))
        self.angle = angle

    def rotation_relative_to_degrees(self, other):
        return self.angle


def full_settings(grouping, **overrides):
    values = {
        "operationsGrouping": grouping,
        "numericName": False,
        "fileSequence": False,
        "fileSequenceDigits": 3,
        "rotateAAxis": False,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_complete_single_file_plan_selects_sources_and_rotation(tmp_path):
    first = FullOperation("rough", 1)
    second = FullOperation("finish", 2)
    setups = [
        FullSetup(0, "Top", tmp_path, [first]),
        FullSetup(1, "Side", tmp_path, [second], angle=45),
    ]
    context = SimpleNamespace(selected=setups, file_name="job")

    plans = module.plan_output_files(
        context,
        full_settings(Constants.OperationsGroupings.SINGLE_FILE, rotateAAxis=True),
        lambda name: name,
    )

    assert len(plans) == 1
    assert plans[0].path == tmp_path / "job.nc"
    assert plans[0].header_source is first
    assert plans[0].tail_source is first
    assert [body.rotation_angle for body in plans[0].bodies] == [None, 45]
    assert [body.is_final for body in plans[0].bodies] == [False, True]


def test_complete_numeric_per_operation_plan_advances_across_setups(tmp_path):
    setups = [
        FullSetup(0, "Top", tmp_path, [FullOperation("one", 1)]),
        FullSetup(1, "Side", tmp_path, [FullOperation("two", 2)]),
    ]
    context = SimpleNamespace(selected=setups, file_name="009")

    plans = module.plan_output_files(
        context,
        full_settings(
            Constants.OperationsGroupings.PER_OPERATION,
            numericName=True,
        ),
        lambda name: name,
    )

    assert [plan.path.name for plan in plans] == ["009.nc", "010.nc"]
    assert all(plan.bodies[0].is_final for plan in plans)


def test_complete_setup_and_tool_plan_groups_consecutive_tools(tmp_path):
    operations = [
        FullOperation("first", 1),
        FullOperation("second", 1),
        FullOperation("third", 2),
        FullOperation("fourth", 1),
    ]
    for index, operation in enumerate(operations):
        operation.index = index
    context = SimpleNamespace(
        selected=[FullSetup(0, "Top", tmp_path, operations)],
        file_name="job",
    )

    plans = module.plan_output_files(
        context,
        full_settings(Constants.OperationsGroupings.SETUP_AND_TOOL),
        lambda name: name,
    )

    assert [plan.path.name for plan in plans] == [
        "Top_T1.nc",
        "Top_T2.nc",
        "Top_T1_2.nc",
    ]
    assert [tuple(body.operation for body in plan.bodies) for plan in plans] == [
        (operations[0], operations[1]),
        (operations[2],),
        (operations[3],),
    ]
    assert [tuple(body.is_final for body in plan.bodies) for plan in plans] == [
        (False, True),
        (True,),
        (True,),
    ]


def test_duplicate_operation_paths_are_rejected_before_rendering(tmp_path):
    setup = FullSetup(
        0,
        "Top",
        tmp_path,
        [FullOperation("duplicate", 1), FullOperation("duplicate", 2)],
    )
    setup.ctx.operations._items[0].index = 0
    setup.ctx.operations._items[1].index = 1
    context = SimpleNamespace(selected=[setup], file_name="job")

    with pytest.raises(ValueError, match="same path"):
        module.plan_output_files(
            context,
            full_settings(Constants.OperationsGroupings.PER_OPERATION),
            lambda name: name,
        )


@pytest.mark.parametrize(
    "grouping",
    [
        Constants.OperationsGroupings.PER_OPERATION,
        Constants.OperationsGroupings.SETUP_AND_TOOL,
    ],
)
def test_every_split_file_of_a_rotated_setup_rotates_to_the_setup_angle(tmp_path, grouping):
    operations = [FullOperation("rough", 1), FullOperation("finish", 2)]
    for index, operation in enumerate(operations):
        operation.index = index
    setups = [
        FullSetup(0, "Top", tmp_path, [FullOperation("face", 3)]),
        FullSetup(1, "Side", tmp_path, operations, angle=45),
    ]
    setups[0].ctx.operations._items[0].index = 0
    context = SimpleNamespace(selected=setups, file_name="job")

    plans = module.plan_output_files(
        context, full_settings(grouping, rotateAAxis=True), lambda name: name
    )

    starts = [plan.bodies[0] for plan in plans]
    assert [body.setup_angle for body in starts] == [0.0, 45, 45]
    assert [body.rotation_angle for body in starts] == [None, 45, 45]
    assert [body.preserve_rotation for body in starts] == [True, False, False]


def test_every_split_file_of_an_unrotated_setup_keeps_its_native_rotation(tmp_path):
    operations = [FullOperation("rough", 1), FullOperation("finish", 2)]
    for index, operation in enumerate(operations):
        operation.index = index
    context = SimpleNamespace(
        selected=[FullSetup(0, "Top", tmp_path, operations)], file_name="job"
    )

    plans = module.plan_output_files(
        context,
        full_settings(Constants.OperationsGroupings.PER_OPERATION, rotateAAxis=True),
        lambda name: name,
    )

    assert [plan.bodies[0].preserve_rotation for plan in plans] == [True, True]
    assert [plan.bodies[0].rotation_angle for plan in plans] == [None, None]


def test_single_file_carries_the_setup_angle_to_every_operation_of_a_setup(tmp_path):
    first = FullOperation("rough", 1)
    second = FullOperation("finish", 2)
    third = FullOperation("chamfer", 3)
    setups = [
        FullSetup(0, "Top", tmp_path, [first]),
        FullSetup(1, "Side", tmp_path, [second, third], angle=45),
    ]
    context = SimpleNamespace(selected=setups, file_name="job")

    plans = module.plan_output_files(
        context,
        full_settings(Constants.OperationsGroupings.SINGLE_FILE, rotateAAxis=True),
        lambda name: name,
    )

    assert [body.setup_angle for body in plans[0].bodies] == [0.0, 45, 45]
    assert [body.rotation_angle for body in plans[0].bodies] == [None, 45, None]
