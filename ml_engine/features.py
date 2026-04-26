import json

CREDENTIAL_KEYWORDS = ["passwd", "shadow", "id_rsa", "authorized_keys", "config.php"]
PRIV_KEYWORDS = ["sudo", "chmod", "chown"]

def extract_features(session):
    commands = session.get("sequence", [])

    credential_focus = sum(
        1 for c in commands if any(k in c for k in CREDENTIAL_KEYWORDS)
    )
    priv_attempts = sum(
        1 for c in commands if any(k in c for k in PRIV_KEYWORDS)
    )

    return {
        "duration": session.get("duration", 0),
        "command_count": session.get("command_count", 0),
        "unique_commands": session.get("unique_commands", 0),
        "suspicion": session.get("suspicion", 0),
        "phases_count": len(session.get("phases", [])),
        "credential_focus": credential_focus,
        "priv_attempts": priv_attempts
    }
