# @author Vajihe Ansari
# @version 1.0.0
"""CPU execution adapter for the RedisAI calls used by the pinned classifiers.

This module transports tensors through the original TorchScript graphs. Classifier
preprocessing, interpretation of graph outputs, thresholds and labels remain in
the external iART plugin modules.
"""

from dataclasses import dataclass
from pathlib import Path
import sys
import types

import numpy as np
import torch


# @author Vajihe Ansari
# @version 1.0.0
@dataclass(frozen=True)
class ModelFile:
    path: Path


# @author Vajihe Ansari
# @version 1.0.0
class TorchScriptRegistry:
    """In-process model and tensor storage for serialized, single-image calls."""

    def __init__(self):
        self.models = {}
        self.tensors = {}

    def clear_tensors(self):
        self.tensors.clear()


# @author Vajihe Ansari
# @version 1.0.0
class TorchScriptClient:
    def __init__(self, registry, host=None, port=None):
        self.registry = registry

    def modelscan(self):
        return [(name, {"backend": "torch", "device": "cpu"}) for name in self.registry.models]

    def modelset(self, name, backend, device, data, batch=0):
        if backend.lower() != "torch" or device.lower() != "cpu":
            raise ValueError("The local runtime supports the original CPU TorchScript artifacts only")
        if not isinstance(data, ModelFile):
            raise TypeError("Expected an original model file from the local ml2rt adapter")
        model = torch.jit.load(str(data.path), map_location="cpu")
        self.registry.models[name] = model.eval()
        return True

    def tensorset(self, key, tensor):
        self.registry.tensors[key] = np.array(tensor, copy=True, order="C")
        return True

    def modelrun(self, name, inputs, outputs):
        input_names = [inputs] if isinstance(inputs, str) else list(inputs)
        output_names = [outputs] if isinstance(outputs, str) else list(outputs)
        arguments = [torch.from_numpy(self.registry.tensors[key]) for key in input_names]
        with torch.inference_mode():
            result = self.registry.models[name](*arguments)
        values = list(result) if isinstance(result, (tuple, list)) else [result]
        if len(values) != len(output_names):
            raise RuntimeError(
                f"Original model {name} returned {len(values)} outputs for {len(output_names)} names"
            )
        for key, value in zip(output_names, values):
            if not isinstance(value, torch.Tensor):
                raise TypeError(f"Original model {name} produced a non-tensor output")
            self.registry.tensors[key] = value.detach().cpu().numpy().copy()
        return True

    def tensorget(self, key):
        return self.registry.tensors[key].copy()

    def delete(self, *keys):
        removed = 0
        for key in keys:
            removed += self.registry.tensors.pop(key, None) is not None
        return removed


def install_runtime_modules(registry):
    """Install the two narrow runtime interfaces before importing iART plugins."""
    redisai = types.ModuleType("redisai")
    redisai.Client = lambda host=None, port=None: TorchScriptClient(registry, host, port)
    ml2rt = types.ModuleType("ml2rt")

    def load_model(filename):
        path = Path(filename).resolve(strict=True)
        if not path.is_file():
            raise FileNotFoundError(f"Original model is not a file: {path}")
        return ModelFile(path)

    ml2rt.load_model = load_model
    sys.modules["redisai"] = redisai
    sys.modules["ml2rt"] = ml2rt
