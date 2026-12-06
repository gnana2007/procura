"""Hugging Face Inference Providers (InferenceClient) with deterministic fallback.
LLM output is parsed as JSON and validated by `validate_request`; it can never trigger a transaction."""
import json, os, re
CATS = {"box": "packaging_boxes", "carton": "packaging_boxes", "packag": "packaging_boxes", "pallet": "pallets", "label": "labels"}
HF_MODEL = os.getenv("HF_MODEL", "meta-llama/Llama-3.1-8B-Instruct")

def validate_request(d: dict) -> dict:
    q, days = int(d["quantity"]), int(d["delivery_days"])
    if not (1 <= q <= 1_000_000) or not (1 <= days <= 365): raise ValueError("quantity/delivery out of range")
    return dict(category=str(d["category"]), quantity=q, delivery_days=days, quality=str(d.get("quality", "standard")),
                raw_text=str(d.get("raw_text", ""))[:1000])

def deterministic_extract(text: str) -> dict:
    t = text.lower(); q = re.search(r"(\d[\d,]*)\s*(?:\w+\s+){0,2}?(?:boxes|cartons|units|pieces|pallets|labels)", t) or re.search(r"(\d[\d,]*)", t)
    d = re.search(r"(?:within|in)\s+(\d+)\s*(day|week)", t) or re.search(r"(seven|\d+)\s*(day|week)", t)
    words = {"seven": 7, "five": 5, "ten": 10, "three": 3, "fourteen": 14}
    n = words.get(d.group(1), None) if d and not d.group(1).isdigit() else (int(d.group(1)) if d else 7)
    if d and d.group(2) == "week": n *= 7
    cat = next((v for k, v in CATS.items() if k in t), "packaging_boxes")
    q_tier = "premium" if "premium" in t else ("standard" if "standard" in t or "specified" in t else "standard")
    return dict(category=cat, quantity=int(q.group(1).replace(",", "")) if q else 0, delivery_days=n, quality=q_tier, raw_text=text)

def extract_request(text: str) -> tuple[dict, str]:
    """Returns (validated_request, engine) where engine is 'huggingface' or 'deterministic-fallback'."""
    tok = os.getenv("HF_TOKEN")
    if tok:
        try:
            from huggingface_hub import InferenceClient
            r = InferenceClient(api_key=tok).chat.completions.create(model=HF_MODEL, max_tokens=200, messages=[
                {"role": "system", "content": 'Return ONLY JSON: {"category","quantity","delivery_days","quality"}. category one of packaging_boxes,pallets,labels.'},
                {"role": "user", "content": text}])
            j = json.loads(re.search(r"\{.*\}", r.choices[0].message.content, re.S).group(0)); j["raw_text"] = text
            return validate_request(j), "huggingface"
        except Exception: pass
    return validate_request(deterministic_extract(text)), "deterministic-fallback"

def explain_selection(facts: dict) -> tuple[str, str]:
    tok = os.getenv("HF_TOKEN")
    fallback = (f"Selected {facts['supplier']} at {facts['unit_cents']/100:.2f}/unit (all-in {facts['total_cents']/100:.2f}), "
                f"delivery {facts['delivery_days']}d, reliability {facts['reliability']:.0%}; it passed all verification checks and had the best weighted score.")
    if tok:
        try:
            from huggingface_hub import InferenceClient
            r = InferenceClient(api_key=tok).chat.completions.create(model=HF_MODEL, max_tokens=150, messages=[
                {"role": "user", "content": "In 2 sentences explain this supplier choice using ONLY these facts: " + json.dumps(facts)}])
            return r.choices[0].message.content.strip(), "huggingface"
        except Exception: pass
    return fallback, "deterministic-fallback"
