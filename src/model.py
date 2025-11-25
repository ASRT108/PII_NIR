from transformers import AutoModelForTokenClassification
from labels import LABEL2ID, ID2LABEL
import torch


def create_model(model_name: str, quantize: bool = False):
    model = AutoModelForTokenClassification.from_pretrained(
        model_name,
        num_labels=len(LABEL2ID),
        id2label=ID2LABEL,
        label2id=LABEL2ID,
    )
    
    if quantize:
        model = torch.quantization.quantize_dynamic(
            model,
            {torch.nn.Linear},
            dtype=torch.qint8
        )
    
    return model
