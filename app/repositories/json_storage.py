import json
import os
import tempfile
from pathlib import Path
from threading import RLock

DATA_DIR = Path(os.getenv(
    "DATA_DIR",
    Path(__file__).resolve().parent.parent.parent / "data"
))


class CorruptDataError(OSError):
    """A data file exists but does not contain valid JSON."""


def atomic_write_json(data, file_path, indent=2):
    # Write to a temp file then replace, so a crash mid-write can't corrupt the data file
    file_path = Path(file_path)
    fd, tmp_path = tempfile.mkstemp(dir=file_path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as tmp:
            json.dump(data, tmp, indent=indent)
        os.replace(tmp_path, file_path)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


class JsonStore:
    """Locked access to one kind of JSON data file.

    Repositories hold `lock` across a whole read-modify-write so concurrent requests can't lose
    updates. The lock only coordinates threads within one process.
    """

    def __init__(self, indent: int = 2):
        self.indent = indent
        self.lock = RLock()

    def read(self, file_path):
        with self.lock, open(file_path, "r") as file:
            try:
                return json.load(file)
            except json.JSONDecodeError as error:
                raise CorruptDataError(f"{file_path} does not contain valid JSON") from error

    def write(self, data, file_path):
        with self.lock:
            atomic_write_json(data, file_path, indent=self.indent)


def next_id(records: list[dict], key: str = "id") -> int:
    return max((record[key] for record in records), default=0) + 1
