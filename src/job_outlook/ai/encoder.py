"""Turn texts into vectors with a multilingual language model.

Texts with a similar meaning get similar vectors, also when one is English and the
other Swedish. The model runs on this computer; nothing is sent anywhere.
"""
import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"
# A fixed version of the model, so results stay the same if its authors update it.
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


class Encoder:
    def __init__(self) -> None:
        # Imported here because loading PyTorch is slow and the tests do not need it.
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
        self.model.max_seq_length = 128  # enough for a headline and the first sentences

    def encode(self, texts: list[str]) -> np.ndarray:
        """One vector of length 1 per text, so a dot product is the cosine similarity."""
        # This model was trained with "query: " in front of texts for same-meaning tasks.
        return self.model.encode([f"query: {text}" for text in texts],
                                 batch_size=128, normalize_embeddings=True)
