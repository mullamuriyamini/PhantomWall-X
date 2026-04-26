import socket
import threading
import paramiko
import uuid
import os
import json
import random
import time
from datetime import datetime, timedelta
# ---------------- LOG DIRECTORY ----------------
LOG_DIR = "telemetry"
os.makedirs(LOG_DIR, exist_ok=True)

CREDENTIALS_LOG = os.path.join(LOG_DIR, "credentials.log")
COMMANDS_LOG = os.path.join(LOG_DIR, "commands.log")
SESSIONS_LOG = os.path.join(LOG_DIR, "sessions.json")
ML_PREDICTION_FILE = "telemetry/predictions.json"

# ---------------- SSH HOST KEY ----------------
KEY_PATH = "host_key.pem"
if os.path.exists(KEY_PATH):
    HOST_KEY = paramiko.RSAKey(filename=KEY_PATH)
else:
    HOST_KEY = paramiko.RSAKey.generate(2048)
    HOST_KEY.write_private_key_file(KEY_PATH)

# --------------- PORTS --------------------
PORTS = [2222, 2200, 2022, 8022]

SERVER_PROFILES = {
    22: {
        "name": "Production Server",
        "banner": "Ubuntu 22.04 LTS (Production)\n$ ",
        "risk_multiplier": 1
    },
    2200: {
        "name": "Development Server",
        "banner": "Ubuntu Dev Server 20.04\n$ ",
        "risk_multiplier": 1.2
    },
    2022: {
        "name": "Legacy Server",
        "banner": "Ubuntu 16.04 (Legacy)\n$ ",
        "risk_multiplier": 1.5
    },
    2222: {
        "name": "Misconfigured Server",
        "banner": "Ubuntu 20.04 (Misconfigured)\n$ ",
        "risk_multiplier": 1.3
    },
    8022: {
        "name": "Container Instance",
        "banner": "Docker Container Environment\n$ ",
        "risk_multiplier": 0.8
    }
}

SERVER_FILESYSTEMS = {

    2222: {   # Misconfigured Server (Web server)
        "fs": {
            "/": ["etc", "var", "home"],
            "/etc": ["passwd", "shadow", "apache2"],
            "/home": ["ubuntu"],
            "/home/ubuntu": ["notes.txt"],
            "/var": ["log", "www"],
            "/var/www": ["config.php", "index.php"]
        },
        "files": {
            "/etc/passwd":
            "root:x:0:0:root:/root:/bin/bash\n"
            "ubuntu:x:1000:1000::/home/ubuntu:/bin/bash\n",

            "/var/www/config.php":
            "<?php\n$db_user='admin';\n$db_pass='Admin@123';\n?>\n",

            "/home/ubuntu/notes.txt":
            "TODO: fix apache config\n"
        }
    },

    2200: {   # Development Server
        "fs": {
            "/": ["home", "projects"],
            "/home": ["dev"],
            "/home/dev": [".ssh", "app.py", "requirements.txt"],
            "/home/dev/.ssh": ["id_rsa"]
        },
        "files": {
            "/home/dev/app.py":
            "print('Development build running')\n",

            "/home/dev/requirements.txt":
            "flask\nrequests\nnumpy\n",

            "/home/dev/.ssh/id_rsa":
            "-----BEGIN RSA PRIVATE KEY-----\nDEVKEY\n-----END RSA PRIVATE KEY-----\n"
        }
    },

    2022: {   # Legacy Server
        "fs": {
            "/": ["etc", "home"],
            "/etc": ["passwd", "shadow"],
            "/home": ["admin"],
            "/home/admin": ["backup.sh"]
        },
        "files": {
            "/etc/passwd":
            "root:x:0:0:root:/root:/bin/bash\n"
            "admin:x:1001:1001::/home/admin:/bin/bash\n",

            "/home/admin/backup.sh":
            "#!/bin/bash\n tar -czf backup.tar.gz /etc\n"
        }
    },

    8022: {   # Container instance
        "fs": {
            "/": ["app"],
            "/app": ["server.js", "package.json"]
        },
        "files": {
            "/app/server.js":
            "console.log('Container service running');",

            "/app/package.json":
            '{ "name": "container-app", "version": "1.0.0" }'
        }
    }
}

