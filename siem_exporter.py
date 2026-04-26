import json
import os
from datetime import datetime

# ---------------- PATHS ----------------
SESSIONS_FILE = "telemetry/sessions.json"
SIEM_OUTPUT = "telemetry/siem_events.json"

os.makedirs("telemetry", exist_ok=True)

# ---------------- NORMALIZATION ----------------
def normalize_session(session):
    return {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "event_type": "honeypot.session",
        "source_ip": session.get("ip"),
        "session_id": session.get("session_id"),
        "risk_score": session.get("suspicion"),
        "risk_level": session.get("skill"),
        "duration_sec": session.get("duration"),
        "command_count": session.get("command_count"),
        "unique_commands": session.get("unique_commands"),
        "attack_phases": session.get("phases"),
        "lateral_movement": "LATERAL_MOVEMENT" in session.get("phases", []),
        "adaptive_profile": session.get("adaptive_profile"),
        "raw_sequence": session.get("sequence")
    }

# ---------------- EXPORT PROCESS ----------------
def export_to_siem():
    if not os.path.exists(SESSIONS_FILE):
        print("[!] No sessions.json found")
        return

    events = []

    with open(SESSIONS_FILE) as f:
        for line in f:
            try:
                session = json.loads(line)
                events.append(normalize_session(session))
            except json.JSONDecodeError:
                continue

    with open(SIEM_OUTPUT, "w") as f:
        json.dump(events, f, indent=2)

    print(f"[+] Exported {len(events)} SIEM events → {SIEM_OUTPUT}")

if __name__ == "__main__":
    export_to_siem()
