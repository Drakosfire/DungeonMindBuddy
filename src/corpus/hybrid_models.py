"""Local CPU model adapters for the hybrid retrieval pipeline."""

import json
from pathlib import Path

from src.corpus.hybrid_retrieval import HybridRetriever, Passage


def local_hybrid_retriever(
    passages: list[Passage],
    links: list[tuple[str, str]],
    *,
    mpnet: Path,
    ettin: Path,
) -> HybridRetriever:
    """Build an in-memory MPNet index from one caller-supplied corpus."""
    import numpy as np
    import torch
    from transformers import AutoModel, AutoTokenizer

    if not mpnet.is_dir() or not ettin.is_dir():
        raise ValueError("MPNet and Ettin must be local snapshot directories")
    tokenizer = AutoTokenizer.from_pretrained(mpnet, local_files_only=True)
    encoder = AutoModel.from_pretrained(mpnet, local_files_only=True).eval()

    def encode(texts):
        tokens = tokenizer(texts, padding=True, truncation=True, max_length=384, return_tensors="pt")
        with torch.inference_mode():
            hidden = encoder(**tokens).last_hidden_state
            mask = tokens["attention_mask"].unsqueeze(-1)
            pooled = (hidden * mask).sum(1) / mask.sum(1).clamp_min(1)
            return torch.nn.functional.normalize(pooled, dim=1).numpy()

    ids = [passage.id for passage in passages]
    vectors = np.concatenate([
        encode([passage.text for passage in passages[offset:offset + 32]])
        for offset in range(0, len(passages), 32)
    ]) if ids else None

    def dense_search(query, limit):
        if vectors is None:
            return []
        vector = encode([query])[0]
        order = np.argsort(-(vectors @ vector), kind="stable")
        return [ids[index] for index in order[:limit]]

    return HybridRetriever(passages, links, dense_search, _ettin_scorer(ettin))


def _ettin_scorer(directory: Path):
    import numpy as np
    import onnxruntime as ort
    import torch
    import torch.nn.functional as F
    from safetensors.torch import load_file
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    config = json.loads((directory / "config.json").read_text())
    tokenizer.enable_truncation(max_length=256, strategy="longest_first")
    tokenizer.enable_padding(pad_id=config["pad_token_id"], pad_token="[PAD]")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(
        str(directory / "model_quint8_avx2.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    input_fields = {
        "input_ids": "ids", "attention_mask": "attention_mask", "token_type_ids": "type_ids",
    }
    inputs = session.get_inputs()
    dense = load_file(directory / "2_Dense/model.safetensors")
    norm = load_file(directory / "3_LayerNorm/model.safetensors")
    projection = load_file(directory / "4_Dense/model.safetensors")

    def score(query, texts):
        scores = []
        with torch.inference_mode():
            for offset in range(0, len(texts), 16):
                pairs = tokenizer.encode_batch([(query, text) for text in texts[offset:offset + 16]])
                feed = {
                    item.name: np.asarray(
                        [getattr(pair, input_fields[item.name]) for pair in pairs],
                        dtype=np.int64 if item.type == "tensor(int64)" else np.int32,
                    )
                    for item in inputs
                }
                hidden, = session.run(["last_hidden_state"], feed)
                features = F.gelu(F.linear(torch.from_numpy(hidden[:, 0, :]), dense["linear.weight"]))
                features = F.layer_norm(
                    features, norm["norm.weight"].shape, norm["norm.weight"], norm["norm.bias"], 1e-5,
                )
                scores.extend(
                    F.linear(features, projection["linear.weight"], projection["linear.bias"])
                    .flatten().tolist()
                )
        return scores

    return score
