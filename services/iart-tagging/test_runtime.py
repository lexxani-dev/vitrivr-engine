# @author Vajihe Ansari
# @version 1.0.0
"""Boundary parity tests for the CPU runtime, independent of learned model assets."""

from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from torchscript_runtime import ModelFile, TorchScriptClient, TorchScriptRegistry


# @author Vajihe Ansari
# @version 1.0.0
class TwoOutputs(torch.nn.Module):
    def forward(self, image):
        return image.float() / 255, image.to(torch.int64).sum(dim=2)


# @author Vajihe Ansari
# @version 1.0.0
class RuntimeParityTest(unittest.TestCase):
    def test_raw_hwc_input_and_tuple_outputs_match_direct_torchscript(self):
        image = np.arange(60, dtype=np.uint8).reshape(4, 5, 3)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "test.pt"
            original = torch.jit.trace(TwoOutputs().eval(), torch.from_numpy(image))
            original.save(str(path))
            registry = TorchScriptRegistry()
            client = TorchScriptClient(registry)
            client.modelset("test", "torch", "cpu", ModelFile(path), batch=16)
            client.tensorset("input", image)
            client.modelrun("test", "input", ["first", "second"])
            direct = original(torch.from_numpy(image))
            np.testing.assert_array_equal(client.tensorget("first"), direct[0].numpy())
            np.testing.assert_array_equal(client.tensorget("second"), direct[1].numpy())
            self.assertEqual(client.tensorget("first").shape, (4, 5, 3))
            self.assertEqual(client.tensorget("second").dtype, np.int64)
            with self.assertRaisesRegex(RuntimeError, "2 outputs for 1 names"):
                client.modelrun("test", "input", "incorrect")

    def test_tensor_storage_has_value_semantics_and_cleanup_keeps_models(self):
        registry = TorchScriptRegistry()
        registry.models["registered"] = object()
        client = TorchScriptClient(registry)
        image = np.array([1, 2, 3], dtype=np.uint8)
        client.tensorset("input", image)
        image[0] = 99
        np.testing.assert_array_equal(client.tensorget("input"), [1, 2, 3])
        received = client.tensorget("input")
        received[0] = 77
        self.assertEqual(client.tensorget("input")[0], 1)
        self.assertEqual(client.delete("input", "missing"), 1)
        client.tensorset("temporary", image)
        registry.clear_tensors()
        self.assertEqual(registry.tensors, {})
        self.assertEqual(client.modelscan()[0][0], "registered")

    def test_adapter_refuses_a_different_backend_or_device(self):
        client = TorchScriptClient(TorchScriptRegistry())
        with self.assertRaisesRegex(ValueError, "CPU TorchScript"):
            client.modelset("test", "onnx", "cpu", None)
        with self.assertRaisesRegex(ValueError, "CPU TorchScript"):
            client.modelset("test", "torch", "gpu", None)


if __name__ == "__main__":
    unittest.main()
