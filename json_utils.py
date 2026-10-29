import json
import re
from json_repair import repair_json


def extract_json(text: str):
    """
    Robustly extract and parse JSON from raw model text, markdown blocks,
    unescaped quotes, trailing commas, truncated outputs, or thinking blocks (<think>...</think>).
    """
    if not text or not str(text).strip():
        raise ValueError("Cannot parse JSON from empty text.")

    cleaned = str(text).strip()

    # 1. Strip thinking blocks if present (<think>...</think>)
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", cleaned, flags=re.IGNORECASE).strip()

    # 2. Extract markdown code fence if present (```json ... ``` or ``` ... ```)
    fence_matches = re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_matches:
        for block in fence_matches:
            block = block.strip()
            if (block.startswith("{") and block.endswith("}")) or (block.startswith("[") and block.endswith("]")):
                cleaned = block
                break
        else:
            cleaned = fence_matches[0].strip()

    # 3. Fast path: try standard json.loads first
    try:
        return json.loads(cleaned)
    except Exception:
        pass

    # 4. Find outer boundary matching the opening bracket/brace
    first_obj = cleaned.find("{")
    first_arr = cleaned.find("[")

    candidate = cleaned
    if first_obj != -1 and (first_arr == -1 or first_obj < first_arr):
        last_obj = cleaned.rfind("}")
        if last_obj != -1 and last_obj > first_obj:
            candidate = cleaned[first_obj : last_obj + 1]
    elif first_arr != -1:
        last_arr = cleaned.rfind("]")
        if last_arr != -1 and last_arr > first_arr:
            candidate = cleaned[first_arr : last_arr + 1]

    # Try standard json on candidate
    try:
        return json.loads(candidate)
    except Exception:
        pass

    # 5. Try json_repair on candidate
    try:
        repaired = repair_json(candidate, return_objects=True)
        if isinstance(repaired, (dict, list)):
            return repaired
    except Exception:
        pass

    # 6. Try json_repair on full cleaned text
    try:
        repaired = repair_json(cleaned, return_objects=True)
        if isinstance(repaired, (dict, list)):
            return repaired
    except Exception:
        pass

    # 7. Final fallback: raise JSONDecodeError
    raise json.decoder.JSONDecodeError("Failed to extract valid JSON", cleaned, 0)
