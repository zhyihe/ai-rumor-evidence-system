from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mcfend_deep_baselines import (
    MODEL_DEFAULTS,
    MCFENDDataset,
    SocialBundle,
    build_model,
    make_collate,
    prepare_processor,
    resolve_device,
)
from predict_news import stats_vector


LABELS = {0: "事实", 1: "谣言"}


@dataclass
class ModelConfig:
    checkpoint: Path
    model: str = "bert_emo"
    pretrained: str | None = None
    device: str | None = None
    max_length: int = 256
    comment_max_length: int = 128
    max_comments: int = 20
    project_dim: int = 200
    gru_hidden: int = 32
    fc_hidden: int = 32
    dropout: float = 0.1
    image_cache: Path = Path("mcfend_image_cache")
    download_images: bool = False
    local_files_only: bool = False


class RumorModelService:
    def __init__(self, config: ModelConfig) -> None:
        self.config = config
        self._loaded = False
        self._torch = None
        self._device = None
        self._model = None
        self._tokenizer = None
        self._image_processor = None

    def unload(self) -> None:
        self._loaded = False
        self._model = None
        self._tokenizer = None
        self._image_processor = None
        if self._torch is not None and self._device is not None and getattr(self._device, "type", None) == "cuda":
            self._torch.cuda.empty_cache()

    def switch_checkpoint(self, checkpoint: Path, model: str | None = None, pretrained: str | None = None) -> None:
        self.unload()
        self.config.checkpoint = checkpoint
        if model:
            self.config.model = model
        self.config.pretrained = pretrained

    def load(self) -> None:
        if self._loaded:
            return
        if not self.config.checkpoint.exists():
            raise FileNotFoundError(
                "模型 checkpoint 不存在："
                f"{self.config.checkpoint}。请下载训练好的 .pt 模型文件并放入 mcfend_checkpoints/，"
                "或通过 RUMOR_CHECKPOINT / RUMOR_TEXT_CHECKPOINT 指向你的本地模型路径。"
            )

        import torch

        self._torch = torch
        checkpoint = torch.load(self.config.checkpoint, map_location="cpu")
        if self.config.pretrained is None:
            self.config.pretrained = checkpoint.get("pretrained") or MODEL_DEFAULTS[self.config.model]
        self.config.max_length = int(checkpoint.get("max_length", self.config.max_length))
        self.config.comment_max_length = int(checkpoint.get("comment_max_length", self.config.comment_max_length))
        self.config.max_comments = int(checkpoint.get("max_comments", self.config.max_comments))

        self._tokenizer, self._image_processor = prepare_processor(self.config.model, self.config.pretrained, self.config)
        self._device = resolve_device(self.config.device)
        self._model = build_model(self.config.model, self.config.pretrained, 2, self.config).to(self._device)
        self._model.load_state_dict(checkpoint["model_state"])
        self._model.eval()
        self._loaded = True

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def device_name(self) -> str | None:
        return str(self._device) if self._device is not None else self.config.device

    def predict(
        self,
        title: str,
        content: str,
        hashtag: str = "",
        comments: list[str] | None = None,
        social_stats: dict[str, float] | None = None,
        pic_url: str = "",
        platform: str = "manual",
    ) -> dict[str, Any]:
        self.load()
        assert self._torch is not None
        assert self._model is not None
        assert self._tokenizer is not None
        assert self._device is not None

        row = pd.DataFrame(
            [
                {
                    "news_id": "manual_input",
                    "title": title,
                    "content": content,
                    "hashtag": hashtag,
                    "pic_url": pic_url,
                    "platform": platform,
                    "group": "manual",
                    "label_id": 0,
                }
            ]
        )
        comments = (comments or [])[: self.config.max_comments]
        social = SocialBundle(
            comments={"manual_input": comments},
            stats={"manual_input": stats_vector(social_stats or {})},
        )
        dataset = MCFENDDataset(
            row,
            np.array([0]),
            self._tokenizer,
            social,
            self.config.max_length,
            self.config.max_comments,
            self._image_processor,
            self.config.image_cache,
            self.config.download_images,
        )
        collate = make_collate(self._tokenizer, self.config.max_comments, self.config.comment_max_length)
        batch = collate([dataset[0]])
        batch = {key: value.to(self._device) if hasattr(value, "to") else value for key, value in batch.items()}
        with self._torch.no_grad():
            logits = self._model(**batch)["logits"]
            probs = self._torch.softmax(logits, dim=-1).detach().cpu().numpy()[0]
        pred_id = int(np.argmax(probs))
        return {
            "prediction": LABELS[pred_id],
            "probabilities": {"事实": float(probs[0]), "谣言": float(probs[1])},
            "confidence": float(probs[pred_id]),
            "checkpoint": str(self.config.checkpoint),
            "model": self.config.model,
        }
