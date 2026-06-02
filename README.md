# Browser-use local

Integration de `browser-use/browser-use` avec Ollama local.

## Lancer

Double-clique `Lancer Browser Use Local.cmd`, puis tape une tache.

Exemple:

```text
Va sur instagram, ouvre la conversation avec yanis_cnr_, observe l'ecran, puis prepare "salut" sans envoyer.
```

## Depuis PowerShell

```powershell
.\.venv\Scripts\python.exe .\run_browser_use.py "ouvre https://example.com et dis-moi ce que tu vois"
```

## Vision / screenshots

Par defaut `use_vision=False` car `qwen2.5:7b-instruct` est un modele texte.
Pour analyser des screenshots, installe un modele Ollama vision-compatible puis lance:

```powershell
$env:BROWSER_USE_MODEL="qwen2.5vl:7b"
.\.venv\Scripts\python.exe .\run_browser_use.py --vision "observe Instagram et explique ce que tu vois"
```

Le profil Chrome utilise est:

```text
..\local-agent\chrome-control-profile
```

## Instagram Closer Bot

Les commandes suivantes lancent le projet Instagram Closer Bot sans le deplacer ni modifier ses fichiers:

```text
Instagram Closer - Lancer Auto.cmd
Instagram Closer - Arthurnlm Auto.cmd
Instagram Closer - Scanner Sans Envoyer.cmd
Instagram Closer - Tests.cmd
```

Le bot reste stocke dans:

```text
C:\Users\pierr\Documents\Codex\2026-05-25\cr-e-une-ia-de-r
```
