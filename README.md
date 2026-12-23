# Frankesso
<img src="assets/frankesso-logo.png" alt="Frankesso AI coffee bunny logo" align="right" width="160">

**Fully offline AI assistant. Lightweight by design. Built for privacy.**

Frankesso v2 is **offline-only** on Windows desktop, Windows terminal, and Android. Chats run on your device, with no web search, telemetry, cloud fallback, or in-app model downloads.

The Windows desktop and Android apps support explicitly selected local folders, bounded file browsing and reading, and approved text edits. The Windows developer CLI also supports local text search, edits with previews and backups, and document extraction. There is no shell, browser automation, arbitrary code execution, or automatic publishing tool.

## Platform roadmap

- **Public previews:** [Windows x64 and Android ARM64 downloads on Bunhouse Labs](https://bunhouselabs.com/frankesso/). The Windows installer is unsigned. The Android APK is signed and installs outside Google Play.
- **Separate developer entry point:** Windows CLI.

## Windows desktop app

Download and run the single Windows x64 Setup EXE from [Bunhouse Labs](https://bunhouselabs.com/frankesso/). Setup downloads and checks the 2.5 GB Qwen model once; chat works offline after installation. The installer is per-user and requires an AVX2-capable x64 processor. No admin access, Git, separate Python, or terminal setup is required. Native ARM64 and 32-bit Windows are not supported. Windows may warn about the unsigned installer.

The bundled **Qwen3-4B (Q4_K_M)** was [released April 29, 2025](https://qwenlm.github.io/blog/qwen3/). Its training-data cutoff is not confirmed.

Open **Frankesso** from Start. It verifies and opens the model installed with the app. After installation, there is no model import or account setup. Ordinary desktop chat is text-only unless you explicitly enable local folder access for the next message. The separate CLI retains its approved local file tools. Uninstalling removes the desktop app, Start shortcut, and bundled model without touching separate CLI files.

In Windows chat, press Enter or click Send. Press Shift+Enter for a new line. Chat and input text start at 12 pt. Use Ctrl+plus or Ctrl+minus to resize, or Ctrl+0 to reset. The Stop control remains available while a reply appears.

## Local file access in the apps

File access is optional. Ordinary chat does not inspect your files. Choose a folder deliberately, and only that folder is accessible. Folder access is scoped to the current app session; it is not saved for later launches. Start a new chat or remove folder access to revoke the app's selected folder. File-enabled turns are not saved in the conversation archive. File edits are never approved by chat text or model output.

### Windows

1. Select **Choose folder** and pick a local folder, such as a folder containing garden notes. Whole drives, network locations, redirected/cloud placeholders, linked paths, and Frankesso's own app/runtime/chat storage are not allowed.
2. Select **Use folder for next message** and ask in ordinary language, for example, `Where is my planters folder?` or `Read garden/fern.txt`. This selection resets after each message. File results reflect bounded local searches, not an index of the drive.
3. Ask for a text edit. Review the exact target and proposed diff, then choose **Approve once** or **Deny**. Denial leaves the file unchanged. An approved replacement of an existing file has a local backup; edits are checked again before replacement.
4. Select **Remove access** when finished. Close the app or start a new chat to clear the folder selection.

The Windows file tools support bounded text reads, filename/folder and text searches, document extraction where supported, and text replacements. See the developer file limits below. Ordinary conversation and saved chat context are separated from file-enabled turns.

### Android

Select **Files**, then **Choose folder**, and choose a folder on local device storage. Android's system folder picker may restrict certain roots (such as the Downloads root); select a permitted subfolder instead. Cloud document providers are not accepted. Frankesso does not request broad storage or internet permissions.

Enter a file command in the chat composer. Paths are relative to the selected folder:

| Command | Example |
| --- | --- |
| `/files [folder]` | `/files garden` |
| `/find folder \| name` | `/find garden \| fern` |
| `/read path` | `/read garden/fern.txt` |
| `/ask path \| question` | `/ask garden/fern.txt \| What does the note say?` |
| `/edit path \| instructions` | `/edit garden/fern.txt \| Change shade to indirect light` |

Use `/files` to list the selected root or `/find | fern` to search from that root. The model answers questions about the selected text and proposes replacements; ordinary natural-language chat does not automatically navigate files on Android. The Android preview supports existing UTF-8 plain-text files up to 1 KiB. File searching is bounded, and binary/document formats are not edited. For an edit, review the complete before/after text and choose **Apply edit** or **Cancel**. The app checks that the file hasn't changed since the preview and reads it back afterward. Android document-provider writes are not atomic, so check the file if verification fails and keep an independent backup of important documents.

Choose **Files**, then **Forget folder**, to remove access. Starting a new chat also clears the selection. File commands/results are transient and aren't restored from saved chat history.

## Developer setup and command-line tools

1. Keep the repository's folder structure intact. You need an existing runtime folder containing `runner/llama-server.exe` and `models/Qwen3-4B-Q4_K_M.gguf`, plus a local Python interpreter. No runner, model, package, or driver is downloaded automatically.
2. For a new installation, copy [agent/access.example.json](agent/access.example.json) to `%LOCALAPPDATA%\Frankesso\access.json`. Set `runtime_root` to the existing runtime folder; an empty value defaults to the repository root. Keep this machine-specific file outside the repository.
3. Add only the local folders you want Frankesso to access to `approved_local_roots`. Leaving it empty grants only temporary sandbox access. The optional `private_skills_root` points to user-owned local Markdown skills. Sessions accessing those skills are excluded from saved chat history.
4. Run `Start Frankesso.cmd` from the repository root. Exit with `/quit`.

Existing installations can keep their private configuration and use the same `Start Frankesso.cmd` entry point. A legacy `agent/access.json`, if present, takes precedence over `%LOCALAPPDATA%\Frankesso\access.json`; keep it untracked too.

The launcher prefers an existing Codex bundled Python and falls back to `python` on PATH. Core tools use Python's standard library; PDF text extraction requires `pypdf`, and image metadata requires Pillow, in the selected interpreter. No dependency installation runs automatically.

The launcher starts a separate CPU-only llama.cpp server on `127.0.0.1:18081` and opens the interactive controller in the current console. It refuses to take over an occupied port and stops only its own server on exit. An existing ordinary chat launcher and port 18080 are unchanged. See the [test evidence](agent/TEST-RESULTS.md) for the runtime version previously verified.

## Chat privacy on Windows and Android

[Read the Frankesso privacy policy on Bunhouse Labs](https://bunhouselabs.com/frankesso/privacy/).

The desktop and Android chat apps keep one current conversation on your device. Closing the app does not erase it. Reopen Frankesso to pick up where you left off. Your chat is not uploaded or synced.

Select the **+** (New Chat), then confirm to erase the current conversation and clear its context. Cancelling keeps the chat. Frankesso does not offer a saved notes list or a way to reopen prior chats in these apps. New Chat does not remove the app, its settings, its bundled model, or separate developer CLI data.

On Windows, the v2 desktop app stores its current conversation in `%LOCALAPPDATA%\Frankesso\chat-state\desktop-active.json`. It is not encrypted by Frankesso. Uninstalling the app does not delete this desktop chat file; clear it with **New Chat** first if you do not want it retained. On Android, the conversation lives in the app’s private no-backup storage and is removed when the app is uninstalled. Frankesso declares no Android manifest permissions, including internet access. The system file picker can grant access to a local folder you select; file-enabled turns do not enter saved chat history. Its Android backup rules exclude app data from cloud backup and from Android device-to-device transfer. Frankesso does not add encryption to chat files; any device-level storage protection is provided by the operating system.

## Developer CLI history and notes

The optional Windows developer CLI has separate on-device chat and notes features. Use `/chats`, `/open <ID>`, `/new`, and `/delete <ID>` for CLI chats. Type `Remember this: I label herb pots in teal.` to save a CLI note, `/memories` to list saved notes, or `Forget <note ID or exact text>` to remove one. Deleting a CLI chat does not delete separate CLI notes, and forgetting a note does not erase prior chats.

Use `Let's talk:` to discuss an idea or `Just the diff:` to see a proposed patch without editing a file. CLI turns that use tools or follow loading private skills are not recorded.

## Developer file access and approvals

The following describes the Windows developer CLI and its shared local file controller. The Android limits and app controls are described above.

Private `access.json` records approved local roots. Relative paths use a temporary session sandbox; absolute paths use approved roots within existing Windows permissions. Without a configuration file, no persistent roots are granted. No elevation or permission changes occur.

Every write displays its destination and diff and requires the human to type `APPROVE ONCE`. Denials do not write anything. Existing text is saved beside the target with a unique `.backup-...` suffix after approval. The controller checks for changes while approval is pending. Approval cannot be supplied as a model tool argument.

UNC paths, network shares, junctions, symlinks, reparse points, Windows device names, alternate streams, and cloud/offline placeholders are rejected. There are no delete, shell, browser, executable-code, plugin, or arbitrary-URL tools.

File searches are bounded to 2,000 entries, a five-second traversal budget, and 25 matches; listings return at most 100 files. These are partial results, not exhaustive drive indexing. Plain-text reads and writes are limited to 32 KiB, with returned text limited to 6,000 characters. Content search covers small UTF-8 text files; it does not index documents.

## Document support

`read_document` provides bounded offline extraction:

| Format | Support |
| --- | --- |
| PDF | Text layer from at most five pages; requires `pypdf` |
| DOCX, PPTX, XLSX | Text extraction; spreadsheet formulas expose cached values only |
| ODT, ODS, ODP | Text extraction |
| Supported text files | BOM-aware text reading |
| ZIP | First 100 member names and sizes; nothing extracted or executed |
| Images | Dimensions, format, and mode only; requires Pillow |
| WAV | Duration, channels, and sample rate only |

Extraction is bounded and may omit content. It does not render layout or edit binary documents. Office macros, formulas, external relationships, and embedded scripts are not executed. Scanned-PDF/image OCR, speech transcription, video understanding, old `.doc`/`.xls`/`.ppt` formats, encrypted files, and arbitrary binary interpretation are unsupported. PDF and image support depend on the available local libraries; no universal-file support is claimed.

## Private local skills

Set `private_skills_root` in the untracked access file to a user-owned local Markdown skills folder. `list_skills` lists Markdown paths and `load_skill` reads one selected file locally. Reference Markdown files can be selected in the same way. The active file is reread on later user turns, so user edits are picked up without copying private contents into source.

One new file can load per turn, with a 6,000-byte limit to keep the 4096-token model context manageable. Only one selected file remains active across turns, not the whole repository. Skill text does not install hooks, execute scripts, create tools, or grant permissions.

Sessions that access the private skills tree are excluded from saved chat context. A file search covering that tree also marks the session private.

## Offline behavior and limitations

The Windows controller allows Python socket operations only for its same-device model at `127.0.0.1:18081`. It does not use proxies, DNS hostnames, or redirects. The runner binds to loopback with `--offline --no-agent --no-ui-mcp-proxy --no-ui`, and the launcher strips inherited `LLAMA_ARG_*` settings. Windows file tools and bundled-model startup reject UNC paths, mapped network drives, and reparse points.

The 4B model can make mistakes; malformed tool calls and unknown tools are rejected. Only the current request can authorize tool planning. Saved chat context is available solely for text-only replies. The CLI reloads a selected private skill when applicable. File backups persist, but temporary session files are deleted on exit.

The Windows restriction is enforced within the application, not by a system firewall. It does not isolate a modified native runner, unrelated apps, or the operating system. Do not expose the model port to a network. The Android package has no internet permission and the build rejects any requested permissions.

## Tests

Run these commands on Windows, from the repository root:

```cmd
cd agent
python -B -m unittest -v test_agent test_local_only test_documents test_private_skills test_desktop test_model_setup test_chat_state
```

The suite exercises permissions, real-broker denial without networking, fake HTTP responses, bounded parsers, private-skill isolation, and synthetic fixtures. Use the existing bundled Python, or another interpreter with `pypdf` and Pillow, to include PDF and image tests; those tests skip when the libraries are unavailable. The absolute-path permission test targets Windows path semantics, not POSIX paths.

The [Windows installer workflow](.github/workflows/windows-installer.yml) builds an unsigned test artifact and runs install/Start shortcut/uninstall checks in a separate Windows runner. The full-model check verifies the installed model and runs on-device inference without a manual setup step. See [installer verification](installer/README.md) for the Windows release gate. A source checkout can still launch the developer desktop preview using `Install Frankesso Desktop.cmd` after setting up a local Python with Tkinter and the runtime; that's not the v2 installer.

From the same `agent` directory, run the actual-model integration test with the path to your existing runtime folder:

```cmd
python -B integration_test.py "C:\path\to\LocalAI"
```

It launches the existing model and verifies text/document reads, denied writes, and rejection of the removed web tool with temporary fixtures. It terminates only the server it started. Controller sockets are restricted to localhost during this test. The placeholder path above must be replaced with your runtime folder.

See [test evidence](agent/TEST-RESULTS.md) for the recorded results and verification limits, and the [live-search request record](agent/WEB-TEST-REQUEST.md) for the separately approved network test.

## Repository contents

This is the public source repository. Keep machine-specific `access.json`, local logs, user data, private skills, credentials, chat history, and model/runner binaries out of it. The repository provides a generic [configuration example](agent/access.example.json), not private configuration or skill contents. It does not vendor third-party skill repositories. The public project and any private skills repository are separate destinations.

## License

<img src="assets/frankesso-favicon.png" alt="Frankesso AI bunny favicon" align="left" width="64">

Frankesso's original source code and documentation are available under the [MIT License](LICENSE). You may use, modify, and redistribute them, including commercially, provided the copyright and license notices are retained. The software is provided without warranty.

Separately installed models, runtimes, libraries, private skills, and user data are not covered by this grant. See [third-party components](THIRD_PARTY_NOTICES.md) for upstream license references.
