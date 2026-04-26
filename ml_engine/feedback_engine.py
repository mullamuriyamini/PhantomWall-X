import json
import os
from collections import Counter

SESSIONS_FILE = "telemetry/sessions.json"
POLICY_FILE = "telemetry/deception_policy.json"

def load_sessions():
    sessions = []
    if not os.path.exists(SESSIONS_FILE):
        return sessions

    with open(SESSIONS_FILE) as f:
        for line in f:
            try:
                sessions.append(json.loads(line))
            except:
                pass
    return sessions

def generate_policy(sessions):
    skills = Counter()
    phases = Counter()
    avg_suspicion = 0

    for s in sessions:
        skills[s["skill"]] += 1
        for p in s.get("phases", []):
            phases[p] += 1
        avg_suspicion += s["suspicion"]

    if sessions:
        avg_suspicion /= len(sessions)

    policy = {
        "auto_generated": True,
        "session_count": len(sessions),
        "dominant_skill": skills.most_common(1)[0][0] if skills else "LOW",
        "frequent_attack_phases": [p for p, _ in phases.most_common(3)],
        "avg_suspicion": round(avg_suspicion, 2),
        "deception_strategy": {}
    }

    # Decision logic (THIS IS THE FEEDBACK)
    if policy["dominant_skill"] == "HIGH" or avg_suspicion > 8:
        policy["deception_strategy"] = {
            "filesystem_depth": 3,
            "early_honeytokens": True,
            "simulate_lateral": True
        }
    elif policy["dominant_skill"] == "MEDIUM":
        policy["deception_strategy"] = {
            "filesystem_depth": 2,
            "early_honeytokens": False,
            "simulate_lateral": True
        }
    else:
        policy["deception_strategy"] = {
            "filesystem_depth": 1,
            "early_honeytokens": False,
            "simulate_lateral": False
        }

    return policy

def save_policy(policy):
    with open(POLICY_FILE, "w") as f:
        json.dump(policy, f, indent=2)

    print("[+] Deception policy updated")
    print(json.dumps(policy, indent=2))

if __name__ == "__main__":
    sessions = load_sessions()
    policy = generate_policy(sessions)
    save_policy(policy)
