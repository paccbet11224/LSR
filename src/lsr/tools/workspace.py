"""Controlled workspace operations. This is not an operating-system sandbox."""

import os
import tempfile
from pathlib import Path

from lsr.errors import PermissionDenied, ValidationError


class Workspace:
    def __init__(self, root: Path, max_bytes: int):
        self.root = root.resolve()
        self.max_bytes = max_bytes

    def resolve(self, workspace_id: str, path: str) -> Path:
        root = (self.root / workspace_id).resolve()
        raw = Path(path)
        if raw.is_absolute() or raw.drive or ".." in raw.parts or ":" in path:
            raise PermissionDenied("Path must be relative to the session workspace")
        if "\x00" in path or any(part.endswith((" ", ".")) and part != "." for part in raw.parts):
            raise PermissionDenied("Ambiguous workspace path component")
        if os.name == "nt" and raw.is_reserved():
            raise PermissionDenied("Windows device paths are forbidden")
        candidate = root / raw
        # Reject symlinks and junctions, including links that point back inside the workspace.
        current = candidate
        while current != self.root and current != current.parent:
            if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
                raise PermissionDenied("Workspace links are forbidden")
            current = current.parent
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root) or not root.is_relative_to(self.root):
            raise PermissionDenied("Workspace boundary violation")
        return resolved

    def read(self, workspace_id: str, path: str) -> str:
        target = self.resolve(workspace_id, path)
        with target.open("rb") as source:
            content = source.read(self.max_bytes + 1)
        if len(content) > self.max_bytes:
            raise ValidationError("File size limit exceeded")
        return content.decode("utf-8")

    def write(self, workspace_id: str, path: str, content: str) -> dict:
        data = content.encode("utf-8")
        if len(data) > self.max_bytes:
            raise ValidationError("File size limit exceeded")
        target = self.resolve(workspace_id, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".lsr-")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return {"path": path, "size": len(data)}
