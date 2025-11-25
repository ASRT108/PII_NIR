import json
import random
import argparse
from faker import Faker
from tqdm import tqdm

# Initialize Faker with Indian locale to match the dataset context (Aditya, Hyderabad, etc.)
fake = Faker('en_IN')

# ----------------------------------------------------------------------------
# HELPER FUNCTIONS FOR NOISY STT SIMULATION
# ----------------------------------------------------------------------------

def num_to_spoken(text_num):
    """Converts a string of digits into spoken format (e.g., '12' -> 'one two').
    Includes noise like 'double', 'oh', 'zero'."""
    digit_map = {
        '0': ['zero', 'oh'],
        '1': ['one'],
        '2': ['two'],
        '3': ['three'],
        '4': ['four'],
        '5': ['five'],
        '6': ['six'],
        '7': ['seven'],
        '8': ['eight'],
        '9': ['nine']
    }
    
    words = []
    i = 0
    while i < len(text_num):
        # 20% chance to say "double X" if two consecutive digits are the same
        if i < len(text_num) - 1 and text_num[i] == text_num[i+1] and random.random() < 0.2:
            words.append(f"double {random.choice(digit_map[text_num[i]])}")
            i += 2
        else:
            words.append(random.choice(digit_map[text_num[i]]))
            i += 1
    return " ".join(words)

def clean_email_stt(email):
    """Converts standard email to STT style (at, dot)."""
    # Remove mailto: if present
    email = email.lower()
    user, domain = email.split('@')
    
    # Noise: sometimes people spell out the user part, but we'll keep it simple
    # Domain handling
    stt_email = f"{user} at {domain}"
    stt_email = stt_email.replace(".", " dot ")
    
    # Randomly expand extensions
    replacements = {
        "com": ["com", "c o m"],
        "in": ["in", "i n"],
        "org": ["org", "o r g"]
    }
    for k, v in replacements.items():
        if k in stt_email:
             # split to ensure we only replace the extension, not inside the name
             parts = stt_email.rsplit(k, 1)
             if len(parts) > 1:
                 stt_email = parts[0] + random.choice(v)
                 
    return stt_email

# ----------------------------------------------------------------------------
# ENTITY GENERATORS
# ----------------------------------------------------------------------------

def gen_credit_card():
    # standard 16 digit
    cc = fake.credit_card_number(card_type=None)
    # Strip non-digits
    cc = "".join(filter(str.isdigit, cc))
    return num_to_spoken(cc), "CREDIT_CARD"

def gen_phone():
    # Generate 10 digit number
    ph = f"{random.randint(6,9)}{fake.msisdn()[3:]}"
    return num_to_spoken(ph), "PHONE"

def gen_email():
    return clean_email_stt(fake.email()), "EMAIL"

def gen_name():
    name = fake.name().lower()
    # Remove prefixes like "mr.", "dr." if faker generates them
    name = " ".join([n for n in name.split() if '.' not in n])
    return name, "PERSON_NAME"

def gen_date():
    # STT Date formats: "15 of may 2024", "23rd april", "5 july"
    d = fake.date_object()
    day = d.day
    year = d.year
    month = d.strftime("%B").lower()
    
    formats = [
        f"{day} of {month} {year}",
        f"{day} {month} {year}",
        f"{day}th {month} {year}",
        f"{day} {month}",
    ]
    return random.choice(formats), "DATE"

def gen_city():
    return fake.city().lower(), "CITY"

def gen_location():
    # Faker doesn't have great 'landmarks', so we mix streets/areas
    locs = ["mg road", "indiranagar", "electronic city", "whitefield", "connaught place", 
            "banjara hills", "near the station", "airport road", "sector 4", "dlf phase 3"]
    return random.choice(locs), "LOCATION"

# ----------------------------------------------------------------------------
# SENTENCE TEMPLATES
# ----------------------------------------------------------------------------

def build_sentence():
    """Constructs a sentence with random entities and returns (text, entity_list)"""
    
    # List of (generator_func, label)
    generators = {
        'CC': gen_credit_card,
        'PH': gen_phone,
        'EM': gen_email,
        'NM': gen_name,
        'DT': gen_date,
        'CT': gen_city,
        'LC': gen_location
    }

    # Templates: A list of string parts and Entity placeholders
    templates = [
        # Single Entity
        ["my credit card number is ", 'CC'],
        ["card number ", 'CC', " please"],
        ["call me at ", 'PH'],
        ["my phone number is ", 'PH'],
        ["contact me on ", 'EM'],
        ["email id is ", 'EM'],
        ["my name is ", 'NM'],
        ["this is ", 'NM', " speaking"],
        ["i live in ", 'CT'],
        ["travelling to ", 'CT'],
        ["office is in ", 'LC'],
        ["near ", 'LC'],
        ["schedule meeting on ", 'DT'],
        ["date of birth is ", 'DT'],
        
        # Multi Entity (High Value)
        ["my name is ", 'NM', " and phone is ", 'PH'],
        ["i am ", 'NM', " from ", 'CT'],
        ["card ", 'CC', " and expiry ", 'DT'],
        ["send email to ", 'EM', " or call ", 'PH'],
        ["book ticket to ", 'CT', " on ", 'DT'],
        ["my name is ", 'NM', " living in ", 'CT', " contact ", 'PH'],
        ["order for ", 'NM', " at ", 'LC', " in ", 'CT'],
        ["uh actually my old card number maybe is ", 'CC', " i am not sure and my new phone is ", 'PH', " also send email to ", 'EM', " please"]
    ]

    template = random.choice(templates)
    
    full_text = ""
    entities = []
    
    # Filler words to simulate STT noise
    prefixes = ["", "uh ", "um ", "actually ", "so ", "haan ", "okay "]
    full_text += random.choice(prefixes)

    for part in template:
        if part in generators:
            # It's a placeholder, generate the entity
            ent_text, label = generators[part]()
            
            start_idx = len(full_text)
            full_text += ent_text
            end_idx = len(full_text)
            
            entities.append({
                "start": start_idx,
                "end": end_idx,
                "label": label
            })
        else:
            # It's standard text
            full_text += part

    return full_text, entities

# ----------------------------------------------------------------------------
# MAIN EXECUTION
# ----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train_size", type=int, default=850, help="Number of training examples")
    parser.add_argument("--dev_size", type=int, default=150, help="Number of dev examples")
    parser.add_argument("--output_dir", type=str, default="data", help="Output directory")
    args = parser.parse_args()

    # Generate Train
    print(f"Generating {args.train_size} training examples...")
    with open(f"{args.output_dir}/train_synthetic.jsonl", "w", encoding="utf-8") as f:
        for i in tqdm(range(args.train_size)):
            text, ents = build_sentence()
            obj = {
                "id": f"train_syn_{i:04d}",
                "text": text,
                "entities": ents
            }
            f.write(json.dumps(obj) + "\n")

    # Generate Dev
    print(f"Generating {args.dev_size} dev examples...")
    with open(f"{args.output_dir}/dev_synthetic.jsonl", "w", encoding="utf-8") as f:
        for i in tqdm(range(args.dev_size)):
            text, ents = build_sentence()
            obj = {
                "id": f"dev_syn_{i:04d}",
                "text": text,
                "entities": ents
            }
            f.write(json.dumps(obj) + "\n")

    print("✅ Done! Data generated in", args.output_dir)
    print("   - data/train_synthetic.jsonl")
    print("   - data/dev_synthetic.jsonl")

if __name__ == "__main__":
    main()
