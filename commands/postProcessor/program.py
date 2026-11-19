from __future__ import annotations
from pathlib import Path
from typing import Any, Callable, Protocol, TYPE_CHECKING

from .strings import Strings
from .attributes import Attributes

from .parameters import Parameters
from .program_workflow import confirm_single_file_overwrite, render_program_output

if TYPE_CHECKING:
    from .setups.setups_context import SetupsContext


class ProgramFusionAdapter(Protocol):
    def machine_has_atc(self, program) -> bool: ...
    def machine_tool_slots(self, program) -> int: ...
    def machine_has_a_axis(self, program) -> bool: ...
    def post_process(self, program) -> bool: ...

class Program():
    def __init__(
        self,
        program: Any,
        fusionAdapter: ProgramFusionAdapter | None = None,
        parameterValueAdapter=None,
    ):
        if fusionAdapter is None:
            from .fusion_adapters.program import FusionProgramAdapter

            fusionAdapter = FusionProgramAdapter()
        self._fusionAdapter = fusionAdapter
        self._program = program
        self._attributes: Attributes = Attributes(program.attributes)
        self._parameters: Parameters = Parameters(
            program.parameters,
            parameterValueAdapter,
        )

    @property
    def name(self):
        """Returns the name of the NCProgram."""
        return self._program.name
    
    @property
    def has_error(self):
        """Returns whether the NCProgram has an error."""
        return self._program.hasError
    
    @property
    def is_selected(self):
        """Returns whether the NCProgram is selected."""
        return self._program.isSelected

    @property
    def is_empty(self):
        """Returns whether the NCProgram is empty (has no operations)."""
        return len(self._program.operations) == 0
    
    @property
    def is_suppressed(self):
        """Returns whether the NCProgram is suppressed."""
        return self._program.isSuppressed
    
    @property
    def has_warning(self):
        """Returns whether the NCProgram has a warning."""
        return self._program.hasWarning
    
    @property
    def warning(self):
        """Returns the warnings of the NCProgram."""
        return self._program.warning

    @property
    def parameters(self):
        return self._parameters
    
    @property
    def attributes(self):
        return self._attributes
    
    @property
    def has_machine(self):
        """Returns whether the NCProgram has a machine."""
        return self._program.machine is not None

    @property
    def machine_name(self) -> str:
        """Returns the machine of the NCProgram."""
        return self._program.machine.model if self.has_machine else Strings("<no machine selected>")

    @property
    def machine_has_atc(self):
        """Returns whether the machine of the NCProgram has an ATC."""
        return self._fusionAdapter.machine_has_atc(self._program)
    
    @property
    def machine_tool_slots(self):
        """Returns the number of ATC slots of the machine of the NCProgram."""
        return self._fusionAdapter.machine_tool_slots(self._program)

    @property
    def machine_has_a_axis(self):
        """Returns whether the machine has A axis."""

        return self._fusionAdapter.machine_has_a_axis(self._program)
    
    @property
    def has_post_processor(self):
        """Returns whether the NCProgram has a post processor."""
        return self._program.postConfiguration is not None

    @property
    def post_processor_description(self):
        """Returns the post processor of the current NCProgram."""
        return self._program.postConfiguration.description if self.has_post_processor else Strings("<no post processor selected>")
    
    @property
    def file_name(self):
        """Returns the file name of the NCProgram."""
        return self.parameters.get(Parameters.FILE_NAME, str)

    def set_file_name(self, file_name: str):
        """Sets the file name of the NCProgram."""
        self.parameters.set(Parameters.FILE_NAME, file_name)

    @property
    def file_extension(self):
        """Returns the file extension of the NCProgram."""
        return self._program.postConfiguration.extension if self._program.postConfiguration else None

    def process(self, ctx: "SetupsContext", tmpPath: Path):
        """Generate the initial G-code files from the Fusion NCProgram using the Post Processor 
            and gather information for generation of final files."""
        oldOutputFolder = self.get_output_folder()
        ctx.capture_processing_settings()

        outputFolder = self.get_output_folder()
        fileName = self.file_name
        name = self.parameters.get(Parameters.NAME, str)

        try:
            ctx.parse(tmpPath)
        finally:
            self.set_output_folder(outputFolder)
            if fileName is not None:
                self.parameters.set(Parameters.FILE_NAME, fileName)
            if name is not None:
                self.parameters.set(Parameters.NAME, name)

        # Restore the output folder in the NC Program parameters
        self.set_output_folder(oldOutputFolder)

    def write_output(
        self,
        ctx: "SetupsContext",
        confirm_overwrite: Callable[[Path], bool] | None = None,
    ):
        """Write the final G-code files from the results of the post processing."""
        initialPath = self.get_output_folder()
        initialFileName = self.file_name
        programName = self.parameters.get(Parameters.NAME, str)

        try:
            return render_program_output(
                ctx,
                initialPath,
                initialFileName,
                self.file_extension,
                confirm_overwrite,
            )
        finally:
            self.set_output_folder(initialPath)
            if initialFileName is not None:
                self.parameters.set(Parameters.FILE_NAME, initialFileName)
            if programName is not None:
                self.parameters.set(Parameters.NAME, programName)

    def confirm_output_before_processing(
        self,
        ctx: "SetupsContext",
        confirm_overwrite: Callable[[Path], bool] | None = None,
    ) -> bool:
        """Confirm a single known output collision before generating G-code."""
        return confirm_single_file_overwrite(
            ctx,
            self.get_output_folder(),
            self.file_name,
            self.file_extension,
            confirm_overwrite,
        )

    def disable_open_in_editor(self):
        """Convenience method for disabling "Open in Editor" option"""
        self.parameters.set(Parameters.OPEN_IN_EDITOR, False)

    def post_process(self, operations):
        if len(operations) == 0:
            return False # Nothing to process
        self._program.operations = operations
        return self._fusionAdapter.post_process(self._program)

    def set_output_folder(self, folder: Path):
        """Convenience method to set and verify output folder"""
        self.parameters.set(Parameters.OUTPUT_FOLDER, folder.as_posix())
        result = self.get_output_folder()
        if result != folder and str(folder)[0:2] == "\\\\":
            self.parameters.set(Parameters.OUTPUT_FOLDER, "\\\\" + str(folder))    # double up leading "\"
        return None

    def get_output_folder(self) -> Path:
        """Convenience method to get output folder"""
        return Path(str(self.parameters.get(Parameters.OUTPUT_FOLDER, str)))
