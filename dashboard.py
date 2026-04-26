import streamlit as st
import json
import os
import pandas as pd
from streamlit_autorefresh import st_autorefresh

# ---------------- CONFIG ----------------
SESSIONS_FILE = "honeypots/ssh/telemetry/sessions.json"

st.set_page_config(
    page_title="PhantomWall-X SOC Dashboard",
    layout="wide"
)

st.title("🛡️ PhantomWall-X — SOC Dashboard")
st.caption("Real-time Attack Monitoring & AI Profiling")
st.write("File exists:", os.path.exists(SESSIONS_FILE))

# ---------------- AUTO REFRESH ----------------
st_autorefresh(interval=5000, key="soc_refresh")

# ---------------- LOAD DATA ----------------
if not os.path.exists(SESSIONS_FILE):
    st.error("No telemetry data found. Run backend and generate activity.")
    st.stop()

sessions = []

try:
    with open(SESSIONS_FILE) as f:
        for line in f:
            try:
                sessions.append(json.loads(line))
            except:
                pass
except:
    st.warning("File is being updated... please wait")
    st.stop()

if not sessions:
    st.warning("No sessions recorded yet.")
    st.stop()

df = pd.DataFrame(sessions)

# ---------------- SAFE COLUMN HANDLING ----------------
def safe_col(col, default=0):
    return df[col] if col in df else pd.Series([default]*len(df))

# ---------------- SORT ----------------
if "duration" in df:
    df = df.sort_values(by="duration", ascending=False)

# ---------------- BASIC METRICS ----------------
col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Sessions", len(df))
col2.metric("Unique IPs", df["ip"].nunique() if "ip" in df else 0)
col3.metric("High Risk Sessions", (df["skill"] == "HIGH").sum() if "skill" in df else 0)
col4.metric("Avg Suspicion", round(df["suspicion"].mean(), 2) if "suspicion" in df else 0)

st.divider()

# ---------------- SESSION TABLE ----------------
st.subheader("📋 Attacker Sessions")

display_columns = [
    "session_id",
    "ip",
    "port",
    "server_type",
    "skill",
    "suspicion",
    "duration",
    "command_count"
]

available_columns = [col for col in display_columns if col in df.columns]

st.dataframe(df[available_columns], use_container_width=True)

st.divider()

# ---------------- CHARTS ----------------
colA, colB = st.columns(2)

with colA:
    st.subheader("📊 Attacker Skill Distribution")
    if "skill" in df:
        st.bar_chart(df["skill"].value_counts())
    else:
        st.info("Skill data not available")

with colB:
    st.subheader("🌐 Attacks by Server Type")
    if "server_type" in df:
        st.bar_chart(df["server_type"].value_counts())
    else:
        st.info("Server type data not available")

st.divider()

# ---------------- PORT DISTRIBUTION ----------------
st.subheader("🚪 Port Attack Distribution")

if "port" in df:
    st.bar_chart(df["port"].value_counts().sort_index())
else:
    st.info("Port data not available")

st.divider()

# ---------------- TOP IPS ----------------
st.subheader("⚡ Top Attacking IPs")

if "ip" in df:
    st.bar_chart(df["ip"].value_counts().head(10))

st.divider()

# ---------------- TIMELINE ----------------
st.subheader("⏱️ Attack Timeline")

if "duration" in df:
    st.line_chart(df["duration"])

st.divider()

# ---------------- SESSION DRILLDOWN ----------------
st.subheader("🔍 Session Details")

if "session_id" not in df:
    st.warning("Session data missing")
    st.stop()

session_ids = df["session_id"].tolist()
selected_session = st.selectbox("Select Session ID", session_ids)

filtered = df[df["session_id"] == selected_session]

if filtered.empty:
    st.warning("Session not found")
    st.stop()

session = filtered.iloc[0]

# ---------------- SESSION INFO ----------------
st.write("**Attacker IP:**", session.get("ip", "N/A"))
st.write("**Port Attacked:**", session.get("port", "N/A"))
st.write("**Server Type:**", session.get("server_type", "N/A"))

# 🔥 COLOR BASED RISK
skill = session.get("skill", "UNKNOWN")

if skill == "HIGH":
    st.error(f"🔥 {skill}")
elif skill == "MEDIUM":
    st.warning(f"⚠️ {skill}")
else:
    st.success(f"✅ {skill}")

st.write("**Suspicion Score:**", session.get("suspicion", 0))
st.write("**Duration (sec):**", session.get("duration", 0))
st.write("**Commands Executed:**", session.get("command_count", 0))
st.write("**Attack Phases:**", session.get("phases", []))

# ---------------- COMMAND VIEW ----------------
st.markdown("### 🧾 Command Sequence")

commands = session.get("commands", [])

if commands:
    st.code("\n".join(commands), language="bash")
    st.write("**Last Command:**", commands[-1])
else:
    st.info("No commands recorded for this session.")