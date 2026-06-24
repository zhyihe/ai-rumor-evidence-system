from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


CHECKPOINT_PATTERN = re.compile(
    r"^(?P<model>bert_emo|roberta|bert|clip|cafe|defend)_(?P<pretrained>.+?)_"
    r"(?P<mode>cross_source|multi_source|unseen_source)_"
    r"seed(?P<seed>\d+)_ml(?P<max_length>\d+)_cml(?P<comment_max_length>\d+)_mc(?P<max_comments>\d+)\.pt$"
)


@dataclass(frozen=True)
class CheckpointInfo:
    id: str
    name: str
    path: str
    model: str
    pretrained: str
    mode: str
    seed: int | None
    max_length: int | None
    comment_max_length: int | None
    max_comments: int | None
    size_mb: float
    modified_at: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_checkpoint(path: Path) -> CheckpointInfo:
    match = CHECKPOINT_PATTERN.match(path.name)
    if match:
        data = match.groupdict()
        model = data["model"]
        pretrained = data["pretrained"]
        mode = data["mode"]
        seed = int(data["seed"])
        max_length = int(data["max_length"])
        comment_max_length = int(data["comment_max_length"])
        max_comments = int(data["max_comments"])
    else:
        model = path.stem.split("_", 1)[0] or "unknown"
        pretrained = "unknown"
        mode = "unknown"
        seed = None
        max_length = None
        comment_max_length = None
        max_comments = None

    stat = path.stat()
    return CheckpointInfo(
        id=path.name,
        name=path.stem,
        path=str(path),
        model=model,
        pretrained=pretrained,
        mode=mode,
        seed=seed,
        max_length=max_length,
        comment_max_length=comment_max_length,
        max_comments=max_comments,
        size_mb=round(stat.st_size / 1024 / 1024, 2),
        modified_at=stat.st_mtime,
    )


def list_checkpoints(checkpoint_dir: Path) -> list[CheckpointInfo]:
    if not checkpoint_dir.exists():
        return []
    checkpoints = [parse_checkpoint(path) for path in checkpoint_dir.glob("*.pt") if path.is_file()]
    return sorted(checkpoints, key=lambda item: (item.model, item.mode, item.seed or -1, item.name))


def find_checkpoint(checkpoint_dir: Path, checkpoint_id: str) -> CheckpointInfo | None:
    safe_id = Path(checkpoint_id).name
    path = checkpoint_dir / safe_id
    if not path.exists() or not path.is_file() or path.suffix != ".pt":
        return None
    return parse_checkpoint(path)
