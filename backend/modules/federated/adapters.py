"""Thin wrappers making the project's models federatable.

The models themselves are not touched: `LogisticRegression` and
`DendriticNeuron` know nothing about federation, and should not. These adapters
expose the `FederatedModel` surface over them.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from modules.dendritic.baselines import LogisticRegression
from modules.dendritic.dnm import DendriticNeuron, DNMConfig

Array = NDArray[np.float64]


class FederatedLogistic:
    """Logistic regression as a federated client model.

    Its parameters have no permutation symmetry, so coordinate-wise averaging is
    exactly meaningful. It is the control that shows whether a federated
    shortfall is caused by the method or by the model.
    """

    def __init__(self, n_features: int, *, epochs: int = 200, seed: int = 20261222) -> None:
        self._model = LogisticRegression(n_features, epochs=epochs, seed=seed)

    def get_parameters(self) -> dict[str, Array]:
        return {"w": self._model.w.copy(), "b": np.array([self._model.b])}

    def set_parameters(self, parameters: dict[str, Array]) -> None:
        self._model.w = np.asarray(parameters["w"], dtype=np.float64).copy()
        self._model.b = float(np.asarray(parameters["b"]).reshape(-1)[0])

    def fit_local(self, x: Array, y: Array) -> None:
        self._model.fit(x, y)

    def predict_proba(self, x: Array) -> Array:
        return self._model.predict_proba(x)

    @property
    def n_parameters(self) -> int:
        return self._model.n_parameters


class FederatedDendritic:
    """The dendritic neuron as a federated client model.

    **Its branches are exchangeable**, so coordinate-wise averaging is not
    obviously meaningful -- see `fedavg.align_branches` and the measurement in
    `experiments/m4_federated.py`.
    """

    def __init__(self, n_features: int, *, epochs: int = 200, seed: int = 20261222) -> None:
        self._model = DendriticNeuron(
            DNMConfig(n_features=n_features, epochs=epochs, seed=seed)
        )

    def get_parameters(self) -> dict[str, Array]:
        return {
            "w": self._model.w.copy(),
            "q": self._model.q.copy(),
            "theta": np.array([self._model.theta]),
        }

    def set_parameters(self, parameters: dict[str, Array]) -> None:
        self._model.w = np.asarray(parameters["w"], dtype=np.float64).copy()
        self._model.q = np.asarray(parameters["q"], dtype=np.float64).copy()
        self._model.theta = float(np.asarray(parameters["theta"]).reshape(-1)[0])

    def fit_local(self, x: Array, y: Array) -> None:
        self._model.fit(x, y)

    def predict_proba(self, x: Array) -> Array:
        return self._model.predict_proba(x)

    @property
    def n_parameters(self) -> int:
        return self._model.n_parameters