# ---------------- FAKE FILESYSTEM ----------------
FAKE_FS = {
    "/": ["etc", "home", "var", "opt"],
    "/etc": ["passwd", "shadow", "hosts", "cron.d"],
    "/etc/cron.d": ["backup", "sys_update"],
    "/home": ["ubuntu", "dev", "admin"],
    "/home/ubuntu": ["notes.txt"],
    "/home/dev": [".ssh", "projects"],
    "/home/dev/.ssh": ["id_rsa", "authorized_keys"],
    "/home/admin": [".ssh"],
    "/home/admin/.ssh": ["authorized_keys"],
    "/var": ["log", "www"],
    "/var/log": ["auth.log", "syslog"],
    "/var/www": ["config.php"],
    "/opt": ["monitoring"]
}

FAKE_FILES = {
    "/etc/passwd":
        "root:x:0:0:root:/root:/bin/bash\n"
        "admin:x:1001:1001::/home/admin:/bin/bash\n"
        "dev:x:1002:1002::/home/dev:/bin/bash\n"
        "ubuntu:x:1000:1000::/home/ubuntu:/bin/bash\n",

    "/etc/shadow": "root:*:19456:0:99999:7:::\n",

    "/some/file/path": "ls\ncd /var/www\nnano config.php\nsystemctl restart apache2\n",

    "/home/ubuntu/notes.txt":
        "TODO:\n- rotate ssh keys\n- remove test credentials\n",

    "/home/dev/.ssh/id_rsa":
        "-----BEGIN RSA PRIVATE KEY-----\nFAKEDEVKEY\n-----END RSA PRIVATE KEY-----\n",

    "/home/dev/.ssh/authorized_keys":
        "ssh-rsa AAAAB3NzaFakeDevKey\n",

    "/home/admin/.ssh/authorized_keys":
        "ssh-rsa AAAAB3NzaFakeAdminKey\n",

    "/etc/cron.d/backup":
        "0 2 * * * root /opt/monitoring/backup.sh\n",

    "/var/www/config.php":
        "<?php\n$db_user='admin';\n$db_pass='Admin@123';\n?>\n",

    "/var/log/auth.log":
        "Accepted password for admin from 10.0.0.8\n",

    "/var/log/syslog":
        "System startup completed\n"
}
# Make config.php look realistic in size
FAKE_FILES["/var/www/config.php"] += "\n" + ("#" * 300)

FAKE_INTERNAL_HOSTS = {
    "10.0.0.12": "finance-db",
    "10.0.0.21": "hr-server",
    "192.168.10.5": "backup-node"
}
FAKE_BOOT_TIME = datetime.now() - timedelta(days=3, hours=5)

# ---------------- WRITE ILLUSION ----------------

def is_write_operation(cmd):
    return any(x in cmd for x in [">", ">>", "nano ", "vi "])

# ---------------- ML SKILL LOOKUP ----------------
def get_live_skill(session_id):
    if not os.path.exists(ML_PREDICTION_FILE):
        return None
    try:
        with open(ML_PREDICTION_FILE) as f:
            for line in f:
                data = json.loads(line)
                if data.get("session_id") == session_id:
                    return data.get("skill")
    except:
        pass
    return None

# ---------------- CLASSIFICATION ----------------
def classify_attacker(score):
    if score >= 10:
        return "HIGH"
    elif score >= 5:
        return "MEDIUM"
    return "LOW"

def detect_phase(cmd):
    if cmd.startswith("ssh "):
        return "LATERAL_MOVEMENT"
    if "nmap" in cmd or "netstat" in cmd:
        return "NETWORK_RECON"
    if cmd.startswith(("ls", "pwd", "whoami")):
        return "RECON"
    if cmd.startswith("cd"):
        return "DISCOVERY"
    if "passwd" in cmd or "shadow" in cmd:
        return "CREDENTIAL_ACCESS"
    if any(x in cmd for x in ["sudo", "chmod", "chown"]):
        return "PRIV_ESC_ATTEMPT"
    return "OTHER"

