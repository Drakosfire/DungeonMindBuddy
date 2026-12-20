import json

import numpy as np
import onnxruntime as ort
import torch
import torch.nn.functional as F
from safetensors.torch import load_file
from tokenizers import Tokenizer

ort.disable_telemetry_events()


def make_ettin(directory):
    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    config = json.loads((directory / "config.json").read_text())
    tokenizer.enable_truncation(max_length=256, strategy="longest_first")
    tokenizer.enable_padding(pad_id=config["pad_token_id"], pad_token="[PAD]")
    config = ort.SessionOptions()
    config.intra_op_num_threads = 2
    config.inter_op_num_threads = 1
    config.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    config.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(
        str(directory / "model_quint8_avx2.onnx"),
        sess_options=config,
        providers=["CPUExecutionProvider"],
    )
    assert session.get_outputs()[0].name == "last_hidden_state"
    inputs = {i.name: i.type for i in session.get_inputs()}
    dense = load_file(directory / "2_Dense/model.safetensors")
    norm = load_file(directory / "3_LayerNorm/model.safetensors")
    projection = load_file(directory / "4_Dense/model.safetensors")

    def score(question, texts):
        scores = []
        for index in range(0, len(texts), 16):
            batch = texts[index : index + 16]
            pairs = tokenizer.encode_batch([(question, text) for text in batch])
            fields = {
                k: [getattr(pair, f) for pair in pairs]
                for k, f in [
                    ("input_ids", "ids"),
                    ("attention_mask", "attention_mask"),
                    ("token_type_ids", "type_ids"),
                ]
            }
            feed = {
                k: np.asarray(
                    fields[k], dtype=np.int64 if t == "tensor(int64)" else np.int32
                )
                for k, t in inputs.items()
            }
            embeddings = session.run(None, feed)[0]
            x = torch.from_numpy(embeddings[:, 0, :].copy())
            x = F.gelu(F.linear(x, dense["linear.weight"]))
            x = F.layer_norm(x, (256,), norm["norm.weight"], norm["norm.bias"], 1e-5)
            scores.extend(
                F.linear(x, projection["linear.weight"], projection["linear.bias"])
                .flatten()
                .tolist()
            )
        assert len(scores) == len(texts) and np.isfinite(scores).all()
        return scores

    return score
