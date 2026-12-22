"""A compact U-Net for ultrasound lesion segmentation, and its metrics.

Sized for the measured hardware (ADR-0001): 4 CPU threads, no usable GPU, under
4 GB of RAM. That rules out the blueprint's ResNet-18 encoder and anything at
256x256. What is here instead is a three-level U-Net at 128x128 with a base
width of 8, which is about 120k parameters -- still generous for 469 training
images, and small enough to train in minutes rather than hours.

PyTorch is imported lazily so this module can be imported in the lean API
environment for its metrics alone (ADR-0002).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.typing import NDArray

if TYPE_CHECKING:  # pragma: no cover
    import torch
    from torch import nn

Array = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

#: Working resolution. Masks are evaluated at this size, so every distance
#: metric below is in **resampled pixels, not millimetres** -- BUSI ships no
#: pixel spacing, so no metric here can be converted to physical units.
INPUT_SIZE = 128


@dataclass(frozen=True, slots=True)
class UNetConfig:
    in_channels: int = 1
    base_width: int = 8
    depth: int = 3
    dropout: float = 0.1


def build_unet(config: UNetConfig | None = None) -> nn.Module:
    """Construct the U-Net. Imports torch on call, not on module import."""
    import torch
    from torch import nn

    cfg = config or UNetConfig()

    class ConvBlock(nn.Module):
        def __init__(self, cin: int, cout: int, dropout: float) -> None:
            super().__init__()
            self.body = nn.Sequential(
                nn.Conv2d(cin, cout, 3, padding=1, bias=False),
                nn.BatchNorm2d(cout),
                nn.ReLU(inplace=True),
                nn.Dropout2d(dropout),
                nn.Conv2d(cout, cout, 3, padding=1, bias=False),
                nn.BatchNorm2d(cout),
                nn.ReLU(inplace=True),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.body(x)

    class UNet(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            widths = [cfg.base_width * (2**i) for i in range(cfg.depth)]
            self.encoders = nn.ModuleList()
            cin = cfg.in_channels
            for width in widths:
                self.encoders.append(ConvBlock(cin, width, cfg.dropout))
                cin = width
            self.pool = nn.MaxPool2d(2)
            self.bottleneck = ConvBlock(cin, cin * 2, cfg.dropout)
            self.ups = nn.ModuleList()
            self.decoders = nn.ModuleList()
            cin = cin * 2
            for width in reversed(widths):
                self.ups.append(nn.ConvTranspose2d(cin, width, 2, stride=2))
                self.decoders.append(ConvBlock(width * 2, width, cfg.dropout))
                cin = width
            self.head = nn.Conv2d(cin, 1, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            skips: list[torch.Tensor] = []
            for encoder in self.encoders:
                x = encoder(x)
                skips.append(x)
                x = self.pool(x)
            x = self.bottleneck(x)
            for up, decoder, skip in zip(self.ups, self.decoders, reversed(skips), strict=True):
                x = up(x)
                x = decoder(torch.cat([x, skip], dim=1))
            return self.head(x)  # logits

    return UNet()


def count_parameters(model: Any) -> int:
    return int(sum(p.numel() for p in model.parameters() if p.requires_grad))


# -- metrics ------------------------------------------------------------------
#
# All of these take boolean masks at INPUT_SIZE and return pixel-space figures.


def dice(prediction: BoolArray, target: BoolArray) -> float:
    """Dice similarity coefficient.

    Returns 1.0 when both masks are empty -- a correct prediction of "nothing
    here" -- and 0.0 when exactly one is empty. Callers that evaluate normal
    scans must decide deliberately whether to include those cases; the BUSI
    evaluation here reports them separately, because averaging a 1.0 from every
    normal scan into the lesion Dice inflates the headline figure.
    """
    pred_sum = int(prediction.sum())
    target_sum = int(target.sum())
    if pred_sum == 0 and target_sum == 0:
        return 1.0
    overlap = int(np.logical_and(prediction, target).sum())
    return 2.0 * overlap / (pred_sum + target_sum)


def iou(prediction: BoolArray, target: BoolArray) -> float:
    """Intersection over union (Jaccard index)."""
    union = int(np.logical_or(prediction, target).sum())
    if union == 0:
        return 1.0
    return int(np.logical_and(prediction, target).sum()) / union


def _surface_coordinates(mask: BoolArray) -> NDArray[np.int64]:
    """Coordinates of boundary pixels: set pixels with a background neighbour."""
    padded = np.pad(mask, 1, mode="constant", constant_values=False)
    interior = (
        padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:] & mask
    )
    boundary = mask & ~interior
    return np.argwhere(boundary)


def hausdorff_95(prediction: BoolArray, target: BoolArray) -> float:
    """95th-percentile symmetric Hausdorff distance, in resampled pixels.

    Returns NaN when either mask is empty: the distance between a surface and
    nothing is undefined, and substituting the image diagonal (a common shortcut)
    silently turns a missed lesion into a finite, averageable number.

    **These are pixels at 128x128, not millimetres.** BUSI distributes no pixel
    spacing, so there is no conversion to physical units and no comparison with
    a published millimetre figure is meaningful.
    """
    if prediction.sum() == 0 or target.sum() == 0:
        return float("nan")

    from scipy.spatial import cKDTree

    pred_surface = _surface_coordinates(prediction)
    target_surface = _surface_coordinates(target)
    if len(pred_surface) == 0 or len(target_surface) == 0:
        return float("nan")

    forward = cKDTree(target_surface).query(pred_surface)[0]
    backward = cKDTree(pred_surface).query(target_surface)[0]
    return float(max(np.percentile(forward, 95), np.percentile(backward, 95)))


def false_positive_fraction(prediction: BoolArray) -> float:
    """Share of the image predicted as lesion. For scans with no lesion, this is
    the whole error: Dice and HD95 say nothing useful there."""
    return float(prediction.mean())
