import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if sys.platform == "win32":
    # Active les sequences ANSI dans les terminaux Windows modernes.
    os.system("")


ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
LOCAL_AGENT = WORKSPACE / "local-agent" / "agent.mjs"
INSTAGRAM_CLOSER_ROOT = Path(r"C:\Users\pierr\Documents\Codex\2026-05-25\cr-e-une-ia-de-r")
INSTAGRAM_CLOSER_BOT = INSTAGRAM_CLOSER_ROOT / "instagram_inbox_bot.mjs"
CLOSER_CONTROL_PATH = INSTAGRAM_CLOSER_ROOT / "closer_control.json"
CLOSER_BACKGROUND_LOG = INSTAGRAM_CLOSER_ROOT / "instagram_closer_background.log"
STATE_PATH = ROOT / "cowork_local_state.json"
INSTAGRAM_CLOSER_MAX_REPLIES = int(os.environ.get("COWORK_CLOSER_MAX_REPLIES", "1"))
INSTAGRAM_CLOSER_MAX_SCROLLS = int(os.environ.get("COWORK_CLOSER_MAX_SCROLLS", "2"))
INSTAGRAM_CLOSER_SEND = os.environ.get("COWORK_CLOSER_SEND", "1").lower() not in {"0", "false", "no"}
RESET_CHROME_ON_FAIL = os.environ.get("COWORK_RESET_CHROME_ON_FAIL", "0").lower() in {"1", "true", "yes"}
LEAD_INSTAGRAM_CONTINUOUS = os.environ.get("COWORK_LEAD_INSTAGRAM_CONTINUOUS", "1").lower() not in {"0", "false", "no"}
CLOSER_AUTO_START = os.environ.get("COWORK_AUTO_START_CLOSER", "0").lower() not in {"0", "false", "no"}
CLOSER_PAUSE_TIMEOUT_SECONDS = int(os.environ.get("COWORK_CLOSER_PAUSE_TIMEOUT_SECONDS", "240"))
CLOSER_PAUSE_CHECK_SECONDS = int(os.environ.get("COWORK_CLOSER_PAUSE_CHECK_SECONDS", "5"))
VOICE_MODEL = None
COLOR = sys.stdout.isatty()
COCKPIT_WIDTH = 74


def color(text: str, code: str) -> str:
    if not COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def status(label: str, message: str, code: str = "36") -> None:
    print(f"{color(label, f'1;{code}')} {message}", flush=True)


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"instagram_dm_completed": 0, "last_campaign_task": ""}
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"instagram_dm_completed": 0, "last_campaign_task": ""}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_iso_timestamp(value: str) -> float:
    if not value:
        return 0.0
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def load_closer_control() -> dict:
    if not CLOSER_CONTROL_PATH.exists():
        return {}
    try:
        return json.loads(CLOSER_CONTROL_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def mark_closer_idle(reason: str = "manual_stop") -> None:
    payload = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "pid": 0,
        "status": "stopped",
        "reason": reason,
        "pauseDm": False,
        "pauseUntil": "",
        "candidateCount": 0,
        "sent": 0,
        "processed": 0,
        "thread": "",
        "sendMode": "",
        "detail": "",
    }
    CLOSER_CONTROL_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def closer_pause_active(control: dict) -> tuple[bool, float]:
    if not control or not control.get("pauseDm"):
        return False, 0.0
    now = time.time()
    pause_until = parse_iso_timestamp(str(control.get("pauseUntil") or ""))
    if closer_requires_strict_wait(control):
        return True, max(pause_until, now + CLOSER_PAUSE_CHECK_SECONDS)
    if pause_until > now:
        return True, pause_until
    updated_at = parse_iso_timestamp(str(control.get("updatedAt") or ""))
    if updated_at and now - updated_at < CLOSER_PAUSE_TIMEOUT_SECONDS:
        return True, updated_at + CLOSER_PAUSE_TIMEOUT_SECONDS
    return False, pause_until


def closer_requires_strict_wait(control: dict) -> bool:
    haystack = " ".join(
        str(control.get(key) or "")
        for key in ("status", "reason", "detail")
    ).lower()
    return any(token in haystack for token in (
        "audit",
        "gmail",
        "free_audit",
        "send_free_audit",
        "generating_and_sending_free_audit",
        "pending_gmail_blocked",
    ))


