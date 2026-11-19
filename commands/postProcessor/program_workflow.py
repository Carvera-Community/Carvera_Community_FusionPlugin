from pathlib import Path
from typing import Any, Callable

from .output_plan import plan_output_files
from .output_renderer import render_output_files
from .settings.constants import Constants
from .program_output import (
    ProgramOutputSettings,
    plan_program_output,
    prepare_output_folder,
)


def confirm_single_file_overwrite(
    context: Any,
    output_path: Path,
    output_file_name: str | None,
    file_extension: str,
    confirm_overwrite: Callable[[Path], bool] | None,
) -> bool:
    """Confirm a known single-file collision before post processing starts."""
    settings = context.processingSettings or context.capture_processing_settings()
    if (
        settings.operationsGrouping
        != Constants.OperationsGroupings.SINGLE_FILE
        or settings.overwriteFiles
    ):
        return True

    output_settings = ProgramOutputSettings(
        operationsGrouping=settings.operationsGrouping,
        flatFileStructure=settings.flatFileStructure,
        numericName=settings.numericName,
        clearFolder=settings.clearFolder,
    )
    layout = plan_program_output(output_path, output_file_name, output_settings)
    result_path = layout.path / f"{layout.fileName}{file_extension}"
    if not result_path.exists():
        return True
    if confirm_overwrite is None:
        raise FileExistsError(
            f"File {result_path} already exists and overwrite is not allowed."
        )
    return confirm_overwrite(result_path)


def render_program_output(
    context: Any,
    output_path: Path,
    output_file_name: str | None,
    file_extension: str,
    confirm_overwrite: Callable[[Path], bool] | None = None,
) -> None:
    """Plan and stream every result file for one processing context."""
    settings = context.processingSettings or context.capture_processing_settings()
    output_settings = ProgramOutputSettings(
        operationsGrouping=settings.operationsGrouping,
        flatFileStructure=settings.flatFileStructure,
        numericName=settings.numericName,
        clearFolder=settings.clearFolder,
    )
    prepare_output_folder(output_path, output_settings.clearFolder)

    context.set_file_extension(file_extension)
    layout = plan_program_output(output_path, output_file_name, output_settings)
    context.set_path(layout.path)
    context.set_file_name(layout.fileName)

    plans = plan_output_files(context, settings, context.sanitize_filename)
    render_output_files(plans, settings.overwriteFiles, confirm_overwrite)
