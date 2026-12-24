# Frankesso app usage

The folder-access instructions in this document describe the current source implementation for the upcoming v2.1.0 release, not the current public Windows 2.0.0 or Android 2.0.2 installers.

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

The Windows file tools support bounded text reads, filename/folder and text searches, document extraction where supported, and text replacements. See the [developer file limits](developer-cli.md#developer-file-access-and-approvals). Ordinary conversation and saved chat context are separated from file-enabled turns.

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

Use `/files` to list the selected root or `/find | fern` to search from that root. The model answers questions about the selected text and proposes replacements; ordinary natural-language chat does not automatically navigate files on Android. The Android source implementation supports existing UTF-8 plain-text files up to 1 KiB. File searching is bounded, and binary/document formats are not edited. For an edit, review the complete before/after text and choose **Apply edit** or **Cancel**. The app checks that the file hasn't changed since the preview and reads it back afterward. Android document-provider writes are not atomic, so check the file if verification fails and keep an independent backup of important documents.

Choose **Files**, then **Forget folder**, to remove access. Starting a new chat also clears the selection. File commands/results are transient and aren't restored from saved chat history.

## Chat privacy on Windows and Android

[Read the Frankesso privacy policy on Bunhouse Labs](https://bunhouselabs.com/frankesso/privacy/).

The desktop and Android chat apps keep one current conversation on your device. Closing the app does not erase it. Reopen Frankesso to pick up where you left off. Your chat is not uploaded or synced.

Select the **+** (New Chat), then confirm to erase the current conversation and clear its context. Cancelling keeps the chat. Frankesso does not offer a saved notes list or a way to reopen prior chats in these apps. New Chat does not remove the app, its settings, its bundled model, or separate developer CLI data.

On Windows, the v2 desktop app stores its current conversation in `%LOCALAPPDATA%\Frankesso\chat-state\desktop-active.json`. It is not encrypted by Frankesso. Uninstalling the app does not delete this desktop chat file; clear it with **New Chat** first if you do not want it retained. On Android, the conversation lives in the app’s private no-backup storage and is removed when the app is uninstalled. Frankesso declares no Android manifest permissions, including internet access. The system file picker can grant access to a local folder you select; file-enabled turns do not enter saved chat history. Its Android backup rules exclude app data from cloud backup and from Android device-to-device transfer. Frankesso does not add encryption to chat files; any device-level storage protection is provided by the operating system.