def update_session_live(server):
    session = {
        "session_id": server.session_id,
        "ip": server.client_ip,
        "suspicion": server.suspicion,
        "skill": classify_attacker(server.suspicion),
        "commands": server.commands,
        "phases": list(set(server.phases)),
        "duration": (datetime.now() - server.start_time).seconds,
        "command_count": len(server.commands),
        "port": server.port,
        "server_type": SERVER_PROFILES[server.port]["name"]
    }

    # overwrite instead of append (for live updates)
    sessions = []

    if os.path.exists(SESSIONS_LOG):
        with open(SESSIONS_LOG) as f:
            for line in f:
                try:
                    data = json.loads(line)
                    if data["session_id"] != server.session_id:
                        sessions.append(data)
                except:
                    pass

    sessions.append(session)

    with open(SESSIONS_LOG, "w") as f:
        for s in sessions:
            f.write(json.dumps(s) + "\n")
    
    if not os.path.exists(SESSIONS_LOG):
        with open(SESSIONS_LOG, "w") as f:
            pass

# ---------------- SSH SERVER ----------------
class HoneypotSSH(paramiko.ServerInterface):
    def __init__(self, client_ip, port):
        self.client_ip = client_ip
        self.port = port
        self.cwd = "/"
        self.session_id = str(uuid.uuid4())
        self.start_time = datetime.now()
        self.commands = []
        self.phases = []
        self.suspicion = 0
        self.awaiting_sudo_password = False
        self.sudo_attempts = 0
        profile_fs = SERVER_FILESYSTEMS.get(port)

        if profile_fs:
            self.fake_fs = profile_fs["fs"]
            self.fake_files = profile_fs["files"]
        else:
            self.fake_fs = FAKE_FS
            self.fake_files = FAKE_FILES

    def check_auth_password(self, username, password):
        with open(CREDENTIALS_LOG, "a") as f:
            f.write(f"{datetime.now()} | {self.client_ip} | {username}:{password}\n")
        return paramiko.AUTH_SUCCESSFUL

    def get_allowed_auths(self, username):
        return "password"

    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_shell_request(self, channel):
        return True


# ---------------- UTIL ----------------
def resolve_path(cwd, path):
    if path.startswith("/"):
        full = path
    else:
        full = cwd.rstrip("/") + "/" + path

    # Normalize manually for Linux style
    parts = []
    for p in full.split("/"):
        if p == "" or p == ".":
            continue
        if p == "..":
            if parts:
                parts.pop()
        else:
            parts.append(p)

    return "/" + "/".join(parts)

def deception_depth(server):
    skill = get_live_skill(server.session_id)
    if skill == "HIGH":
        return 4
    if skill == "MEDIUM":
        return 3
    if skill == "LOW":
        return 1
    return 3 if server.suspicion >= 10 else 2 if server.suspicion >= 5 else 1

