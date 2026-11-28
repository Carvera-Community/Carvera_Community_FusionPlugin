from pathlib import Path
from typing import Callable, Iterable

from .output_plan import ResultFilePlan


def render_output_files(
    plans: Iterable[ResultFilePlan],
    overwrite_files: bool,
    confirm_overwrite: Callable[[Path], bool] | None = None,
) -> tuple[Path, ...]:
    written: list[Path] = []
    for plan in plans:
        if plan.path is None:
            raise ValueError("ResultFilePlan.path is not set")
        if plan.path.exists() and not overwrite_files:
            if confirm_overwrite is None:
                raise FileExistsError(
                    f"File {plan.path} already exists and overwrite is not allowed."
                )
            if not confirm_overwrite(plan.path):
                continue
        plan.path.parent.mkdir(parents=True, exist_ok=True)
        with plan.path.open("w") as output:
            if plan.header_source is not None:
                plan.header_source.write_header_start(output)
                for operation in plan.tool_comments:
                    operation.write_tool_comment(output)
                plan.header_source.write_header_end(output)

            a_angle = 0.0  # Each result file starts with its first operation at the setup angle
            for body in plan.bodies:
                body.operation.ctx.setupAngle = body.setup_angle
                body.operation.ctx.aAngle = a_angle
                body.operation.ctx.rotationAngle = body.rotation_angle
                body.operation.ctx.preserveRotation = body.preserve_rotation
                body.operation.ctx.isLastOp = body.is_final
                body.operation.write_body(output)
                a_angle = body.operation.ctx.aAngle

            if plan.tail_source is not None:
                plan.tail_source.write_tail(output)
        written.append(plan.path)
    return tuple(written)
