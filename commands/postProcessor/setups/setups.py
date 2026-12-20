from __future__ import annotations

from .setups_context import SetupsContext


def _log(message: str) -> None:
    from ....lib.fusionAddInUtils.general_utils import Utils

    Utils.log(message)

def get_wcs_alignment_issues(ctx: SetupsContext) -> tuple[bool, list[str], list[str]]:
    misalignedOrigin = []
    misalignedXAxis = []
    first = None
    for setup in ctx.selected:
        if first is None:
            first = setup
        else:
            if not first.origin.isEqualTo(setup.origin):
                misalignedOrigin.append(setup.name)
            if not first.x_normal.isParallelTo(setup.x_normal):
                misalignedXAxis.append(setup.name)
    return (len(misalignedOrigin) + len(misalignedXAxis) == 0, misalignedOrigin, misalignedXAxis)

def a_axis_rotation_required(ctx: SetupsContext) -> tuple[bool, list[tuple[str, float]]]:
    needsRotation = []
    first = None
    for setup in ctx.selected:
        if first is None:
            first = setup
        else:
            signed_angle = round(first.rotation_relative_to_degrees(setup), 3)
            if signed_angle != 0:
                needsRotation.append((setup.name, signed_angle))
                _log(f"Setups: WCS needs rotation: {signed_angle} degrees difference.")
    return (len(needsRotation) != 0, needsRotation)

def probe_operations_in_rotated_job(ctx: SetupsContext) -> list[tuple[str, str]]:
    """Probe operations in a job that rotates A between setups, as (setup, operation) names.

    Every setup shares one WCS whose origin must stay on the A axis. A probe that writes Y or
    Z moves the origin off the axis for every rotated setup.
    """
    if not a_axis_rotation_required(ctx)[0]:
        return []
    return [
        (setup.name, operationName)
        for setup in ctx.selected
        for operationName in setup.probe_operation_names
    ]
