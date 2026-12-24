# ![Frankesso](assets/frankesso-social-preview.png)

**Fully offline AI assistant. Lightweight by design. Built for privacy.**

Frankesso is an AI chat app for Windows and Android. Chats run on your device, with no account, web search, telemetry, cloud fallback, or chat syncing.

## Download

[Download Frankesso](https://bunhouselabs.com/frankesso/) for Windows or Android.

- **Windows:** Windows x64 with an AVX2-capable processor. The installer is unsigned, so Windows may show a warning. Setup needs an internet connection once to download and verify the 2.5 GB model. After installation, chat works offline.
- **Android:** 64-bit ARM devices running Android 8 or later. The signed APK includes its model and installs outside Google Play. No additional model download is required.

## Using Frankesso

Open the app, wait for it to finish preparing the model, and start chatting. Frankesso keeps one active conversation locally, which is restored when you reopen the app. Select the plus button and confirm **New Chat** to erase the conversation and start over.

The Windows app uses Qwen3-4B (Q4_K_M), and Android uses Qwen2.5-1.5B-Instruct (Q4_K_M). These small models can make mistakes and have limited context.

## Privacy

Your conversations stay on your device. Frankesso does not encrypt the local chat files itself. Uninstalling the Windows app leaves the current chat file behind, so clear it with **New Chat** first if you do not want it retained. Uninstalling the Android app removes its local conversation.

[Read the privacy policy](https://bunhouselabs.com/frankesso/privacy/).

## License

Frankesso's original source code and documentation are available under the [MIT License](LICENSE). Separately installed models, runtimes, and libraries have their own licenses; see [third-party components](THIRD_PARTY_NOTICES.md).
