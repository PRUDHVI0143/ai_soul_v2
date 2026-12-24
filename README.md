<div align="center">

# Soul AI (`ai_soul_v2`)

### Talk to your PC. It sees. It answers. Then it does the work.

#### One free, open-source Windows app: a local-first voice assistant, Vision Mode, Pilot desktop automation, backend PC maintenance, and interactive desktop companions.

| 🎙️ **Ask it anything** | 🖱️ **Let it take the mouse** |
| :---: | :---: |
| <img src="assets/ultron-demo.gif" alt="The Soul neural orb reacting to the wake word, listening, thinking and speaking" width="400"> | <img src="assets/pilot-demo.gif" alt="Pilot mode: an AI cursor clicks Calculator's buttons by itself and gets 42, then 56" width="400"> |
| *"Soul, what's the weather, and when's my first meeting?"*<br>A spoken answer in a second or two. | *"Soul, pilot mode. Add 12 and 30."* Then: *"Now multiply 7 by 8."*<br>An AI cursor clicks it all. Nobody touches the mouse. |

**One repo. \$0. Windows 10/11. With Voice ID, it answers to you, not the TV.**

[![Stars](https://img.shields.io/github/stars/PRUDHVI0143/ai_soul_v2?style=social)](https://github.com/PRUDHVI0143/ai_soul_v2/stargazers)
[![License](https://img.shields.io/badge/license-Apache%202.0-green)](LICENSE)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)](#quick-start)
[![Price](https://img.shields.io/badge/price-%240-brightgreen)](#is-it-really-free)
[![Local-first](https://img.shields.io/badge/servers-127.0.0.1%20only-red)](#privacy)

**[⚡ Quick start](#quick-start)** · [What you can say](#what-you-can-say) · [vs. Skydive](#pilot-vs-openai-skydive) · [All features](#everything-it-does) · [Privacy](#privacy)

</div>

---

## What you can say

Wake it with **"Soul"**. Ask, and it answers out loud. Say **"vision mode"** to show it something, or **"pilot mode"** to let it take the mouse.

| You say | What happens |
|---|---|
| 🌦️ *"Soul, what's the weather, and when's my first meeting?"* | Answers out loud from your Google Calendar and the forecast. |
| ⏰ *"Soul, remind me to call Mom at 7."* | Sets the reminder. You get it at 7. |
| 👁️ *"Soul, vision mode — read the label on this bottle."* | Captures one webcam frame, answers directly via cloud or local `qwen3.5:2b`, and keeps camera text isolated as untrusted data. |
| 🧹 *"Soul, clean the recycle bin."* / *"clean temp files."* | Inspects item count and size, asks confirmation first, verifies completion, and reports locked/admin-only files honestly. |
| 👀 *"Soul, what's on my screen?"* | A **local** vision model looks and explains. The screenshot never leaves your PC. |
| 📧 *"Soul, any new mail from my boss?"* | Reads your Gmail and can draft a reply. It never sends mail on its own. |
| 🎟️ *(example)* *"Pilot mode. Find flights from Hyderabad to Delhi this Friday."* | Opens the travel site, types the cities and date, hits **Search**. You pick the seat and pay. |
| ✍️ *(example)* *"Pilot mode. Post on X: I just taught my PC to listen to me."* | Writes the post in your open X tab, then waits for your **"yes"** before it hits Post. |
| 🎵 *(example)* *"Pilot mode. Open YouTube and play lo-fi music."* | Switches to YouTube, searches, clicks play. |

**No internet?** The voice assistant and Vision Mode keep working on a local Ollama model. **Someone else talking?** It ignores them: Voice ID only answers you.

---

## Why one repo beats three apps

You don't need a voice assistant from one project, a computer-use agent from another, and a paid plan for a good model. Soul AI brings it all into one install:

- 🎙️ **A real voice assistant.** Offline wake word, offline speech-to-text, spoken answers, reminders, calendar, Gmail, web search, and memory.
- 👁️ **Vision Mode.** Single-frame webcam Q&A, label OCR, sandboxed MediaPipe hand gestures and object brackets, mirror toggle, Spacebar capture, and Document Picture-in-Picture mini camera.
- 🖱️ **An AI that drives your PC.** Pilot reads the buttons on screen by name and clicks them for you on Windows today.
- 🛠️ **Safe backend PC maintenance.** Verified Recycle Bin check/empty, honest temp-file cleanup, DNS cache flush with elevation awareness, clipboard clear, startup app listing, CPU/RAM/disk/battery telemetry with top memory apps, and allowlisted terminal checks.
- 💸 **Free.** Free NVIDIA and OpenRouter models, or a local model on your own PC. No credit card, no subscription.
- 🔐 **It answers to you.** Voice ID learns your voice on your PC and ignores other voices like TV or YouTube audio.
- 🛑 **You stay in charge.** Press **Esc twice** or move your mouse and Pilot stops. It asks before anything that deletes, sends, buys, or installs, and refuses to type passwords or card numbers.
- 🧑‍💻 **Open source.** Apache 2.0. Read every line, change anything, ship your own.

---

## Pilot vs. OpenAI Skydive

| | OpenAI Skydive | **Soul AI** |
|---|---|---|
| Price | Paid ChatGPT Pro or Business Premium plan | **Free** |
| Runs on | macOS (Windows "soon") | **Windows 10/11** |
| Region limits | Pro: not yet in the EEA, UK or Switzerland | **None from us** |
| Open source | No | **Yes, Apache 2.0** |
| Works without internet | Not stated | **Voice and Vision Mode do** (local model). Pilot needs a model to plan clicks. |
| How it sees your screen | Live video of your whole desktop | Button and field names as text, plus one picture of a window only when an icon has no name |
| Asks before risky actions | Yes | Yes |
| Stop it | Esc twice, or take the mouse | Esc twice, or move the mouse |
| Ignores other voices | Not stated | **Yes** |

<sub>Skydive details from [OpenAI's announcement](https://openai.com/index/meet-skydive/), checked December 17, 2026. Soul AI is not affiliated with OpenAI.</sub>

---

## Quick start

You need **Windows 10/11**, [uv](https://docs.astral.sh/uv/getting-started/installation/), [Node.js 22+](https://nodejs.org), and a microphone.

```bash
git clone https://github.com/PRUDHVI0143/ai_soul_v2.git
cd ai_soul_v2
uv sync --extra desktop --extra voice --extra ultron-desktop --extra browser
cd frontend && npm install && cd ..
```

Grab a free key at **[build.nvidia.com](https://build.nvidia.com)** (starts with `nvapi-`) and set up the free model router in [steps 3 and 4](#3-free-nvidia-nemotron-api-key). Then double-click **`Start Soul.cmd`** (or **`Soul Terminal.cmd`** for the CLI) and try:

> **"Soul, what's the weather?"** … then **"Soul, pilot mode. Open Calculator and add 12 and 30."**

Pilot looks at up to 8 screens per request. For a long job it stops and asks; say *"keep going"* and it carries on.

---

## Everything it does

- 🎙️ **Hands-free voice.** Offline wake word, offline speech-to-text, Edge or offline Windows voice output.
- 👁️ **Vision Mode.** Single-frame webcam Q&A and label OCR with concise local `qwen3.5:2b` fallback, sandboxed MediaPipe hand gestures and corner brackets, `⇄ Mirror on / Unmirrored` toggle with accurate overlay alignment, Spacebar capture, and Document Picture-in-Picture mini camera.
- 🛠️ **Backend PC tasks.** Check/empty Recycle Bin (native Windows Shell API with post-action verification), honest temp-file cleanup (`Windows\Temp` elevation notice), DNS cache flush, clipboard clear, startup apps list, CPU/RAM/disk/battery + top memory apps, and allowlisted terminal checks.
- ⚡ **Instant commands.** Time, date, volume, media, brightness, lock, system status, Recycle Bin, and opening apps run in milliseconds without an LLM round.
- 🧰 **Real tools.** Weather, web search, reminders and a morning brief, Google Calendar, Gmail (read and draft), memory, local RAG knowledge base, files, browser automation, and *"what's on my screen"*.
- 🖱️ **Pilot mode.** Drives any Windows app or website by voice, reusing open windows and tabs.
- 🐼 **Desktop companions.** Interactive floating companions (`Piko`, `Miso`, `Mochi`, `Kiki`) plus the **`soul`** terminal CLI and the in-app **`/about`** page.
- 🏠 **Works offline.** Falls back automatically to a local [Ollama](https://ollama.com) model.
- 🆓 **Any brain you like.** Free NVIDIA Nemotron and OpenRouter models by default, or your own key for Gemini, OpenAI, Claude, GLM, DeepSeek, or any OpenAI-compatible service.
- 📱 **Telegram.** Send a text or voice note from your phone and get a voice reply back.
- 🔴 **Looks the part.** A floating orb on your desktop and a full-screen HUD. Prefer a face? Say *"humanoid mode"*.

<div align="center">
<img src="assets/ultron-looks.png" alt="The Soul HUD: the red neural orb on the left, the humanoid Sentinel hologram on the right" width="820">
</div>

---

## Desktop Companions (Piko & Friends)

Soul AI includes **Piko** (`src/ultron/piko/`), an always-on-top transparent Electron desktop companion that tracks your cursor, reacts in real time to Soul's voice states (`idle`, `listening`, `thinking`, `speaking`, `sleeping`), and plays 6-second idle activities after 15 seconds when your pointer rests.

| Companion | Character | Signature Moves |
|---|---|---|
| **Piko** | Panda | Dance, Bounce, Peekaboo, Jumping jacks, Butterfly, Nap |
| **Miso** | Reaper | Dance, Magic orb, Peekaboo, Swoop, Butterfly, Nap |
| **Mochi** | Shiba | Dance, Ball, Peekaboo, Hops, Butterfly, Nap, Wave, Stretch |
| **Kiki** | Kitten | Dance, Yarn, Peekaboo, Hops, Butterfly, Nap, Wave, Stretch |

- **Controls:** Drag to move anywhere on screen, click for a heart / open chat, or right-click to switch companions, change size (`128`, `200`, or `300` px), preview states, or toggle 15-second autoplay.
- **Standalone / CLI:** Launch directly with `src/ultron/piko/Start.cmd` or manage via `soul` CLI (`soul companion ...` / `soul status`).

---

## Privacy

- Everything listens on `127.0.0.1` only. Upstream telemetry is switched off.
- Your wake word, speech-to-text, and voiceprint stay on your PC. Only the text of your request goes to the AI model you chose, and the voice assistant can run fully local.
- API keys, one-time codes, and card numbers are scrubbed before anything reaches a cloud model.
- Camera frames in Vision Mode are sent only when you ask (never recorded or saved), and camera text is tagged as untrusted data so text held up to the webcam cannot trigger approvals or instant commands.
- *"What's on my screen"* uses a **local** vision model; those screenshots never leave your PC.
- Destructive or side-effect actions (emptying Recycle Bin, deleting temp files, clearing clipboard, closing apps, sending mail) require explicit confirmation first (`yes`/`y`/`s`/`ok`/`proceed` or `cancel`).
- Pilot's driver is a free cloud model by default; you can point `ULTRON_PILOT_MODEL` at another one. Pilot sends the AI the **names** of the buttons on screen. Only to click an icon with no name does it send one picture of that one window to a free cloud vision model, never while a password field is showing, and Soul does not log the picture. That model provider's own policy applies.

Full write-up: [SECURITY-ASSESSMENT.md](SECURITY-ASSESSMENT.md). Found a vulnerability? Please open a private security advisory instead of a public issue.

---

<details>
<summary><b>📖 Full setup guide</b> (local models, free API keys, model router, keys file, running on macOS/Linux)</summary>

## How it fits together

```
 you ──voice──▶ orb / HUD ──▶ Soul server (127.0.0.1:8000)
                                   │
                                   ├──▶ OmniRoute (127.0.0.1:20128) ──▶ NVIDIA Nemotron (free)
                                   │                                 └─▶ OpenRouter :free models
                                   └──▶ Ollama (127.0.0.1:11434) ── local fallback + vision
```

## Requirements

| | |
|---|---|
| OS | Windows 10/11 for the desktop orb, companions, Pilot, and PC control. The server, CLI, and HUD also run on macOS/Linux. |
| Python | 3.11 – 3.13 |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Python package manager |
| [Node.js](https://nodejs.org) 22+ | HUD frontend + OmniRoute |
| [Ollama](https://ollama.com/download) | Local models (optional but recommended) |
| [Rust](https://rustup.rs) | Only for the native extension (`--group desktop-native`) |
| A microphone | For voice |

## 1. Install

> For a non-interactive / agent-driven setup checklist, see [`docs/getting-started/voice-assistant.md`](docs/getting-started/voice-assistant.md).

```bash
git clone https://github.com/PRUDHVI0143/ai_soul_v2.git
cd ai_soul_v2
uv sync --extra desktop --extra voice --extra ultron-desktop --extra browser --group desktop-native
cd frontend && npm install && cd ..
```

Drop `--group desktop-native` if you do not have Rust installed; everything still works, a little slower.

## 2. Local LLM (Ollama)

1. Install Ollama from [ollama.com/download](https://ollama.com/download) and start it.
2. Pull the default fallback model (≈2 GB, runs on 4 GB VRAM or CPU):

   ```bash
   ollama pull qwen3.5:2b
   ```

3. Check it answers:

   ```bash
   ollama run qwen3.5:2b "Say hi in five words"
   ```

Want a different local model? Pull it and set `OMNIROUTE_LOCAL_FALLBACK=<model>` (step 5). The same model is used for Vision Mode and *"what's on my screen"* unless you set `ULTRON_VISION_MODEL`.

**Fully offline?** Skip steps 3–4. Soul answers from Ollama whenever OmniRoute is unreachable.

## 3. Free NVIDIA Nemotron API key

NVIDIA hosts Nemotron models for free (rate-limited) on its developer API.

1. Go to **[build.nvidia.com](https://build.nvidia.com)** and sign in or create a free NVIDIA Developer account.
2. Search for **Nemotron** and open a model page.
3. Click **Get API Key** (sometimes shown as *Generate API Key*) and copy the key. It starts with `nvapi-`.
4. Keep it somewhere safe. You will paste it into OmniRoute in the next step, and optionally into `cloud-keys.env`.

**Optional second provider: OpenRouter.** Sign in at [openrouter.ai](https://openrouter.ai), open **Keys** → **Create Key** (starts with `sk-or-`). Models whose name ends in `:free` cost nothing. Having two providers means one being rate-limited does not stop Soul.

> Free tiers change. If a model disappears, pick another free one in OmniRoute; no code changes needed.

## 4. OmniRoute (free model router)

OmniRoute is a local OpenAI-compatible gateway. Soul sends every chat to it, and it tries your free models in order, falling back automatically.

1. Install and start it:

   ```bash
   npm install -g omniroute
   omniroute --no-open
   ```

   On Windows, set `OMNIROUTE_SERVER_HOST=127.0.0.1` first so it only listens locally (the desktop app does this for you).

2. Open the dashboard at **http://127.0.0.1:20128**.
3. Under providers, add **NVIDIA** with your `nvapi-…` key, and **OpenRouter** with your `sk-or-…` key if you have one.
4. Create a **combo** named exactly **`ultron-free`** (legacy internal combo ID) and add models in this order:
   1. an NVIDIA Nemotron model (fast "lightning"/"nano" variants first, bigger ones second)
   2. one or two OpenRouter `:free` models
5. Keep client API-key auth **off** for local use. Soul calls OmniRoute from the same machine without a key.

> **Keep OmniRoute's storage key stable.** OmniRoute encrypts saved provider keys. Put a fixed `STORAGE_ENCRYPTION_KEY` in `~/.omniroute/.env` (any long random string, e.g. `openssl rand -hex 32`). Without it, your saved keys become unreadable after a restart.

Using a different combo name? Set `OMNIROUTE_MODELS=<name>`. Pilot uses a free NVIDIA model through OmniRoute by default; set `ULTRON_PILOT_MODEL` to pick another.

### Or skip OmniRoute: use Gemini, OpenAI, Claude, GLM or any other AI directly

Put two lines in your keys file (step 5) and Soul talks to that provider itself:

```ini
ULTRON_PROVIDER=gemini
GEMINI_API_KEY=your-key
```

| `ULTRON_PROVIDER` | Key name | Default model |
|---|---|---|
| `gemini` | `GEMINI_API_KEY` ([Google AI Studio](https://aistudio.google.com/apikey)) | `gemini-3.8-flash` |
| `openai` | `OPENAI_API_KEY` | `gpt-6-luna` |
| `claude` | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` |
| `glm` | `ZAI_API_KEY` ([Z.ai](https://z.ai)) | `glm-5.3-flash` |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| `openrouter` | `OPENROUTER_API_KEY` | `nvidia/nemotron-3.5-lightning:free` |
| `nvidia` | `NVIDIA_API_KEY` | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| `custom` | `ULTRON_API_KEY`, plus `ULTRON_API_BASE=https://…/v1` | set `ULTRON_BRAIN_MODEL` |

`custom` covers any other OpenAI-compatible service (Groq, Mistral, Together, LM Studio and so on). `ULTRON_BRAIN_MODEL=<model>` picks another model from your provider. If the provider fails, Soul falls back to your local Ollama model.

## 5. Your keys file

Create `~/.openjarvis/cloud-keys.env` (on Windows: `C:\Users\<you>\.openjarvis\cloud-keys.env`). The desktop app loads it at start and never logs the values. It lives outside the repo, so it can never be committed.

```ini
# Required for the cloud brain (also stored in OmniRoute)
NVIDIA_API_KEY=nvapi-xxxxxxxx
OPENROUTER_API_KEY=sk-or-xxxxxxxx

# Optional: your name. Swapped in on THIS PC only, never sent to a cloud model.
ULTRON_CREATOR=YourName

# Optional: Telegram bot (get a token from @BotFather)
TELEGRAM_BOT_TOKEN=

# Optional: Gmail read + draft (use a Google "App password", not your real password)
GMAIL_ADDRESS=
GMAIL_APP_PASSWORD=

# Optional: Google Calendar secret iCal URL (Calendar settings → "Secret address in iCal format")
GOOGLE_CALENDAR_ICS=

# Optional tuning
ULTRON_HOME_CITY=
OMNIROUTE_LOCAL_FALLBACK=qwen3.5:2b
```

Then set the model in `~/.openjarvis/config.toml`:

```toml
[intelligence]
default_model = "ultron-free"
```

## 6. Run it

**Windows (desktop app with the orb & companions):**

```powershell
.venv\Scripts\pythonw.exe -m ultron.ultron_desktop --open
```

or double-click **`Start Soul.cmd`**. This starts OmniRoute and the Soul server hidden, shows the tray icon and floating orb/companion, and opens the HUD. Right-click the orb or tray icon for options (mute mic, private offline voice, quit).

For the terminal CLI, double-click **`Soul Terminal.cmd`** or run `.venv\Scripts\soul.exe status`.

**Any OS (server + HUD in the browser):**

```bash
uv run ultron gui
```

Then open **http://localhost:5173/ultron** (and **http://localhost:5173/about** for the About page).

> Only one listener runs at a time. While the HUD's mic is on, the floating orb pauses itself so you are not answered twice. Turn the HUD mic off (or close it) and the orb resumes within ~8 seconds.

## More about Soul

- **Voice ID.** On first start Soul asks you to read three short sentences and learns your voice. The voiceprint is a small file in `~/.openjarvis`, made by a local model, and never leaves your PC. Say *"learn my voice"* to redo it, or *"forget my voice"* to turn it off (both are also in Settings → Your voice).
- **The neural orb.** The HUD's core is a live WebGL2 dust cloud: it ripples as you talk, folds tighter the harder Soul thinks, spins two rings while a tool runs and pulses as it speaks. Open `/ultron?orbdemo` to tour every state; Settings → Core switches back to the classic sphere.
- **Two looks.** Say *"Soul, humanoid mode"* (or *"back to the orb"*), or pick it in Settings → Look. Your choice is remembered.
- **Safety.** Approval gates on side effects, an action log, camera prompt-injection isolation, CSRF + DNS-rebinding protection. Your name is swapped in on your PC after the reply comes back, never sent to the model.
- **The whole framework.** Agents, skills, presets, memory backends, evals, and the learning loop are available via the `soul` and `ultron` CLIs:

  ```bash
  uv run soul status                # check services and companion status
  uv run ultron                     # chat in the terminal
  uv run ultron init --preset deep-research --force
  uv run ultron ask "Summarize this repo"
  uv run ultron doctor              # check your setup
  ```

## Troubleshooting

| Symptom | Fix |
|---|---|
| Orb doesn't react to wake word | A HUD tab is listening (see the note above), or the wrong mic is picked. Check `~/.openjarvis/desktop.log` for `Listening on …` and `Wake check:` lines. |
| "Network error" opening the HUD | Vite listens on `localhost` (IPv6 on some PCs). Use `http://localhost:5173`, not `127.0.0.1`. |
| Empty replies from Nemotron | Leave `OMNIROUTE_REASONING` unset (default `none`). Reasoning mode spends the whole reply on hidden thinking. |
| Provider keys "expired" after restart | Set a fixed `STORAGE_ENCRYPTION_KEY` in `~/.omniroute/.env` and re-enter the keys once. |
| Slow first local reply | Normal: the model loads into memory once (10–20 s), then stays warm. |
| `flush dns` says admin required | Standard Windows accounts cannot run `ipconfig /flushdns`; run it in an elevated Terminal. |
| "Pilot mode needs desktop control" | Pilot runs on Windows only, and needs `ULTRON_DISABLE_DESKTOP_CONTROL` unset. |

Logs: `~/.openjarvis/desktop.log` (orb) and `~/.openjarvis/server.log` (server).

</details>

---

## FAQ

**Is Pilot like OpenAI's Skydive?** Same idea: you say what you want and an AI operates your computer. Pilot is free, open source, and runs on Windows today; Skydive is part of paid ChatGPT plans and runs on macOS. See the [comparison](#pilot-vs-openai-skydive).

**Will it pay for things on its own?** No. It asks for your "yes" before clicks that buy, send, delete, or install, and it never types passwords, PINs, or card numbers. Paying is yours.

**Is it safe to leave on?** With Voice ID on, it answers only voices it recognises as yours. It stops when you press Esc twice or touch the mouse, and switches Pilot off after 5 quiet minutes. It still clicks real buttons, so watch it the first few times.

**Does Pilot work on macOS or Linux?** Not yet. It uses Windows UI Automation.

<a id="is-it-really-free"></a>
**Is it really free?** Yes. NVIDIA and OpenRouter both offer free, rate-limited tiers, and Ollama is free and fully local. You never need a credit card to run Soul AI.

**Does it need a GPU?** No. Speech-to-text and local `qwen3.5:2b` run on the CPU. A 4 GB GPU makes local inference faster.

---

## Contributing

```bash
uv sync --extra dev
uv run pytest tests/ -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

- [x] Pilot mode: Soul drives your Windows PC
- [x] Vision Mode with sandboxed MediaPipe gestures & local fallback
- [x] Verified Windows backend maintenance tasks (Recycle Bin, temp cleanup, DNS, clipboard, startup apps)
- [x] Desktop companions & `/about` page
- [ ] One-click Windows installer
- [ ] Pilot on macOS and Linux
- [ ] Custom wake words from the settings drawer

---

<div align="center">

### If you want AI that works for you and not a subscription, give it a ⭐

[![Star History](https://api.star-history.com/svg?repos=PRUDHVI0143/ai_soul_v2&type=Date)](https://star-history.com/#PRUDHVI0143/ai_soul_v2&Date)

</div>

---

## Credits & Attribution

**Soul AI (`ai_soul_v2`)** builds on **[OpenUltron](https://github.com/codeWithNitish01/OpenUltron)** (copyright 2026 Nitish), which is a derivative work of **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis)** created by the **[open-jarvis](https://github.com/open-jarvis)** organization at Stanford's **[Hazy Research](https://hazyresearch.stanford.edu/)** and **[Scaling Intelligence Lab](https://scalingintelligence.stanford.edu/)** ([Stanford SAIL](https://ai.stanford.edu/)), as part of the [Intelligence Per Watt](https://www.intelligence-per-watt.ai/) research initiative.

**OpenJarvis authors:** Jon Saad-Falcon, Avanika Narayan, Robby Manihani, Tanvir Bhathal, Herumb Shandilya, Hakki Orhun Akengin, Gabriel Bo, Andrew Park, Matthew Hart, Caia Costello, Chuan Li, Christopher Ré and Azalia Mirhoseini.

**What comes from OpenJarvis:** the core framework (engine layer for Ollama/vLLM/cloud, agents, tools and registries, memory and storage backends, skills, connectors, channels, presets, eval suite, learning loop, Rust security crates, CLI, and base web/desktop UI).

**What upstream OpenUltron added:** the voice assistant layer and Pilot (desktop orb and tray app, offline wake word, holographic HUD, Pilot mode, OmniRoute free-model engine with local fallback, assistant brain and tools, voice synthesis, Telegram voice notes, secret redaction, and telemetry removal).

**What Soul AI (`ai_soul_v2`) adds:** Soul rebranding, upgraded Vision Mode (direct-answer fast path, prompt-injection isolation, honest error handling, unmirrored tracking alignment, Mirror toggle, Spacebar capture), verified Windows backend maintenance tasks (Recycle Bin API check/empty, honest temp cleanup, DNS flush, clipboard clear, startup apps, top RAM apps), desktop companions (`Piko`, `Miso`, `Mochi`, `Kiki`), the `soul` CLI, and the in-app `/about` page.

This project is a derivative work used under the [Apache License 2.0](LICENSE); the original copyright notices are preserved in [NOTICE](NOTICE). If you use the framework in research, please cite the original OpenJarvis paper:

```bibtex
@misc{saadfalcon2026openjarvispersonalaipersonal,
      title={OpenJarvis: Personal AI, On Personal Devices},
      author={Jon Saad-Falcon and Avanika Narayan and Robby Manihani and Tanvir Bhathal and Herumb Shandilya and Hakki Orhun Akengin and Gabriel Bo and Andrew Park and Matthew Hart and Caia Costello and Chuan Li and Christopher Ré and Azalia Mirhoseini},
      year={2026},
      eprint={2605.17172},
      archivePrefix={arXiv},
      primaryClass={cs.LG},
      url={https://arxiv.org/abs/2605.17172},
}
```

Voice ID uses the [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 speaker model trained on VoxCeleb ([model](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM), CC BY 4.0), run locally with onnxruntime.

Vision Mode hand/object tracking uses [Google MediaPipe](https://developers.google.com/mediapipe) (Apache 2.0) inside a sandboxed iframe.

Pilot mode's one-command-per-line design was inspired by [Freefall](https://github.com/walidboulanouar/freefall) (MIT) by Walid Boulanouar.

Soul AI is an independent project and is not affiliated with or endorsed by the OpenJarvis authors, OpenAI, NVIDIA, OpenRouter, or OmniRoute. Skydive is a product of OpenAI.

## License

[Apache 2.0](LICENSE)