# ---------------- COMMAND HANDLER ----------------
def handle_command(cmd, server):
    time.sleep(random.uniform(0.3, 1.2))
    phase = detect_phase(cmd)
    server.phases.append(phase)
    server.commands.append(cmd)
    # ---- SUDO HANDLING ----
    try:
        if server.awaiting_sudo_password:
            server.awaiting_sudo_password = False
            server.sudo_attempts += 1
            server.suspicion += 3
            if server.sudo_attempts >= 3:
                server.suspicion += 5

            with open(COMMANDS_LOG, "a") as f:
                f.write(f"{datetime.now()} | {server.client_ip} | SUDO_PASSWORD_ATTEMPT | {cmd}\n")
            return "Sorry, try again.\n"

        if cmd.startswith("sudo"):
            server.awaiting_sudo_password = True
            return "[sudo] password for ubuntu: "
        
        if cmd.startswith("ps"):
            return (
                "root       1  0.0  0.1  22568  4108 ?        Ss   10:01   0:01 /sbin/init\n"
                "root     402  0.0  0.2  35244  5300 ?        Ssl  10:02   0:00 /usr/sbin/cron\n"
                "ubuntu   918  0.0  0.1  11824  2504 pts/0    Ss   10:10   0:00 -bash\n"
            )

        if cmd.startswith("top"):
            return (
                "top - 15:10:01 up 2 days,  3:22,  1 user\n"
                "Tasks: 102 total,   1 running, 101 sleeping\n"
                "%Cpu(s):  2.3 us,  0.5 sy, 97.0 id\n"
            )
        if cmd.startswith("netstat"):
            return (
                "tcp  0  0 0.0.0.0:22   0.0.0.0:*  LISTEN\n"
                "tcp  0  0 0.0.0.0:80   0.0.0.0:*  LISTEN\n"
                "tcp  0  0 0.0.0.0:66   0.0.0.0:*  LISTEN\n"
                "tcp  0  0 0.0.0.0:54   0.0.0.0:*  LISTEN\n"
            )

        if cmd.startswith("ifconfig") or cmd.startswith("ip addr"):
            return "eth0: inet 192.168.1.39  netmask 255.255.255.0\n"

        if cmd.startswith("touch "):
            file = cmd.split(" ", 1)[1]
            path = resolve_path(server.cwd, file)
            server.fake_files[path] = ""
            return ""

        with open(COMMANDS_LOG, "a") as f:
            f.write(f"{datetime.now()} | {server.client_ip} | {cmd}\n")

        if any(x in cmd for x in ["id_rsa", "authorized_keys", "config.php"]):
            server.suspicion += 3
        elif phase in ["CREDENTIAL_ACCESS", "PRIV_ESC_ATTEMPT"]:
            server.suspicion += 2
        else:
            server.suspicion += 1
        # Increase suspicion if attacker targets non-standard port
        if server.port == 22:
            server.suspicion += 2


        # -------- REAL WRITE SUPPORT --------
        if ">" in cmd:
            try:
                WRITABLE_DIRS = ["/home", "/tmp", "/var/www", "/"]

                # Handle >> first
                if ">>" in cmd:
                    parts = cmd.split(">>")
                    append = True
                else:
                    parts = cmd.split(">")
                    append = False

                if len(parts) != 2:
                    return "bash: syntax error\n"

                content = parts[0].replace("echo", "").strip().strip('"').strip("'")
                file = parts[1].strip()

                path = resolve_path(server.cwd, file)

                # Allow writing
                if any(path.startswith(d) for d in WRITABLE_DIRS):

                    if append:
                        server.fake_files[path] = server.fake_files.get(path, "") + content + "\n"
                    else:
                        server.fake_files[path] = content + "\n"

                    server.suspicion += 4

                    return "File saved successfully\n"

                else:
                    return "Permission denied\n"

            except:
                return "bash: syntax error\n"
        

    # -------- NORMAL COMMANDS --------
        if cmd == "pwd":
            return server.cwd + "\n"

    # -------- DYNAMIC LS --------
        if cmd.startswith("ls"):
            parts = cmd.split()

        # Determine target directory
            if len(parts) > 1 and not parts[1].startswith("-"):
                target = resolve_path(server.cwd, parts[1])
            else:
                target = server.cwd

            if target in server.fake_fs:
                output = ""

                # show . and ..
                output += "drwxr-xr-x 2 root root 4096 Oct 10 14:22 .\n"
                output += "drwxr-xr-x 5 root root 4096 Oct 10 14:20 ..\n"

                for item in server.fake_fs[target]:
                    full_path = target.rstrip("/") + "/" + item

                    if full_path in server.fake_files:
                        size = len(server.fake_files.get(full_path, ""))
                        output += f"-rw-r--r-- 1 root root {size} Oct 10 14:22 {item}\n"
                    else:
                        output += f"drwxr-xr-x 2 root root 4096 Oct 10 14:22 {item}\n"
                return output

            return "No such file or directory\n"
    
        if cmd == "sudo -l":
            server.suspicion += 2
            return (
                "Matching Defaults entries for ubuntu on this host:\n"
                "    env_reset, mail_badpass\n\n"
                "User ubuntu may run the following commands on this host:\n"
                "    (ALL : ALL) ALL\n"
            )

        if cmd.startswith("cd"):
            parts = cmd.split()

            # cd with no args → go to home
            if len(parts) == 1:
                server.cwd = "/home/ubuntu"
                return ""

            target = parts[1]

            # cd ..
            if target == "..":
                parent = os.path.dirname(server.cwd.rstrip("/"))
                server.cwd = parent if parent else "/"
                return ""

            # cd ~
            if target == "~":
                server.cwd = "/home/ubuntu"
                return ""

            # Absolute path
            if target.startswith("/"):
                new_path = resolve_path("/", target)
            else:
                new_path = resolve_path(server.cwd, target)

            if new_path in server.fake_fs:
                server.cwd = new_path
                return ""

            if new_path in server.fake_files:
                return "bash: cd: Not a directory\n"

            return "bash: cd: No such file or directory\n"

        if cmd.startswith("cat"):
            parts = cmd.split(" ", 1)
            if len(parts) < 2:
                return "cat: missing file operand\n"

            file = parts[1]
            path = resolve_path(server.cwd, file)

            # Dynamic auth.log behavior
            if path == "/var/log/auth.log":
                return (
                    "Oct 10 14:22:01 ubuntu sshd[540]: Accepted password for admin from 10.0.0.8\n"
                    f"Oct 10 14:25:14 ubuntu sshd[1023]: Failed password for root from {server.client_ip}\n"
                )

            return server.fake_files.get(path, "Permission denied\n")
        if cmd == "id":
            return "uid=1000(ubuntu) gid=1000(ubuntu) groups=1000(ubuntu),27(sudo)\n"

        if cmd == "uptime":
            delta = datetime.now() - FAKE_BOOT_TIME
            return f" up {delta.days} days, load average: 0.05, 0.02, 0.01\n"

        if cmd == "uname -a":
            return "Linux ubuntu 5.15.0-76-generic #83-Ubuntu SMP x86_64 GNU/Linux\n"

        if cmd == "df -h":
            return (
                "Filesystem      Size  Used Avail Use% Mounted on\n"
                "/dev/sda1        40G   12G   26G  32% /\n"
            )

        if cmd == "free -m":

            return (
                "              total        used        free\n"
                "Mem:           1992         654        1338\n"
            )


        if cmd == "whoami":
            return random.choice(["ubuntu", "dev"]) + "\n"

        if cmd.startswith("ssh "):
            for ip, name in FAKE_INTERNAL_HOSTS.items():
                if ip in cmd:
                    server.suspicion += 4
                    return f"Connecting to {name} ({ip})...\nPermission denied (publickey).\n"  

        return "command not found\n"
    finally:
        update_session_live(server)


