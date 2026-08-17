from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from torch import nn

from cascadeflow.domain.space import ParameterSpace
from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult


class TinyProfileMLP(nn.Module):
    def __init__(self, output_dim: int, hidden: tuple[int, ...] = (48, 48)):
        super().__init__()
        layers: list[nn.Module] = []
        in_dim = 3
        for width in hidden:
            layers.extend([nn.Linear(in_dim, width), nn.Tanh()])
            in_dim = width
        layers.append(nn.Linear(in_dim, output_dim))
        self.net = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


@dataclass
class FitStats:
    loss: float
    epochs: int


class SurrogateEnsemble:
    """Small multi-fidelity ensemble mapping (H, pressure drop, fidelity) -> profile."""

    def __init__(
        self,
        *,
        space: ParameterSpace,
        output_dim: int,
        max_fidelity_level: int,
        velocity_scale: float,
        members: int = 3,
        hidden: tuple[int, ...] = (48, 48),
        device: str | torch.device = "cpu",
        seed: int = 0,
    ):
        self.space = space
        self.output_dim = int(output_dim)
        self.max_fidelity_level = max(int(max_fidelity_level), 1)
        self.velocity_scale = float(velocity_scale)
        self.device = torch.device(device)
        self.seed = int(seed)
        self.models = [TinyProfileMLP(self.output_dim, hidden).to(self.device) for _ in range(int(members))]

    def _features(self, params: ChannelParams, fidelity_level: int) -> np.ndarray:
        x = self.space.normalize(params)
        f = float(fidelity_level) / self.max_fidelity_level
        return np.asarray([2.0 * x[0] - 1.0, 2.0 * x[1] - 1.0, 2.0 * f - 1.0], dtype=np.float32)

    def fit(
        self,
        results: list[SimulationResult],
        *,
        epochs: int,
        lr: float,
        fidelity_weights: dict[str, float] | None = None,
    ) -> FitStats:
        if not results:
            raise ValueError("surrogate requires at least one simulation")
        X = torch.from_numpy(np.stack([self._features(r.params, r.fidelity.level) for r in results])).to(self.device)
        Y = torch.from_numpy(np.stack([r.velocity for r in results]).astype(np.float32) / self.velocity_scale).to(self.device)
        W = torch.tensor(
            [float((fidelity_weights or {}).get(r.fidelity.name, 1.0)) for r in results],
            dtype=torch.float32,
            device=self.device,
        )
        final_losses: list[float] = []
        for member_idx, model in enumerate(self.models):
            g = torch.Generator(device="cpu")
            g.manual_seed(self.seed + 7919 * (member_idx + 1) + len(results))
            bootstrap = torch.randint(0, len(results), (len(results),), generator=g).to(self.device)
            opt = torch.optim.AdamW(model.parameters(), lr=float(lr), weight_decay=1e-5)
            model.train()
            loss_value = np.inf
            for _ in range(int(epochs)):
                opt.zero_grad(set_to_none=True)
                pred = model(X[bootstrap])
                err = ((pred - Y[bootstrap]) ** 2).mean(dim=1)
                loss = (err * W[bootstrap]).sum() / W[bootstrap].sum().clamp_min(1e-8)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                opt.step()
                loss_value = float(loss.detach().cpu())
            final_losses.append(loss_value)
        return FitStats(float(np.mean(final_losses)), int(epochs))

    @torch.no_grad()
    def predict(self, params: ChannelParams, fidelity: FidelitySpec) -> tuple[np.ndarray, float]:
        x = torch.from_numpy(self._features(params, fidelity.level)).unsqueeze(0).to(self.device)
        preds = []
        for model in self.models:
            model.eval()
            preds.append(model(x).squeeze(0).cpu().numpy() * self.velocity_scale)
        stack = np.stack(preds)
        return stack.mean(axis=0), float(stack.std(axis=0).mean())

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"states": [m.state_dict() for m in self.models]}, path)

    def load(self, path: str | Path) -> None:
        payload = torch.load(Path(path), map_location=self.device)
        states = payload["states"]
        if len(states) != len(self.models):
            raise ValueError("checkpoint ensemble size does not match current configuration")
        for model, state in zip(self.models, states):
            model.load_state_dict(state)
