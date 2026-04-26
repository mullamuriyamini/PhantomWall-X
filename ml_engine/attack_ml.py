import json
from features import extract_features

SESSIONS_FILE = "../telemetry/sessions.json"

def classify_attacker(features):
    """
    Hybrid AI:
    - Rule-assisted ML logic
    - Deterministic
    - Explainable
    """

    score = 0

    score += min(features["command_count"], 20) * 0.5
    score += features["unique_commands"] * 1.2
    score += features["phases_count"] * 1.5
    score += features["credential_focus"] * 3
    score += features["priv_attempts"] * 4
    score += features["suspicion"] * 1.8
    score += min(features["duration"] / 30, 10)

    if score < 15:
        return "Script Kiddie", score
    elif score < 30:
        return "Curious Insider", score
    elif score < 50:
        return "Skilled Attacker", score
    else:
        return "Advanced Persistent Threat", score


def main():
    print("\n=== AI ATTACKER PROFILING REPORT ===\n")

    try:
        with open(SESSIONS_FILE) as f:
            sessions = [json.loads(line) for line in f]
    except FileNotFoundError:
        print("No sessions.json found yet.")
        return

    for s in sessions:
        features = extract_features(s)
        label, score = classify_attacker(features)

        print(f"Session ID : {s['session_id']}")
        print(f"IP         : {s['ip']}")
        print(f"Skill      : {label}")
        print(f"Risk Score : {round(score, 2)}")
        print(f"Phases     : {s['phases']}")
        print("-" * 40)


if __name__ == "__main__":
    main()
