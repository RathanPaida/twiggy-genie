import re


def is_yes(message):
    return message.strip().lower().rstrip(".! ") in {
        "yes", "yes please", "confirm", "place it", "haan", "ha", "हाँ", "हां", "yes, place it"
    }


def is_cancel(message):
    return bool(re.fullmatch(r"(?:please )?cancel(?: (?:my |the |this )?(?:last )?order| it)?(?: please)?",
                             message.lower().strip().rstrip(".!")))


def gate_place_order(state, turn, message):
    if not state.get("preview_id") or state["preview_turn"] >= turn:
        return None, "Show a fresh preview and wait for a reply."
    if not is_yes(message):
        return None, "Please confirm with a clear yes."
    if state["warnings"] and state.get("asked_again_turn", turn) >= turn:
        state["asked_again_turn"] = turn
        return None, "This order has warnings (" + ", ".join(state["warnings"]) + "). Confirm again?"
    return {"confirmation_id": state["preview_id"], "acknowledged_warnings": state["warnings"]}, ""


def mentioned_allergens(message):
    from .guards import ALIASES
    text = message.lower()
    if re.search(r"allerg|intoleran|avoid|without|\bno\b|free of|-free|\bmat\b", text):
        return [w for w in (*ALIASES, "nut", "nuts") if re.search(rf"\b{w}\b", text)]
    return []
