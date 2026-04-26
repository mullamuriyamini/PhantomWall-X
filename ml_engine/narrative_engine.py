import json
from collections import Counter

SESSIONS_FILE = "../ssh_honeypot/sessions.json"
OUTPUT_FILE = "../telemetry/narratives.json"

PHASE_EXPLANATIONS = {
    "RECON": "performed initial reconnaissance to understand the system",
    "DISCOVERY": "explored directory structures and system layout",
    "CREDENTIAL_ACCESS": "attempted to access sensitive credential files",
    "PRIV_ESC_ATTEMPT": "attempted privilege escalation techniques",
    "LATERAL_MOVEMENT": "attempted to move laterally inside the network",
    "NETWORK_RECON": "scanned internal network components"
}

def generate_narrative(session):
    phases = session.get("phases", [])
    edits = session.get("file_edits", {})
    skill = session.get("skill", "UNKNOWN")
    duration = session.get("duration", 0)
    cmd_count = len(session.get("commands", []))

    narrative_parts = []

    # Phase-based narrative
    for phase in phases:
        if phase in PHASE_EXPLANATIONS:
            narrative_parts.append(PHASE_EXPLANATIONS[phase])

    # File tampering
    if edits:
        narrative_parts.append(
            f"modified {len(edits)} critical system file(s) indicating persistence attempts"
        )

    # Skill inference
    if skill == "HIGH":
        narrative_parts.append("demonstrated advanced attacker behavior")
    elif skill == "MEDIUM":
        narrative_parts.append("demonstrated intermediate attack skills")
    else:
        narrative_parts.append("exhibited basic probing behavior")

    narrative = (
        f"The attacker {', '.join(narrative_parts)}. "
        f"The session lasted {duration} seconds and involved {cmd_count} commands."
    )

    return narrative

def main():
    narratives = []

    with open(SESSIONS_FILE) as f:
        for line in f:
            session = json.loads(line)

            narratives.append({
                "session_id": session["session_id"],
                "ip": session["ip"],
                "skill": session["skill"],
                "narrative": generate_narrative(session)
            })

    with open(OUTPUT_FILE, "w") as f:
        json.dump(narratives, f, indent=2)

    print("[+] Attack narratives generated successfully")

if __name__ == "__main__":
    main()
