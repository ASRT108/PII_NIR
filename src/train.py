import os
import argparse
import torch
from torch.utils.data import DataLoader
from tqdm import tqdm
from transformers import AutoTokenizer, get_linear_schedule_with_warmup

from dataset import PIIDataset, collate_batch
from labels import LABELS, LABEL2ID
from model import create_model


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model_name", default="distilbert-base-uncased")
    ap.add_argument("--train", default="data/train.jsonl")
    ap.add_argument("--dev", default="data/dev.jsonl")
    ap.add_argument("--out_dir", default="out")
    ap.add_argument("--batch_size", type=int, default=16)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--weight_decay", type=float, default=0.01)
    ap.add_argument("--max_length", type=int, default=256)
    ap.add_argument("--gradient_accumulation_steps", type=int, default=1)
    ap.add_argument("--warmup_ratio", type=float, default=0.1)
    ap.add_argument("--quantize", action="store_true", help="Quantize model to INT8")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    return ap.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    tokenizer = AutoTokenizer.from_pretrained(args.model_name)
    train_ds = PIIDataset(args.train, tokenizer, LABELS, max_length=args.max_length, is_train=True)

    train_dl = DataLoader(
        train_ds,
        batch_size=args.batch_size,
        shuffle=True,
        collate_fn=lambda b: collate_batch(b, pad_token_id=tokenizer.pad_token_id),
    )

    model = create_model(args.model_name, quantize=args.quantize)
    model.to(args.device)
    model.train()

    # Class weights: Higher for rare/important PII classes (CREDIT_CARD, PHONE)
    # O, B-CREDIT_CARD, I-CREDIT_CARD, B-PHONE, I-PHONE, B-EMAIL, I-EMAIL, 
    # B-PERSON_NAME, I-PERSON_NAME, B-DATE, I-DATE, B-CITY, I-CITY, B-LOCATION, I-LOCATION
    class_weights = torch.tensor([
        1.0,   # O
        2.5, 2.5,  # B-CREDIT_CARD, I-CREDIT_CARD (high weight)
        2.5, 2.5,  # B-PHONE, I-PHONE (high weight)
        1.5, 1.5,  # B-EMAIL, I-EMAIL
        1.0, 1.0,  # B-PERSON_NAME, I-PERSON_NAME
        1.0, 1.0,  # B-DATE, I-DATE
        1.0, 1.0,  # B-CITY, I-CITY
        1.0, 1.0,  # B-LOCATION, I-LOCATION
    ], device=args.device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    total_steps = (len(train_dl) // args.gradient_accumulation_steps) * args.epochs
    scheduler = get_linear_schedule_with_warmup(
        optimizer, num_warmup_steps=int(args.warmup_ratio * total_steps), num_training_steps=total_steps
    )

    for epoch in range(args.epochs):
        running_loss = 0.0
        optimizer.zero_grad()
        for step, batch in enumerate(tqdm(train_dl, desc=f"Epoch {epoch+1}/{args.epochs}")):
            input_ids = torch.tensor(batch["input_ids"], device=args.device)
            attention_mask = torch.tensor(batch["attention_mask"], device=args.device)
            labels = torch.tensor(batch["labels"], device=args.device)

            outputs = model(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
            loss = outputs.loss / args.gradient_accumulation_steps
            
            # Apply class weighting by scaling loss
            batch_labels = labels.flatten()
            batch_logits = outputs.logits.view(-1, len(class_weights))
            weighted_loss = torch.nn.functional.cross_entropy(
                batch_logits, batch_labels.clamp(min=0),
                weight=class_weights, reduction='mean', ignore_index=-100
            ) / args.gradient_accumulation_steps

            weighted_loss.backward()
            running_loss += weighted_loss.item() * args.gradient_accumulation_steps
            
            if (step + 1) % args.gradient_accumulation_steps == 0:
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()

        avg_loss = running_loss / max(1, len(train_dl))
        print(f"Epoch {epoch+1} average loss: {avg_loss:.4f}")

    model.save_pretrained(args.out_dir)
    tokenizer.save_pretrained(args.out_dir)
    print(f"Saved model + tokenizer to {args.out_dir}")


if __name__ == "__main__":
    main()