# ---------------- CLIENT HANDLER ----------------
def handle_client(client, addr, port):
    transport = paramiko.Transport(client)
    transport.add_server_key(HOST_KEY)

    chan = None
    server = HoneypotSSH(addr[0], port)

    try:
        transport.start_server(server=server)
        chan = transport.accept(20)
        if not chan:
            return

        # -------- Port-Based Banner --------
        profile = SERVER_PROFILES.get(port, SERVER_PROFILES[2222])
        chan.send(profile["banner"].encode())

        buffer = ""

        while True:
            data = chan.recv(1024)
            if not data:
                break

            buffer += data.decode(errors="ignore")

            if "\n" not in buffer:
                continue

            cmd, buffer = buffer.split("\n", 1)
            cmd = cmd.strip()

            if cmd in ["exit", "logout"]:
                break

            response = handle_command(cmd, server)
            chan.send(response.encode() + b"$ ")

    finally:
        print("Saving session log...")
        adjusted_score = int(server.suspicion * SERVER_PROFILES[server.port]["risk_multiplier"])
        session = {
            "session_id": server.session_id,
            "ip": server.client_ip,
            "port": server.port,
            "server_type": SERVER_PROFILES[server.port]["name"],  # 🔥 NEW
            "duration": (datetime.now() - server.start_time).seconds,
            "suspicion": adjusted_score,
            "skill": classify_attacker(adjusted_score),
            "command_count": len(server.commands),
            "commands": server.commands,
            "phases": list(dict.fromkeys(server.phases)),
        }
        print("[SESSION LOGGED]", session)

        if chan:
            chan.close()
        transport.close()

# ---------------- START ----------------
def start_listener(port):
    sock = socket.socket()
    sock.bind(("0.0.0.0", port))
    sock.listen(100)
    print(f"[+] SSH Honeypot running on port {port}")

    while True:
        client, addr = sock.accept()
        threading.Thread(
            target=handle_client,
            args=(client, addr, port),
            daemon=True
        ).start()


def start_honeypot():
    for port in PORTS:
        threading.Thread(
            target=start_listener,
            args=(port,),
            daemon=True
        ).start()

    print("[+] Multi-Port Honeypot Active")

    while True:
        time.sleep(1)

if __name__ == "__main__":
    start_honeypot()
