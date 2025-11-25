import json

def merge_data(file1, file2, output_file):
    """Merge two JSONL files"""
    examples = []
    
    for filepath in [file1, file2]:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                count = 0
                for line in f:
                    if line.strip():
                        examples.append(json.loads(line))
                        count += 1
            print(f"✅ Loaded {count} from {filepath}")
        except FileNotFoundError:
            print(f"⚠️  {filepath} not found, skipping")
    
    with open(output_file, 'w', encoding='utf-8') as f:
        for ex in examples:
            f.write(json.dumps(ex) + '\n')
    
    print(f"✅ Merged {len(examples)} total examples to {output_file}")

if __name__ == "__main__":
    print("Merging original data with synthetic data...")
    print()
    
    # Merge training data
    print("[1/2] Merging training sets...")
    merge_data("data/train.jsonl", "data/train_synthetic.jsonl", "data/train_combined_final.jsonl")
    
    print()
    
    # Merge dev data
    print("[2/2] Merging dev sets...")
    merge_data("data/dev.jsonl", "data/dev_synthetic.jsonl", "data/dev_combined_final.jsonl")
    
    print()
    print("✅ Merge complete!")
    print()
    print("📊 Final combined datasets:")
    print("   • data/train_combined_final.jsonl (~1750 examples)")
    print("   • data/dev_combined_final.jsonl (~190 examples)")
    print()
    print("Train with:")
    print("   python src/train.py \\")
    print("     --train data/train_combined_final.jsonl \\")
    print("     --dev data/dev_combined_final.jsonl \\")
    print("     --out_dir out")
