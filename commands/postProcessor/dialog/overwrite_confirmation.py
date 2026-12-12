from pathlib import Path
from typing import Any, Callable, cast

from adsk.core import (
    DialogResults,
    MessageBoxButtonTypes,
    MessageBoxIconTypes,
)

from ..strings import Strings


def create_overwrite_confirmation(ui: Any) -> Callable[[Path], bool]:
    """Create a per-path confirmation callback that remembers each answer."""
    decisions: dict[Path, bool] = {}

    def confirm(path: Path) -> bool:
        if path not in decisions:
            result = ui.messageBox(
                Strings("The file already exists:<p>{path}<p>Do you want to overwrite it?").format(path=path),
                Strings("File already exists"),
                cast(MessageBoxButtonTypes, MessageBoxButtonTypes.YesNoButtonType),
                cast(MessageBoxIconTypes, MessageBoxIconTypes.QuestionIconType),
            )
            decisions[path] = result == DialogResults.DialogYes
        return decisions[path]

    return confirm
