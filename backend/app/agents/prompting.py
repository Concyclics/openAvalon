from __future__ import annotations


def summarize_persona(persona: dict) -> str:
    style = persona.get("style", "balanced")
    aggression = persona.get("aggressiveness", 0.5)
    deception = persona.get("deception", 0.5)
    return f"style={style}, aggression={aggression}, deception={deception}"

