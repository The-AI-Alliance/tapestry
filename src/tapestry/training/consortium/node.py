"""Sovereign participant node for the consortium-training PoC."""

from __future__ import annotations

import copy
from collections.abc import Sequence

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from .messages import (
    ModelState,
    SovereignContribution,
    SovereignCycleResult,
    SovereignModelArtifact,
)

# Target positions past the end of a sequence hold this value so the loss skips
# them. It is CrossEntropyLoss's default ignore_index, passed explicitly so the
# padding and the loss cannot drift apart.
_IGNORE_INDEX = -100


# pylint: disable=too-many-instance-attributes,too-few-public-methods
# pylint: disable=too-many-arguments,too-many-positional-arguments
class SovereignTrainingNode:
    """Institutional node that produces a sovereign model and contribution.

    A node receives the current shared base, runs Stage A continued pretraining
    on its own corpus, keeps the resulting model artifact, and shares its local
    model weight vector with the coordinator.
    """

    def __init__(
        self,
        node_id: str,
        jurisdiction: str,
        model: nn.Module,
        sovereign_corpus: Sequence[list[int]],
        quality_score: float,
        local_epochs: int = 3,
        lr: float = 1e-3,
        batch_size: int = 8,
    ) -> None:
        self.node_id = node_id
        self.jurisdiction = jurisdiction
        self.model = copy.deepcopy(model)
        self.quality_score = quality_score
        self.local_epochs = local_epochs
        self.lr = lr
        self.batch_size = batch_size
        self.latest_artifact: SovereignModelArtifact | None = None
        input_ids, target_ids = self._next_token_pairs(sovereign_corpus)
        self._token_count = int((target_ids != _IGNORE_INDEX).sum().item())
        self._dataloader = DataLoader(TensorDataset(input_ids, target_ids), batch_size=batch_size, shuffle=True)

    def run_sovereign_cycle(self, round_num: int, base_state: ModelState) -> SovereignCycleResult:
        """Run local Contributed CPT and return artifact plus weight vector contribution."""
        starting_state = {name: tensor.clone() for name, tensor in base_state.items()}
        self.model.load_state_dict(starting_state)

        avg_loss = self._train_locally()
        sovereign_state = {name: tensor.clone() for name, tensor in self.model.state_dict().items()}

        metrics = {"loss": avg_loss}
        artifact = SovereignModelArtifact(
            node_id=self.node_id,
            jurisdiction=self.jurisdiction,
            stage="continued_pretraining",
            model_state=sovereign_state,
            metrics=metrics,
        )
        self.latest_artifact = artifact

        contribution = SovereignContribution(
            node_id=self.node_id,
            round_num=round_num,
            local_model_state=sovereign_state,
            quality_score=self.quality_score,
            token_count=self._token_count,
            metrics=metrics,
        )
        return SovereignCycleResult(artifact=artifact, contribution=contribution)

    @staticmethod
    def _next_token_pairs(corpus: Sequence[list[int]]) -> tuple[torch.Tensor, torch.Tensor]:
        """Return padded ``(input_ids, target_ids)`` for next-token training.

        Sequences of different lengths are padded to the longest one. Padded
        inputs use token 0 and come after a sequence's real tokens, so a causal
        model's predictions for the real tokens do not depend on them. Padded
        targets use ``_IGNORE_INDEX``, so padding is never trained on.

        A one-token sequence has no next-token target and is skipped. This also
        keeps a batch from being all padding, whose loss would be NaN.
        """
        if not corpus:
            raise ValueError("sovereign_corpus must contain at least one sequence")
        usable = [sample for sample in corpus if len(sample) >= 2]
        if not usable:
            raise ValueError("sovereign_corpus sequences must contain at least 2 tokens")

        longest = max(len(sample) for sample in usable)
        input_ids = [sample[:-1] + [0] * (longest - len(sample)) for sample in usable]
        target_ids = [sample[1:] + [_IGNORE_INDEX] * (longest - len(sample)) for sample in usable]
        return torch.tensor(input_ids, dtype=torch.long), torch.tensor(target_ids, dtype=torch.long)

    def _train_locally(self) -> float:
        self.model.train()
        optimizer = torch.optim.AdamW(self.model.parameters(), lr=self.lr)
        criterion = nn.CrossEntropyLoss(ignore_index=_IGNORE_INDEX)
        total_loss = 0.0
        steps = 0

        for _ in range(self.local_epochs):
            for input_ids, target_ids in self._dataloader:
                optimizer.zero_grad()
                logits = self.model(input_ids)
                loss = criterion(
                    logits.reshape(-1, logits.size(-1)),
                    target_ids.reshape(-1),
                )
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
                steps += 1

        return total_loss / max(steps, 1)
