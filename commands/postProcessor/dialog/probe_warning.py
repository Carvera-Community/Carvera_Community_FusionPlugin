from typing import Any, cast

from adsk.core import (
    DialogResults,
    MessageBoxButtonTypes,
    MessageBoxIconTypes,
)

from ..strings import Strings


def confirm_probing_in_rotated_job(ui: Any, probeOperations: list[tuple[str, str]]) -> bool:
    """Warn that probe operations can move the shared WCS origin off the A axis. True to proceed."""
    operations = "<p>".join(f"{setupName}: {operationName}" for setupName, operationName in probeOperations)
    result = ui.messageBox(
        Strings(
            "The setups are rotated around the A axis and share one Work Coordinate System, "
            "whose origin must stay on the A axis. These probe operations can move it:<p>{operations}<p>"
            "A probe that sets Y or Z moves the origin off the A axis, and every rotated setup will be "
            "cut in the wrong place. Probing X is safe.<p>"
            "Do NOT use the result from this plug-in unless you have personally verified that the result can be used."
        ).format(operations=operations),
        Strings("Probing in a rotated job"),
        cast(MessageBoxButtonTypes, MessageBoxButtonTypes.OKCancelButtonType),
        cast(MessageBoxIconTypes, MessageBoxIconTypes.WarningIconType),
    )
    return result == DialogResults.DialogOK
