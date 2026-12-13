# Frankesso v2 privacy policy

This policy covers Frankesso v2 for Windows and Android. It does not describe the separate v0.1.0 command-line preview.

## Offline processing

Frankesso v2 runs the bundled model on your device. It does not send prompts or replies to Bunhouse Labs or a model provider. The apps have no analytics, account sign-in, cloud sync, or in-app downloads. Android requests no app permissions, including internet access. On Windows, the app sends prompts to its own local model process over the loopback interface, not to an internet server.

## Your current conversation

The Windows and Android chat apps keep one active conversation on your device so you can reopen it. Select **+** (New Chat) and confirm to delete the current conversation and clear its context. There is no archive or separate saved-notes feature in these chat apps.

On Android, the conversation is in app-private storage excluded from Android backup; Frankesso also configures Android to exclude app data from cloud backups and device-to-device transfers. Uninstalling removes the app's local data. On Windows, uninstalling keeps the current conversation file under `%LOCALAPPDATA%\Frankesso\chat-state`; clear it in the app first if you do not want it retained. Frankesso does not add encryption to the local chat files. Device-level protection depends on your operating system and settings.

Deleting an active chat does not delete the bundled model or erase separate developer CLI data, older preview files, or copies stored independently by you or your operating system.

## Optional Windows developer CLI

The developer CLI uses separate local chats and notes. Its local file tools use a temporary work area and folders you explicitly approve. A file edit requires approval, and the app can leave approved outputs and backups in those folders. Remove those files separately if you do not want to keep them. In v2, the developer CLI does not offer web search.

## Contact

Email [bunhouselabs@gmail.com](mailto:bunhouselabs@gmail.com) with privacy questions.
