"""Pre-outcome stratification from public taxonomy and environment requirements only."""

import random
from pathlib import Path

import yaml

from .common import digest, file_hash, read_json, write_json

FAMILIES = (
    "Software Engineering",
    "Systems Engineering",
    "Research and Analysis",
    "Business Operations",
)


def safe_relative(root, name):
    root = Path(root).resolve()
    path = root / name
    if (
        Path(name).is_absolute()
        or ".." in Path(name).parts
        or not path.resolve().is_relative_to(root)
    ):
        raise ValueError("Task path escapes package")
    for node in [path, *path.parents]:
        if node == root.parent:
            break
        if node.is_symlink() or node.is_junction():
            raise ValueError("Task links are not accepted")
    return path


def catalog(checkout):
    checkout = Path(checkout)
    ids = yaml.safe_load((checkout / "catalog/standard274.yaml").read_text(encoding="utf-8"))[
        "task_ids"
    ]
    taxonomy = read_json(checkout / "catalog/task_taxonomy_v3.json")
    categories = {
        x["repository_task_id"]: x["category_en"]
        for x in taxonomy["tasks"]
        if x["modality"] == "general"
    }
    accepted, excluded = [], []
    for task_id in ids:
        package = safe_relative(checkout / "tasks", task_id)
        meta = yaml.safe_load((package / "task.yaml").read_text(encoding="utf-8"))
        env = meta.get("environment", {})
        family = categories[task_id]
        reasons = []
        if family not in FAMILIES:
            reasons.append("outside four preregistered families")
        if meta.get("hooks_module"):
            reasons.append("task hooks require separate environment validation")
        if env.get("mode") != "shared" or env.get("services"):
            reasons.append("custom environment or network service not yet validated")
        if meta.get("semantic_judge"):
            reasons.append("semantic judge requires separate model budget")
        if len(meta.get("prompt_files", [meta.get("prompt_file", "instruction.md")])) != 1:
            reasons.append("multi-round persistent task protocol not yet validated")
        if reasons:
            excluded.append({"task_id": task_id, "reasons": reasons})
        else:
            accepted.append(
                {
                    "task_id": task_id,
                    "task_family": family,
                    "prompt_file": meta.get("prompt_file", "instruction.md"),
                    "workspace_dir": meta.get("workspace_dir", "workspace"),
                    "metadata_sha256": file_hash(package / "task.yaml"),
                }
            )
    return accepted, excluded


def select(checkout, count, seed, development_count=4):
    accepted, excluded = catalog(checkout)
    rng = random.Random(seed)
    strata = {
        family: sorted(
            [t for t in accepted if t["task_family"] == family], key=lambda t: t["task_id"]
        )
        for family in FAMILIES
    }
    for rows in strata.values():
        rng.shuffle(rows)
    dev, selected = [], []
    for i in range(development_count):
        dev.append(strata[FAMILIES[i % len(FAMILIES)]].pop())
    for i in range(count):
        family = FAMILIES[i % len(FAMILIES)]
        if not strata[family]:
            raise ValueError(f"Insufficient eligible tasks in {family}")
        selected.append(strata[family].pop())
    return {
        "schema_version": 1,
        "seed": seed,
        "method": "stratified shuffled taxonomy, round-robin allocation",
        "selection_before_outcomes": True,
        "tasks": selected,
        "development_tasks": dev,
        "excluded": excluded,
        "manifest_hash": digest(
            {"tasks": selected, "development_tasks": dev, "excluded": excluded, "seed": seed}
        ),
    }


def freeze(path, manifest):
    path = Path(path)
    if path.exists() and read_json(path) != manifest:
        raise ValueError("Refusing to replace a different frozen task manifest")
    write_json(path, manifest)


def validate_manifest(manifest, checkout):
    expected = digest({k: manifest[k] for k in ["tasks", "development_tasks", "excluded", "seed"]})
    if manifest.get("manifest_hash") != expected:
        raise ValueError("Task manifest identity mismatch")
    formal = {t["task_id"] for t in manifest["tasks"]}
    development = {t["task_id"] for t in manifest["development_tasks"]}
    if formal & development or len(formal) != len(manifest["tasks"]):
        raise ValueError("Duplicate or contaminated task selection")
    for task in [*manifest["tasks"], *manifest["development_tasks"]]:
        package = safe_relative(Path(checkout) / "tasks", task["task_id"])
        if file_hash(package / "task.yaml") != task["metadata_sha256"]:
            raise ValueError("Task metadata changed since selection")
