import json
import os
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "..", "ssh_honeypot", "sessions.json")

transitions = defaultdict(lambda: defaultdict(int))

# ---------------- BUILD TRANSITION MODEL ----------------
with open(DATA_FILE) as f:
    for line in f:
        session = json.loads(line)
        phases = session["phases"]

        for i in range(len(phases) - 1):
            current = phases[i]
            nxt = phases[i + 1]
            transitions[current][nxt] += 1

# ---------------- PREDICTION FUNCTION ----------------
def predict_next_phase(current_phase):
    if current_phase not in transitions:
        return "UNKNOWN"

    next_phases = transitions[current_phase]
    return max(next_phases, key=next_phases.get)

# ---------------- TEST OUTPUT ----------------
print("\n=== NEXT ATTACK PHASE PREDICTION ===\n")

for phase in transitions:
    print(
        f"After {phase} → "
        f"Predicted next: {predict_next_phase(phase)}"
    )
