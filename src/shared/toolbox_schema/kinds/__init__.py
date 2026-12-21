"""The tool kinds, by name: the analyse node looks for each, the backend builds one tool per kind."""

from shared.toolbox_schema.kinds.base import ToolKind
from shared.toolbox_schema.kinds.fine_calculator import FineCalculator

KINDS: dict[str, type[ToolKind]] = {"fine_calculator": FineCalculator}
