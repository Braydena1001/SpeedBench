import psutil


PROCESS_ROLES = {
    "browser": {
        "names": {
            "chrome", "msedge", "firefox", "brave", "opera", "vivaldi",
        },
        "description": (
            "Web browser; tabs, extensions, cached pages, and site isolation "
            "can contribute to memory use."
        ),
        "close_advice": (
            "Optional app; close it when you no longer need its tabs or "
            "downloads."
        ),
    },
    "communication": {
        "names": {
            "discord", "teams", "ms-teams", "slack", "zoom", "webex",
            "telegram", "whatsapp",
        },
        "description": (
            "Communication app; chat history, calls, media, and background "
            "features can contribute to memory use."
        ),
        "close_advice": (
            "Optional app; close it only when you're done with calls and "
            "don't need background notifications."
        ),
    },
    "developer tool": {
        "names": {
            "code", "devenv", "pycharm64", "idea64", "rider64",
        },
        "description": (
            "Developer tool; open projects, indexes, and extensions can "
            "contribute to memory use."
        ),
        "close_advice": (
            "Optional app; save your work and stop active tasks before "
            "closing it."
        ),
    },
    "developer runtime": {
        "names": {"node", "python", "pythonw"},
        "description": (
            "Developer runtime; running code, including data or build jobs, "
            "can contribute to memory use."
        ),
        "close_advice": (
            "Close only after its script or job is finished; stopping it "
            "may interrupt work."
        ),
    },
    "game": {
        "names": {
            "robloxplayerbeta", "fortniteclient-win64-shipping",
            "cs2", "valorant-win64-shipping",
        },
        "description": (
            "Game; loaded levels, textures, and other assets can contribute "
            "to memory use."
        ),
        "close_advice": (
            "Optional app; save your progress before closing to avoid losing it."
        ),
    },
    "Windows memory compression": {
        "names": {"memory compression"},
        "description": (
            "Windows Memory Compression keeps some pages compressed in RAM "
            "to reduce paging to disk; its working set is not a typical "
            "application allocation."
        ),
        "close_advice": "Do not close; this is a Windows memory-management component.",
    },
    "Windows service host": {
        "names": {"svchost"},
        "description": (
            "Hosts one or more Windows background services; the process name "
            "alone cannot identify which hosted service accounts for its RAM."
        ),
        "close_advice": "Do not close; this may stop Windows services.",
    },
    "Windows Search": {
        "names": {"searchindexer"},
        "description": (
            "Indexes files for Windows Search; indexing activity or its "
            "search index can contribute to memory use."
        ),
        "close_advice": "Avoid closing; Windows manages this background service.",
    },
    "Windows component": {
        "names": {
            "system", "registry", "dwm", "explorer", "lsass", "services",
            "smss", "wininit", "csrss",
        },
        "description": (
            "Windows component; its working set can include operating-system "
            "services or cached system data."
        ),
        "close_advice": "Do not close; this may destabilize Windows.",
    },
    "security software": {
        "names": {"msmpeng", "nissrv"},
        "description": (
            "Windows security scanner; real-time or scheduled scanning can "
            "temporarily use additional memory."
        ),
        "close_advice": "Do not close; this could reduce security protection.",
    },
}


UNKNOWN_PROCESS_ADVICE = (
    "Unknown process; identify it before deciding whether it is safe to close."
)


def _get_process_role(name):
    executable_name = name.replace("\\", "/").rsplit("/", 1)[-1]
    normalized_name = executable_name.casefold()
    if normalized_name.endswith(".exe"):
        normalized_name = normalized_name[:-4]

    for role in PROCESS_ROLES.values():
        if normalized_name in role["names"]:
            return role
    return None


def describe_process_memory(name, memory_bytes, total_memory_bytes):
    role = _get_process_role(name)
    role_description = (
        role["description"]
        if role
        else (
            "Purpose is unknown from the process name alone; process-level "
            "memory data cannot identify which internal feature is using RAM."
        )
    )
    close_advice = role["close_advice"] if role else UNKNOWN_PROCESS_ADVICE

    memory_percent = (
        memory_bytes / total_memory_bytes * 100
        if total_memory_bytes > 0 else 0
    )
    return role_description, memory_percent, close_advice


def get_top_processes_by_memory(limit=20):
    processes = []
    inaccessible_count = 0
    total_memory_bytes = psutil.virtual_memory().total

    for process in psutil.process_iter(["pid", "name"]):
        try:
            info = process.info
            memory_bytes = process.memory_info().rss
        except psutil.AccessDenied:
            inaccessible_count += 1
            continue
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue

        description, memory_percent, close_advice = describe_process_memory(
            info.get("name") or "",
            memory_bytes,
            total_memory_bytes,
        )
        processes.append({
            "pid": info["pid"],
            "name": info.get("name") or "Unknown",
            "memory_bytes": memory_bytes,
            "memory_percent": memory_percent,
            "description": description,
            "close_advice": close_advice,
        })

    processes.sort(key=lambda process: process["memory_bytes"], reverse=True)
    return processes[:limit], inaccessible_count