def process_is_running(pid: int) -> bool:
    if not pid:
        return False
    result = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    return str(pid) in result.stdout


def closer_args(watch: bool = True, target: str = "") -> list[str]:
    args = []
    if target:
        args.extend(["--target", target])
    if watch:
        args.extend(["--watch", "--runs", "999999", "--interval-ms", "5000"])
    else:
        args.extend(["--runs", "1", "--interval-ms", "5000"])
    args.extend([
        "--max-replies",
        "1" if target else str(INSTAGRAM_CLOSER_MAX_REPLIES),
        "--max-scrolls",
        str(INSTAGRAM_CLOSER_MAX_SCROLLS),
        "--show-threads",
        "--debug-inbox",
    ])
    if INSTAGRAM_CLOSER_SEND:
        args.append("--send")
    return args


def ensure_background_closer(force: bool = False) -> None:
    if not force and not CLOSER_AUTO_START:
        return
    state = load_state()
    pid = int(state.get("closer_background_pid") or 0)
    if process_is_running(pid):
        return
    if not INSTAGRAM_CLOSER_BOT.exists():
        status("[instagram]", f"Bot introuvable: {INSTAGRAM_CLOSER_ROOT}", "31")
        return
    CLOSER_BACKGROUND_LOG.parent.mkdir(parents=True, exist_ok=True)
    log = CLOSER_BACKGROUND_LOG.open("a", encoding="utf-8")
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    process = subprocess.Popen(
        ["node", str(INSTAGRAM_CLOSER_BOT), *closer_args(watch=True)],
        cwd=str(INSTAGRAM_CLOSER_ROOT),
        stdout=log,
        stderr=log,
        stdin=subprocess.DEVNULL,
        text=True,
        creationflags=flags,
    )
    state["closer_background_pid"] = process.pid
    state["closer_background_started_at"] = datetime.now(timezone.utc).isoformat()
    save_state(state)
    status("[instagram]", f"Closer en fond demarre (PID {process.pid}). Log: {CLOSER_BACKGROUND_LOG}", "32")


