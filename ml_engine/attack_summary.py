import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "..", "ssh_honeypot", "sessions.json")

def summarize_phases(phases):
    descriptions = {
        "RECON": "performed reconnaissance to understand the system",
        "DISCOVERY": "navigated directories to explore the environment",
        "CREDENTIAL_ACCESS": "attempted to access sensitive credential files",
        "PRIV_ESC_ATTEMPT": "showed intent to escalate privileges",
        "LATERAL_INTENT": "explored logs suggesting lateral movement",
        "OTHER": "executed miscellaneous commands"
    }

    return ", then ".join(descriptions.get(p, "did unknown activity") for p in phases)

def risk_statement(skill, suspicion):
    if skill == "HIGH":
        return "This behavior indicates a high-risk attacker with post-exploitation intent."
    if skill == "MEDIUM":
        return "This behavior suggests a human attacker performing system exploration."
    return "This activity is consistent with automated or low-skill attacks."

print("\n=== ATTACK SESSION SUMMARIES ===\n")

with open(DATA_FILE) as f:
    for line in f:
        session = json.loads(line)

        summary = (
            f"Session {session['session_id']} from IP {session['ip']} "
            f"lasted {session['duration']} seconds. "
            f"The attacker {summarize_phases(session['phases'])}. "
            f"{risk_statement(session['skill'], session['suspicion'])}"
        )

        print(summary)
        print("-" * 80)
