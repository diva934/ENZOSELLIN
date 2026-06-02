import argparse
import asyncio
import os
import subprocess
import time
import json
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse, urlunparse

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PROFILE = ROOT / "chrome-browser-use-profile"
CDP_PORT = int(os.environ.get("BROWSER_USE_CDP_PORT", "9333"))
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"

os.environ.setdefault("BROWSER_USE_CONFIG_DIR", str(ROOT / ".browseruse"))
os.environ.setdefault("BROWSER_USE_PROFILES_DIR", str(ROOT / ".browseruse" / "profiles"))
os.environ.setdefault("BROWSER_USE_DOWNLOADS_DIR", str(ROOT / "downloads"))
os.environ.setdefault("BROWSER_USE_SETUP_LOGGING", "true")
os.environ.setdefault("ANONYMIZED_TELEMETRY", "false")
os.environ.setdefault("BROWSER_USE_ANONYMIZED_TELEMETRY", "false")

from browser_use import Agent, BrowserProfile, ChatOllama


SAFETY_PREFIX = """
Tu controles un navigateur local. Observe l'etat de la page avant d'agir.
Important:
- Interprete chaque demande en temps reel et reformule mentalement l'intention avant chaque action.
- Ne repete aucune action par automatisme.
- Verifie chaque parametre courant avant d'agir: site, nom, destinataire, champ, bouton, message exact.
- Si un nouveau nom, destinataire, site ou message est donne, utilise le nouveau parametre et n'utilise pas l'ancien.
- Ne fais pas de spam.
- N'envoie pas de messages en masse.
- Si une action irreversible ou sensible est ambigue, demande confirmation.
- Si l'utilisateur demande d'envoyer un message unique a une personne precise, tu peux l'envoyer.
- Utilise le compte deja connecte dans ce profil Chrome.
- Ne clique pas sur des liens ou boutons inutiles.
- Si la tache demande seulement de lire une information visible, lis-la et termine.
- Avant chaque clic ou saisie, verifie que l'element correspond exactement a l'objectif.
- Pour Instagram, prefere les messages directs existants; n'ouvre pas les stories/highlights pour envoyer un DM.
- Reponds tres court. Ne raisonne pas longtemps.
"""


def _cdp_version() -> dict | None:
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=1.5) as response:
            if response.status != 200:
                return None
            return json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError):
        return None


def ensure_chrome_cdp() -> str:
    version = _cdp_version()
    if version and version.get("webSocketDebuggerUrl"):
        print(f"[Chrome] Connexion CDP deja prete: {CDP_URL}")
        return normalize_ws_url(version["webSocketDebuggerUrl"])

    PROFILE.mkdir(parents=True, exist_ok=True)
    print(f"[Chrome] Demarrage Chrome local sur {CDP_URL}...")
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        [
            str(CHROME),
            f"--remote-debugging-port={CDP_PORT}",
            "--remote-debugging-address=127.0.0.1",
            f"--user-data-dir={PROFILE}",
            "--profile-directory=Default",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-sync",
            "--new-window",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )

    for _ in range(30):
        version = _cdp_version()
        if version and version.get("webSocketDebuggerUrl"):
            print("[Chrome] Pret.")
            return normalize_ws_url(version["webSocketDebuggerUrl"])
        time.sleep(0.5)
    raise RuntimeError(f"Chrome ne repond pas sur {CDP_URL}. Ferme Chrome puis relance Cowork Local.")


def normalize_ws_url(ws_url: str) -> str:
    parsed = urlparse(ws_url)
    if parsed.hostname not in {"localhost", "::1"}:
        return ws_url
    netloc = f"127.0.0.1:{parsed.port or CDP_PORT}"
    return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, parsed.fragment))


async def run_task(task: str, max_steps: int, vision: bool) -> None:
    cdp_ws_url = ensure_chrome_cdp()

    default_model = "qwen2.5vl:7b" if vision else "qwen2.5:7b-instruct"
    model = os.environ.get("BROWSER_USE_MODEL", default_model)
    host = os.environ.get("BROWSER_USE_OLLAMA_URL", "http://127.0.0.1:11434")

    llm = ChatOllama(
        model=model,
        host=host,
        timeout=300,
        ollama_options={
            "temperature": 0.1,
            "num_ctx": 4096 if vision else 8192,
            "num_predict": 512 if vision else 768,
        },
    )

    browser_profile = BrowserProfile(
        cdp_url=cdp_ws_url,
        is_local=True,
        headless=False,
        keep_alive=True,
        window_size={"width": 1400, "height": 1000},
        enable_default_extensions=False,
        wait_between_actions=0.2,
        minimum_wait_page_load_time=0.4,
        wait_for_network_idle_page_load_time=0.8,
    )

    def on_step(browser_state, agent_output, step_number: int) -> None:
        print(f"\n[Etape {step_number}]")
        url = getattr(browser_state, "url", None)
        title = getattr(browser_state, "title", None)
        if title or url:
            print(f"Ecran: {title or ''} {url or ''}".strip())
        state = getattr(agent_output, "current_state", None)
        if state is not None:
            evaluation = getattr(state, "evaluation_previous_goal", "")
            goal = getattr(state, "next_goal", "")
            memory = getattr(state, "memory", "")
            if evaluation:
                print(f"Evaluation: {evaluation}")
            if memory:
                print(f"Memoire: {memory}")
            if goal:
                print(f"Prochaine action: {goal}")

    agent = Agent(
        task=f"{SAFETY_PREFIX}\n\nTache utilisateur:\n{task}",
        llm=llm,
        browser_profile=browser_profile,
        use_vision=vision,
        use_thinking=False,
        max_actions_per_step=1,
        max_failures=5,
        use_judge=False,
        generate_gif=False,
        register_new_step_callback=on_step,
    )

    history = await agent.run(max_steps=max_steps)
    print("\n--- Resultat browser-use ---")
    try:
        print(history.final_result())
    except Exception:
        print(history)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agent browser-use local via Ollama")
    parser.add_argument("task", nargs="*", help="Tache a executer")
    parser.add_argument("--max-steps", type=int, default=12)
    parser.add_argument("--vision", action="store_true", help="Active les screenshots/vision.")
    parser.add_argument("--no-vision", action="store_true", help="Desactive les screenshots/vision.")
    args = parser.parse_args()

    task = " ".join(args.task).strip()
    if not task:
        task = input("Tache > ").strip()
    if not task:
        raise SystemExit("Aucune tache donnee.")

    env_vision = os.environ.get("BROWSER_USE_VISION", "false").lower() not in {"0", "false", "no", "off"}
    vision = False if args.no_vision else (args.vision or env_vision)
    asyncio.run(run_task(task=task, max_steps=args.max_steps, vision=vision))


if __name__ == "__main__":
    main()
