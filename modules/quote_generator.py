import os
import random

# Fix CPU multi-threading issues on Mac
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

#from transformers import pipeline
#from modules.utils import clean_quote

# Tiny model for CPU-safe testing
MODEL_NAME = os.getenv("MODEL_NAME", "TinyLlama/TinyLlama-1.1B-Chat-v1.0")
USE_GPU = os.getenv("HF_USE_GPU", "false").lower() == "true"

print("Loading quote model:", MODEL_NAME)
generator = pipeline(
    "text-generation",
    model=MODEL_NAME,
    tokenizer=MODEL_NAME,
    device=0 if USE_GPU else -1
)

def interpret_conditions(temp, humidity, gas):
    if temp < 15:
        temp_desc = random.choice(["cold", "chilly", "crisp"])
        tone = "calm"
    elif temp < 30:
        temp_desc = random.choice(["warm", "gentle"])
        tone = "peaceful"
    else:
        temp_desc = random.choice(["hot", "blazing"])
        tone = "intense"

    if humidity < 35:
        hum_desc = "dry"
    elif humidity < 70:
        hum_desc = "pleasant"
    else:
        hum_desc = "humid"

    gas_desc = "clean" if gas < 40 else "polluted"
    return temp_desc, hum_desc, gas_desc, tone

def generate_quote(temp, humidity, gas):
    t, h, g, tone = interpret_conditions(temp, humidity, gas)

    prompt = (
        f"You are a poetic storyteller. "
        f"The indoor air feels {t}, {h}, and {g}. "
        f"Write one vivid, metaphorical quote under 150 characters that reflects a {tone} mood. "
        f"Make it artistic, emotional, and imaginative — not factual or descriptive."
    )

    out = generator(
        prompt,
        max_new_tokens=100,
        temperature=1.3,  # more creativity
        top_p=0.92,
        do_sample=True
    )
    raw = out[0]["generated_text"]
    return clean_quote(raw)

