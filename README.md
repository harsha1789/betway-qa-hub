# Betway Africa QA knowledge hub: setup guide

A web app that brings the eight Betway regional knowledge acquisition documents (South Africa, Botswana, Ghana, Malawi, Mozambique, Nigeria, Tanzania, Zambia) and the Sports markets guide into one searchable page:

- a feature matrix comparing what each region documents
- every section with its screenshots (about 5,400)
- full-text search, document health findings and version history
- AI features powered by Google Gemini: ask questions across regions, compare a feature across regions, generate test scenarios, draft Playwright tests, explain a screenshot, and quizzes

Everything except the AI works with no API key. The AI features turn on when the server has a Gemini API key, and hide themselves when it doesn't.

## Setup after cloning

This repo holds **the code only**. The documents and screenshots are client material, so they are not here, and **the hub has nothing to show until you add them**.

1. Install Node.js 18 or newer.
2. Get the content, in one of two ways:
   - ask the repo owner for the ready-made `public/b/`, `public/d/` and `public/index.json`, and put them in `public/`; or
   - if you have the original `.docx` files, build them (see [Updating the documents](#updating-the-documents)).
3. Copy `.env.example` to `.env`. The start scripts need this file, even if you leave the key empty.
4. For the AI features, add your own Gemini API key to `.env`.
5. Run `node server.js` and open http://localhost:8080.

### Files that are not in this repo

| Missing file or folder | What it is | Needed to run? | How to get it |
|---|---|---|---|
| `public/index.json` | List of regions and sections | **Yes** | Ask the repo owner, or build it |
| `public/d/` | Document text | **Yes** | Ask the repo owner, or build it |
| `public/b/` | Screenshots (about 115 MB) | **Yes**, for the images | Ask the repo owner, or build it |
| `.env` | Settings and your Gemini API key | **Yes** for the start scripts; the key only for AI | Copy `.env.example` |
| Source `.docx` files | Original documents | Only to rebuild the content | Ask the repo owner |

You need Zensar and Betway approval to have the content. `.gitignore` already covers all of these. Never commit them or force-add them.

## What's in this folder

| Item | What it is |
|---|---|
| `public/` | The hub page. The document data and screenshots go here too, but are not in this repo |
| `server.js` | Small web server: serves `public/` and passes AI requests to Gemini |
| `.env.example` | Settings template. Copy to `.env` and add the API key |
| `start.bat` / `start.sh` | Start the server on Windows / Linux or macOS |
| `delivery/` | Start scripts and instructions for a zip package. They expect the hub in a folder named `app` next to them |
| `tools/build_content.py` | Rebuilds `public/` content from updated `.docx` files |
| `Dockerfile` | For container hosting (Azure App Service, Azure Container Apps, Kubernetes) |

Requirements: **Node.js 18 or newer**. No packages to install.

## Quick start (any machine)

1. Install Node.js 18+ from nodejs.org (LTS).
2. In this folder, copy `.env.example` to `.env`.
3. Open `.env` and paste the Gemini API key after `GEMINI_API_KEY=`.
4. Run `start.bat` (Windows) or `./start.sh` (Linux/macOS).
5. Open http://localhost:8080. The console shows `AI features on` when the key is picked up.

Colleagues on the same network open `http://<server-name-or-IP>:8080`. Open port 8080 in the server's firewall, or set `PORT` in `.env`.

## Hosting for the whole team (different networks)

For people at home, in other offices or at client sites, host it where it is reachable over HTTPS and protected by Zensar sign-in.

**Azure App Service (recommended)**
1. Create a Web App: runtime Node 20 LTS, Linux.
2. Deploy this folder (VS Code Azure extension, `az webapp up`, or zip deploy). Don't include a `.env` file.
3. Under *Settings → Environment variables*, add `GEMINI_API_KEY` (and any other settings from `.env.example`).
4. Set the startup command to `node server.js`.
5. Under *Settings → Authentication*, add **Microsoft (Entra ID)** as the identity provider and choose *Require authentication*. Only people with Zensar accounts can then open it. Add Betway guests to Entra ID if they need access.

**Internal server (IIS, nginx, a VM)**
Run `node server.js` as a service (for example with NSSM on Windows or systemd on Linux) and put it behind the existing reverse proxy with HTTPS and company sign-in.
If there is no sign-in in front of it, set `HUB_USER` and `HUB_PASSWORD` in `.env` for a simple password prompt.

**Docker**
```
docker build -t betway-qa-hub .
docker run -p 8080:8080 -e GEMINI_API_KEY=your-key betway-qa-hub
```

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | (empty) | Gemini key. Empty means the AI features are off |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Model for answers, comparisons, test scenarios, Playwright drafts |
| `GEMINI_MODEL_QUICK` | `gemini-3.5-flash-lite` | Faster model for the "Explain for a new joiner" button |
| `GEMINI_BACKEND` | `auto` | `studio` (Google AI Studio key), `vertex` (Vertex AI express-mode key) or `auto` (keys starting `AQ.` use Vertex) |
| `AI_REQUESTS_PER_MINUTE` | `20` | AI requests allowed per person per minute, to control cost |
| `PORT` | `8080` | Port the server listens on |
| `HUB_USER`, `HUB_PASSWORD` | (empty) | Optional simple sign-in |

## Security and data

- **The API key stays on the server.** The browser never receives it. Keep it in `.env` or the hosting platform's environment variables, never in `public/`, email, chat or source control. `.gitignore` already excludes `.env`.
- **What goes to Google:** when someone uses an AI button, the relevant document text (and, for "Explain this screen", the screenshot) is sent to Gemini. Confirm Zensar and Betway approve this, and use a paid, company-owned key: Google's data terms differ between free and paid tiers.
- **Client material:** once you add the content, the hub is for approved people only. Host it behind Zensar sign-in, not on an open public URL.
- **Cost control:** the per-person rate limit applies. Set a budget alert on the Google Cloud project as well.

## Troubleshooting

| Symptom | Fix |
|---|---|
| The page opens but is empty | The content is missing from `public/`. See [Setup after cloning](#setup-after-cloning) |
| "No .env file found" | Copy `.env.example` to `.env` |
| AI panel says the assistant is not available | `GEMINI_API_KEY` is not set. Check `.env` or the environment variables, then restart |
| AI answer shows "Gemini returned 400/403" | The key is wrong, restricted, or for the other backend. Set `GEMINI_BACKEND` to `studio` or `vertex` explicitly |
| "Gemini returned 404" | The model isn't available to this key. Change `GEMINI_MODEL` (see the Gemini models page) |
| "Gemini returned 429" or "Too many requests" | Google quota or the hub's own rate limit. Wait a minute, or raise the quota / `AI_REQUESTS_PER_MINUTE` |
| Test-case links say "access denied" | They open a SharePoint file; the person needs access to it. The rest of the hub is unaffected |

## Updating the documents

The content in `public/` was generated from the regional `.docx` files (December 2026 versions). To refresh it after the documents change:

1. Put the nine `.docx` files in a folder, named as listed in `REG` near the top of `tools/build_content.py` (for example `Betway_Document_-_Ghana.docx`, `Sports.docx`).
2. Install Python 3.9+, pandoc, and `pip install python-docx pillow`.
3. Delete the old `public/d/` and `public/b/` folders, then run `python tools/build_content.py <docs folder> public`.
4. Restart or redeploy the server.
