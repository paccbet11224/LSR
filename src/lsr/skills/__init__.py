"""Filesystem skills with progressive disclosure and immutable content hashes."""

import hashlib
from importlib.resources import files
from pathlib import Path

from lsr.errors import NotFound, ValidationError


class SkillLoader:
    def __init__(self, directory: Path | None = None):
        self.registry: dict[str, dict] = {}
        builtin = Path(str(files("lsr.skills").joinpath("builtin")))
        for root in [builtin, *([directory] if directory else [])]:
            if not root.is_dir():
                raise ValidationError(f"Skills directory does not exist: {root.name}")
            for path in sorted(root.glob("*/SKILL.md")):
                if path.stat().st_size > 128000:
                    raise ValidationError(f"Skill size limit exceeded: {path.parent.name}")
                text = path.read_text(encoding="utf-8")
                if len(text.encode()) > 128000 or not text.startswith("---\n"):
                    raise ValidationError(f"Invalid skill: {path.parent.name}")
                parts = text.split("---", 2)
                if len(parts) != 3:
                    raise ValidationError("Skill metadata requires closing ---")
                metadata = {}
                for line in parts[1].strip().splitlines():
                    key, sep, value = line.partition(":")
                    if not sep:
                        raise ValidationError("Skills use simple key: value frontmatter")
                    metadata[key.strip()] = value.strip()
                if (
                    not metadata.get("name")
                    or not metadata.get("description")
                    or not parts[2].strip()
                ):
                    raise ValidationError("Skill needs name, description and instructions")
                if metadata["name"] in self.registry:
                    raise ValidationError("Duplicate skill name")
                if set(metadata) - {"name", "description", "version", "resources"}:
                    raise ValidationError("Unsupported skill metadata key")
                resources = [
                    value.strip()
                    for value in metadata.pop("resources", "").split(",")
                    if value.strip()
                ]
                for reference in resources:
                    relative = Path(reference)
                    if relative.is_absolute() or relative.drive or ".." in relative.parts:
                        raise ValidationError("Skill resource references must be relative")
                    if not (path.parent / relative).resolve().is_relative_to(path.parent.resolve()):
                        raise ValidationError("Skill resource reference escapes skill directory")
                self.registry[metadata["name"]] = {
                    **metadata,
                    "resources": resources,
                    "instructions": parts[2].strip(),
                    "content_hash": hashlib.sha256(text.encode()).hexdigest(),
                }

    def discover(self) -> list[dict]:
        return [
            {k: v for k, v in item.items() if k != "instructions"}
            for item in self.registry.values()
        ]

    def load(self, name: str) -> dict:
        if name not in self.registry:
            raise NotFound("Skill does not exist")
        return dict(self.registry[name])