def stop_background_closer() -> None:
    state = load_state()
    pid = int(state.get("closer_background_pid") or 0)
    if not pid or not process_is_running(pid):
        state["closer_background_pid"] = 0
        state["closer_background_stopped_at"] = datetime.now(timezone.utc).isoformat()
        save_state(state)
        mark_closer_idle("manual_stop_no_active_pid")
        status("[instagram]", "Aucun closer en fond actif connu.", "33")
        return
    subprocess.run(["taskkill", "/PID", str(pid), "/F", "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state["closer_background_pid"] = 0
    state["closer_background_stopped_at"] = datetime.now(timezone.utc).isoformat()
    save_state(state)
    mark_closer_idle("manual_stop")
    status("[instagram]", f"Closer en fond arrete (PID {pid}).", "32")


def print_header() -> None:
    border = "+----------------------------------------------------------------------------+"
    print()
    print(color(border, "36"))
    title = "COWORK LOCAL VISION :: TERMINAL CONTROL"
    padding = " " * max(0, COCKPIT_WIDTH - len(title))
    print(f"{color('|', '36')} {color('COWORK LOCAL VISION', '1;36')} {color(':: TERMINAL CONTROL', '90')}{padding} {color('|', '36')}")
    print(color(border, "36"))
    rows = [
        ("STATUS", "READY / local-first / human validation", "32"),
        ("ENGINE", "Node agent + Chrome + Ollama", "35"),
        ("MEMORY", "screenshots / logs / commandes lead et setting separees", "36"),
        ("COMMANDS", "lead instagram  setting  /setting-stop  /quit", "90"),
    ]
    for label, value, code in rows:
        left = label.upper().ljust(12)
        right = str(value)[: COCKPIT_WIDTH - 13].ljust(COCKPIT_WIDTH - 13)
        print(f"{color('|', '36')} {color(left, f'1;{code}')} {right} {color('|', '36')}")
    print(color(border, "36"))


def prompt_text(vocal: bool = False) -> str:
    if vocal:
        return color("\ncowork@voice> ", "1;35")
    return color("\ncowork@local> ", "1;36")


async def run_browser_use_task(task: str, max_steps: int, vision: bool) -> None:
    from run_browser_use import run_task

    await run_task(task, max_steps=max_steps, vision=vision)


def is_instagram_dm_task(task: str) -> bool:
    lower = task.lower()
    return lower.startswith("lead instagram") or ("instagram" in lower and any(
        word in lower for word in ("envoie", "envoyer", "prepare", "prépare", "dm", "message")
    ))


def is_deterministic_browser_task(task: str) -> bool:
    lower = task.lower()
    if is_instagram_dm_task(task):
        return True
    simple_starts = (
        "ouvre ",
        "va sur ",
        "lis ",
        "observe",
        "resume",
        "résume",
        "titre",
        "clique ",
        "clic ",
        "ecris ",
        "écris ",
        "tape ",
        "appuie ",
    )
    return lower.startswith(simple_starts) or " ouvre " in lower


def run_deterministic_task(task: str, extra_env: dict[str, str] | None = None) -> int:
    status("[route]", "Moteur direct detecte.", "36")
    status("[agent]", "J'utilise le moteur local rapide et stable.", "32")
    command = ["node", str(LOCAL_AGENT), "--once", task]
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(command, cwd=str(LOCAL_AGENT.parent), text=True, env=env)
    return completed.returncode


def reset_chrome() -> None:
    status("[chrome]", "Reset Chrome local...", "33")
    subprocess.run(["taskkill", "/IM", "chrome.exe", "/F", "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", "Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(20):
        time.sleep(0.3)
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq chrome.exe"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        if "chrome.exe" not in result.stdout.lower():
            break


def run_lead_instagram_task(task: str) -> int:
    status("[lead]", "Commande lead Instagram: recherche de lead + DM uniquement.", "36")
    status("[separation]", "Le setting/closing ne sera pas lance automatiquement.", "90")
    lead_env = {
        "LOCAL_AGENT_LEAD_CONTINUOUS": "1" if LEAD_INSTAGRAM_CONTINUOUS else "0",
        "LOCAL_AGENT_MAX_QUALIFIED_LEADS": os.environ.get("LOCAL_AGENT_MAX_QUALIFIED_LEADS", "6"),
        "LOCAL_AGENT_RETRY_MS": os.environ.get("LOCAL_AGENT_RETRY_MS", "2500"),
    }
    if LEAD_INSTAGRAM_CONTINUOUS:
        status("[mass-dm]", "Session continue active: le bot cherche et envoie jusqu'a interruption.", "32")
    code = run_deterministic_task(task, extra_env=lead_env)
    if code == 0 or not RESET_CHROME_ON_FAIL:
        return code
    reset_chrome()
    return run_deterministic_task(task, extra_env=lead_env)


def run_instagram_closer(args: list[str]) -> int:
    if not INSTAGRAM_CLOSER_BOT.exists():
        status("[instagram]", f"Bot introuvable: {INSTAGRAM_CLOSER_ROOT}", "31")
        return 1
    command = ["node", str(INSTAGRAM_CLOSER_BOT), *args]
    status("[setting]", "Lancement setting Instagram: reponses + audits uniquement.", "36")
    status("[dossier]", str(INSTAGRAM_CLOSER_ROOT), "90")
    completed = subprocess.run(command, cwd=str(INSTAGRAM_CLOSER_ROOT), text=True)
    return completed.returncode


def note_instagram_dm_completed(task: str) -> None:
    state = load_state()
    state["last_campaign_task"] = task
    state["instagram_dm_completed"] = int(state.get("instagram_dm_completed", 0)) + 1
    count = state["instagram_dm_completed"]
    save_state(state)
    status("[compteur]", f"DM Cowork termines: {count}. Aucun lancement setting automatique.", "90")


def print_command_menu() -> None:
    status("[command]", "Commandes Cowork Local Vision:", "36")
    print("  /command                Affiche ce menu")
    print("  /help ou /aide          Affiche ce menu")
    print("  /vocal                  Active/desactive le mode vocal")
    print("  /texte ou /text         Quitte le mode vocal")
    print("  /quit                   Ferme Cowork Local Vision")
    print()
    status("[lead]", "Commande prospection Instagram:", "36")
    print("  lead instagram ...      Recherche des leads et envoie uniquement les DM froids")
    print('  lead instagram niche "coach sportif" message: "Salut [prenom], ..."')
    print()
    status("[setting]", "Commande setting Instagram:", "36")
    print(f"  setting                 Repond aux messages et cree/envoie les audits {'avec envoi' if INSTAGRAM_CLOSER_SEND else 'en dry-run'}")
    print("  setting <compte>        Lance setting sur une conversation cible")
    print("  /setting-bg             Demarre setting en fond permanent")
    print("  /setting-stop           Arrete setting en fond")
    print("  /setting-status         Affiche l'etat setting")
    print("  /setting-scan           Scanne une fois sans envoyer")
    print("  /setting-tests          Lance les tests du bot setting")
    print("  /instagram-help         Affiche les alias legacy")


def print_instagram_help() -> None:
    status("[setting]", "Commandes setting Instagram:", "36")
    print("  setting                 Repond aux messages et cree/envoie les audits")
    print("  setting <compte>        Lance setting sur une conversation cible")
    print("  /setting-bg             Demarre setting en fond permanent")
    print("  /setting-stop           Arrete setting en fond")
    print("  /setting-status         Affiche l'etat setting")
    print("  /setting-scan           Scanne une fois sans envoyer")
    print("  /setting-tests          Lance les tests du bot setting")
    print()
    status("[legacy]", "Alias conserves:", "90")
    print("  /instagram-closer       Alias de setting")
    print("  /instagram-closer-bg    Alias de /setting-bg")
    print("  /instagram-closer-stop  Alias de /setting-stop")
    print("  /instagram-status       Alias de /setting-status")
    print("  /instagram-scan         Alias de /setting-scan")
    print("  /command                Affiche toutes les commandes")


def run_cowork_command(task: str) -> bool:
    command = task.strip().lower()
    if command in {"/command", "/commands", "/help", "/aide"}:
        print_command_menu()
        return True
    if command == "/instagram-help":
        print_instagram_help()
        return True
    if command in {"/setting-bg", "setting bg", "setting background", "/instagram-closer-bg"}:
        ensure_background_closer(force=True)
        return True
    if command in {"/setting-stop", "setting stop", "stop setting", "/instagram-closer-stop"}:
        stop_background_closer()
        return True
    if command in {"/setting-status", "setting status", "/instagram-status"}:
        control = load_closer_control()
        if not control:
            status("[setting]", "Aucun etat setting disponible.", "33")
            return True
        active, pause_until = closer_pause_active(control)
        remaining = max(0, int(pause_until - time.time())) if active else 0
        status(
            "[setting]",
            f"status={control.get('status')} pauseDm={active} reste={remaining}s candidats={control.get('candidateCount') or 0} reason={control.get('reason')} detail={control.get('detail') or ''}",
            "36",
        )
        return True
    if command in {"setting", "/setting", "/instagram-closer"}:
        code = run_instagram_closer(closer_args(watch=True))
        if code != 0:
            status("[setting]", "Setting Instagram s'est arrete avec une erreur.", "31")
        return True
    if command.startswith("setting "):
        target = task.strip()[len("setting "):].strip()
        if target:
            code = run_instagram_closer(closer_args(watch=True, target=target))
            if code != 0:
                status("[setting]", f"Setting cible {target} s'est arrete avec une erreur.", "31")
            return True
    if command == "/instagram-arthurnlm":
        code = run_instagram_closer(closer_args(watch=True, target="Arthurnlm"))
        if code != 0:
            status("[setting]", "Setting Arthurnlm s'est arrete avec une erreur.", "31")
        return True
    if command in {"/setting-scan", "setting scan", "/instagram-scan"}:
        code = run_instagram_closer([arg for arg in closer_args(watch=False) if arg != "--send"])
        if code != 0:
            status("[setting]", "Le scan setting a echoue.", "31")
        return True
    if command == "/instagram-checkpoint":
        status("[setting]", "Checkpoint automatique desactive: utilise `setting` ou `/setting-scan`.", "33")
        return True
    if command in {"/setting-tests", "setting tests", "/instagram-tests"}:
        if not (INSTAGRAM_CLOSER_ROOT / "package.json").exists():
            status("[setting]", f"Projet introuvable: {INSTAGRAM_CLOSER_ROOT}", "31")
            return True
        status("[setting]", "Tests setting Instagram.", "36")
        check = subprocess.run(["npm.cmd", "run", "check"], cwd=str(INSTAGRAM_CLOSER_ROOT), text=True)
        if check.returncode == 0:
            subprocess.run(["node", ".\\test_arthurnlm_training.mjs"], cwd=str(INSTAGRAM_CLOSER_ROOT), text=True)
            subprocess.run(["node", ".\\test_global_closing_logic.mjs"], cwd=str(INSTAGRAM_CLOSER_ROOT), text=True)
            subprocess.run(["node", ".\\test_scope_resolver.mjs"], cwd=str(INSTAGRAM_CLOSER_ROOT), text=True)
            subprocess.run(["node", ".\\test_conversation_brain.mjs"], cwd=str(INSTAGRAM_CLOSER_ROOT), text=True)
        return True
    return False


async def process_task(task: str, max_steps: int, vision: bool) -> None:
    if run_cowork_command(task):
        return
    if task.lower().startswith("browser-use "):
        await run_browser_use_task(task[len("browser-use "):], max_steps=max_steps, vision=vision)
    elif is_instagram_dm_task(task):
        code = run_lead_instagram_task(task)
        if code == 0:
            note_instagram_dm_completed(task)
        if code != 0:
            status("[erreur]", "Echec lead Instagram. Tape /status dans Agent Local ou reconnecte Instagram.", "31")
    else:
        code = run_deterministic_task(task)
        if code != 0:
            status("[erreur]", "Echec de l'agent local.", "31")


def load_voice_model():
    global VOICE_MODEL
    if VOICE_MODEL is None:
        from voice_command import load_local_model

        VOICE_MODEL = load_local_model("base")
    return VOICE_MODEL


def listen_voice_command() -> str:
    from voice_command import record_until_enter, transcribe

    model = load_voice_model()
    status("[vocal]", "Appuie sur Entree pour commencer l'enregistrement.", "35")
    input()
    _wav_path, audio = record_until_enter(samplerate=16000, device=None)
    return transcribe(model, audio, "fr").strip()


async def run_interactive(max_steps: int, vision: bool) -> None:
    print_header()
    status("[pret]", "Cowork Local est pret.", "32")
    status("[mode]", "Memoire, captures et journal d'actions actifs.", "36")
    status("[astuce]", 'Pour forcer browser-use: commence ta demande par "browser-use ".', "33")
    status("[cmd]", "Tape /command pour afficher les commandes. Tape /quit pour quitter.", "90")
    voice_mode = False
    while True:
        if voice_mode:
            raw = input(prompt_text(vocal=True)).strip()
            if raw == "/quit":
                break
            if raw in {"/vocal", "/texte", "/text"}:
                voice_mode = False
                status("[vocal]", "Mode vocal desactive. Retour au mode ecrit.", "35")
                continue
            if raw:
                task = raw
            else:
                task = listen_voice_command()
                if not task:
                    status("[vocal]", "Rien compris.", "33")
                    continue
                status("[vocal]", f"Commande transcrite: {task}", "35")
        else:
            task = input(prompt_text()).strip()
        if not task or task == "/quit":
            break
        if task in {"/vocal", "/voice"}:
            voice_mode = not voice_mode
            status(
                "[vocal]",
                "Mode vocal active. Entree demarre l'enregistrement, Entree l'arrete."
                if voice_mode
                else "Mode vocal desactive.",
                "35",
            )
            continue
        await process_task(task, max_steps=max_steps, vision=vision)


def main() -> None:
    parser = argparse.ArgumentParser(description="Cowork Local hybride")
    parser.add_argument("task", nargs="*")
    parser.add_argument("--max-steps", type=int, default=12)
    parser.add_argument("--vision", action="store_true")
    parser.add_argument("--no-vision", action="store_true")
    args = parser.parse_args()

    task = " ".join(args.task).strip()
    vision = args.vision and not args.no_vision
    if task:
        if run_cowork_command(task):
            return
        if task.lower().startswith("browser-use "):
            asyncio.run(run_browser_use_task(task[len("browser-use "):], max_steps=args.max_steps, vision=vision))
            return
        if is_instagram_dm_task(task):
            code = run_lead_instagram_task(task)
            if code == 0:
                note_instagram_dm_completed(task)
                return
            raise SystemExit(
                "[Cowork Local] Echec lead Instagram. Je ne bascule pas sur browser-use pour eviter les mauvais clics."
            )
        code = run_deterministic_task(task)
        if code != 0:
            raise SystemExit("[Cowork Local] Echec de l'agent local.")
        return

    asyncio.run(run_interactive(max_steps=args.max_steps, vision=vision))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
