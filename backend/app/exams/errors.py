from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LineError:
    line: int | None  # 1-based
    path: str  # items[3].parts[0].answer
    type: str
    message: str


class ContentError(Exception):
    def __init__(self, file: Path, errors: list[LineError]) -> None:
        super().__init__(f"{len(errors)} error(s) in {file}")
        self.file: Path = file
        self.errors: list[LineError] = errors

    def lines(self) -> list[str]:
        result: list[str] = []
        for error in self.errors:
            parts = [
                str(self.file) if error.line is None else f"{self.file}:{error.line}"
            ]
            if error.path:
                parts.append(error.path)
            parts.append(error.message)
            result.append(": ".join(parts))
        return result
