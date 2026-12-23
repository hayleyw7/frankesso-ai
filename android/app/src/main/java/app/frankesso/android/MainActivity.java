package app.frankesso.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Matrix;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.text.format.DateFormat;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.inputmethod.EditorInfo;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;

public final class MainActivity extends Activity {
    private static final String MODEL_FILENAME = "qwen2.5-1.5b-instruct-q4_k_m.gguf";
    private static final long COPY_RESERVE_BYTES = 32L * 1024 * 1024;
    private static final String SUMMONING = "Summoning…";
    private static final String THINKING = "Thinking…";
    private static final String TYPING = "Typing…";
    private static final Object MODEL_SETUP_LOCK = new Object();
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final AtomicBoolean closing = new AtomicBoolean();
    private final ChatPrompt chat = new ChatPrompt();
    private final List<ChatArchive.Turn> currentTurns = new ArrayList<>();
    private ChatArchive archive;
    private String activeChatId;
    private boolean archiveDirty;
    private NativeModel model; // Worker-owned.
    private Path modelPath;
    private LinearLayout page;
    private ImageView bunny;
    private TextView title;
    private boolean dark;
    private TextView status;
    private LinearLayout transcript;
    private int transcriptLength;
    private ScrollView scroll;
    private EditText composer;
    private Button retryButton;
    private ImageButton newButton;
    private Button filesButton;
    private static final int PICK_LOCAL_TREE = 730;
    private LocalFiles localFiles;
    private boolean transientFiles;
    private ImageButton sendButton;
    private boolean busy;
    private boolean ready;
    private ReplyInProgress generation;

    private static final class ReplyInProgress {
        final String input;
        TextView bubble;
        final AtomicBoolean canceled = new AtomicBoolean();
        String shown = "";

        ReplyInProgress(String input) {
            this.input = input;
        }
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        modelPath = getNoBackupFilesDir().toPath().resolve(MODEL_FILENAME);
        archive = new ChatArchive(getNoBackupFilesDir().toPath().resolve("chats"));
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(14), dp(16), dp(12));
        if (Build.VERSION.SDK_INT >= 30) {
            page.setOnApplyWindowInsetsListener((view, insets) -> {
                var system = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                var ime = insets.getInsets(WindowInsets.Type.ime());
                view.setPadding(dp(16) + system.left, dp(14) + system.top,
                        dp(16) + system.right, dp(12) + Math.max(system.bottom, ime.bottom));
                return WindowInsets.CONSUMED;
            });
            page.setFitsSystemWindows(false);
            getWindow().setDecorFitsSystemWindows(false);
        }

        // Same information order as desktop: brand, status, transcript, message, actions.
        LinearLayout header = row();
        bunny = new ImageView(this);
        bunny.setScaleType(ImageView.ScaleType.FIT_CENTER);
        LinearLayout.LayoutParams bunnySize = new LinearLayout.LayoutParams(dp(42), dp(42));
        bunnySize.gravity = Gravity.TOP;
        header.addView(bunny, bunnySize);
        LinearLayout brand = new LinearLayout(this);
        brand.setOrientation(LinearLayout.VERTICAL);
        brand.setPadding(dp(8), 0, 0, 0);
        title = label("Frankesso", 20);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        brand.addView(title);
        status = label("", 13);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        brand.addView(status, new LinearLayout.LayoutParams(-1, -2));
        header.addView(brand, new LinearLayout.LayoutParams(0, -2, 1));
        filesButton = actionButton(true);
        filesButton.setText("Files");
        filesButton.setContentDescription("Local file access");
        filesButton.setOnClickListener(v -> manageFiles());
        header.addView(filesButton);
        newButton = headerIcon(header, R.drawable.chat_new, "New chat", this::startNewChat);
        LinearLayout.LayoutParams headerSpace = new LinearLayout.LayoutParams(-1, -2);
        headerSpace.bottomMargin = dp(8);
        page.addView(header, headerSpace);

        retryButton = actionButton(false);
        retryButton.setText("Retry setup");
        retryButton.setOnClickListener(v -> prepareModel());
        page.addView(retryButton);

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setVerticalScrollBarEnabled(true);
        scroll.setClipToOutline(true);
        transcript = new LinearLayout(this);
        transcript.setOrientation(LinearLayout.VERTICAL);
        transcript.setPadding(dp(12), dp(10), dp(12), dp(10));
        scroll.addView(transcript, new ScrollView.LayoutParams(-1, -2));
        page.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        composer = new EditText(this);
        composer.setId(View.generateViewId());
        composer.setHint("Message…");
        composer.setInputType(InputType.TYPE_CLASS_TEXT
                | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        composer.setGravity(Gravity.TOP | Gravity.START);
        composer.setMinLines(2);
        composer.setMinimumHeight(dp(48));
        composer.setMaxLines(3);
        composer.setTextSize(16);
        composer.setPadding(dp(10), dp(7), dp(10), dp(7));
        composer.setImeOptions(EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        // Physical keyboards follow desktop; on-screen keyboards can insert a line break.
        composer.setOnKeyListener((v, key, event) -> {
            if ((key != KeyEvent.KEYCODE_ENTER && key != KeyEvent.KEYCODE_NUMPAD_ENTER)
                    || event.isShiftPressed() || event.isAltPressed() || event.isCtrlPressed()) return false;
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) send();
            return true;
        });
        LinearLayout composeRow = row();
        composeRow.setGravity(Gravity.BOTTOM);
        composeRow.setBaselineAligned(false);
        composeRow.addView(composer, new LinearLayout.LayoutParams(0, -2, 1));
        sendButton = iconButton(true);
        setActionIcon(sendButton, R.drawable.chat_send, "Send");
        sendButton.setOnClickListener(v -> send());
        LinearLayout.LayoutParams sendSpace = (LinearLayout.LayoutParams) sendButton.getLayoutParams();
        sendSpace.height = LinearLayout.LayoutParams.MATCH_PARENT;
        sendSpace.setMargins(0, 0, 0, 0);
        sendSpace.setMarginStart(dp(8));
        composeRow.addView(sendButton);
        composer.addOnLayoutChangeListener((view, left, top, right, bottom,
                                           oldLeft, oldTop, oldRight, oldBottom) -> {
            if (bottom - top != oldBottom - oldTop) composer.post(this::syncChatButtonSize);
        });
        LinearLayout.LayoutParams composerSpace = new LinearLayout.LayoutParams(-1, -2);
        composerSpace.topMargin = dp(12);
        page.addView(composeRow, composerSpace);

        setContentView(page);
        applyTheme(getResources().getConfiguration().uiMode);
        prepareModel();
        try {
            String previous = archive.active();
            if (previous != null) showChat(previous, archive.load(previous));
        } catch (IOException e) {
            new AlertDialog.Builder(this).setMessage("Could not restore your current chat.")
                    .setPositiveButton("OK", null).show();
        }
    }

    private void syncChatButtonSize() {
        // Send fills the composer row vertically; its width follows the input height.
        int side = composer.getHeight();
        if (side <= 0) return;
        LinearLayout.LayoutParams sendSize = (LinearLayout.LayoutParams) sendButton.getLayoutParams();
        if (sendSize.width != side) {
            sendSize.width = side;
            sendButton.setLayoutParams(sendSize);
        }
        LinearLayout.LayoutParams newSize = (LinearLayout.LayoutParams) newButton.getLayoutParams();
        if (newSize.width != side || newSize.height != side) {
            newSize.width = side;
            newSize.height = side;
            newButton.setLayoutParams(newSize);
        }
        LinearLayout.LayoutParams bunnySize = (LinearLayout.LayoutParams) bunny.getLayoutParams();
        if (bunnySize.width != side || bunnySize.height != side) {
            bunnySize.width = side;
            bunnySize.height = side;
            bunny.setLayoutParams(bunnySize);
            // The 256px asset has two transparent rows above and below its 252px-tall art.
            // Fit the visible mark to the button's height with uniform scale.
            float scale = side / 252f;
            float centerOffset = (side - 256 * scale) / 2;
            var matrix = new Matrix();
            matrix.setScale(scale, scale);
            matrix.postTranslate(centerOffset, centerOffset);
            bunny.setScaleType(ImageView.ScaleType.MATRIX);
            bunny.setImageMatrix(matrix);
        }
    }

    private ImageButton headerIcon(LinearLayout header, int icon, String label, Runnable action) {
        ImageButton button = iconButton(true);
        setActionIcon(button, icon, label);
        button.setOnClickListener(v -> action.run());
        LinearLayout.LayoutParams space = (LinearLayout.LayoutParams) button.getLayoutParams();
        space.setMargins(0, 0, 0, 0);
        space.gravity = Gravity.TOP;
        header.addView(button);
        return button;
    }

    private boolean saveChat() {
        if (!archiveDirty) return true;
        if (activeChatId == null) activeChatId = ChatArchive.newId();
        try {
            archive.save(activeChatId, currentTurns);
            archive.activate(activeChatId);
            archiveDirty = false;
            return true;
        } catch (IOException e) {
            status.setText("Could not save this chat. Check device storage.");
            return false;
        }
    }

    private void rememberVisibleTurn(String input, String reply, boolean inModelContext) {
        currentTurns.add(new ChatArchive.Turn(input, reply, inModelContext));
        archiveDirty = true;
        saveChat();
        updateControls();
    }

    private void showChat(String id, List<ChatArchive.Turn> turns) {
        activeChatId = id;
        transientFiles = false;
        currentTurns.clear();
        currentTurns.addAll(turns);
        archiveDirty = false;
        chat.clear();
        transcript.removeAllViews();
        transcriptLength = 0;
        composer.setText("");
        // Restore the prompt context even when older bubbles are beyond the display limit.
        for (ChatArchive.Turn turn : turns) {
            if (turn.remember) chat.rememberTurn(turn.input, turn.reply);
        }
        int first = turns.size();
        int visibleChars = 0;
        while (first > 0 && visibleChars < 20_000 && turns.size() - first < 150) {
            ChatArchive.Turn turn = turns.get(--first);
            visibleChars += turn.input.length() + turn.reply.length();
        }
        for (; first < turns.size(); first++) {
            ChatArchive.Turn turn = turns.get(first);
            append(true, turn.input);
            if (!turn.reply.isEmpty()) append(false, turn.reply);
        }
        if (ready) status.setText("Ready.");
        updateControls();
    }

    private void startNewChat() {
        if (!ready || busy) return;
        if (currentTurns.isEmpty() && !transientFiles) return;
        new AlertDialog.Builder(this).setTitle("Start a new chat?")
                .setMessage("This erases the current conversation. You can't reopen it.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("New chat", (dialog, button) -> {
                    try {
                        if (activeChatId != null) archive.delete(activeChatId);
                        localFiles = null;
                        showChat(null, new ArrayList<>());
                    } catch (IOException e) {
                        status.setText("Could not start a new chat. Your conversation was kept.");
                    }
                }).show();
    }

    private void prepareModel() {
        if (busy || ready) return;
        busy = true;
        status.setText(SUMMONING);
        updateControls();
        worker.execute(() -> {
            try {
                synchronized (MODEL_SETUP_LOCK) {
                    if (closing.get()) return;
                    ModelImport.removeInterruptedCopies(modelPath.getParent());
                    if (!ModelImport.isVerified(modelPath, closing::get)) {
                        if (closing.get()) return;
                        long usable = modelPath.getParent().toFile().getUsableSpace();
                        if (usable < ModelImport.MODEL_BYTES + COPY_RESERVE_BYTES) {
                            complete(false, "Free at least 1.16 GB of device storage, then tap Retry setup.");
                            return;
                        }
                        unpackBundledModel();
                    }
                }
                if (closing.get()) return;
                onUi(() -> status.setText(SUMMONING));
                loadModel();
            } catch (IOException e) {
                complete(false, "Could not prepare offline chat. Check storage and retry. If it still fails, check the installer download.");
            } catch (RuntimeException | LinkageError e) {
                complete(false, "Could not start the offline model on this phone.");
            }
        });
    }

    private void unpackBundledModel() throws IOException {
        onUi(() -> status.setText("Preparing offline chat… 0%"));
        try (InputStream input = getAssets().open(MODEL_FILENAME, android.content.res.AssetManager.ACCESS_STREAMING)) {
            int[] lastProgress = {0};
            ModelImport.copyVerified(input, modelPath, ModelImport.MODEL_BYTES, ModelImport.MODEL_SHA256,
                    closing::get, copied -> {
                        int percent = (int) (copied * 100 / ModelImport.MODEL_BYTES);
                        if (percent != 100 && percent - lastProgress[0] < 5) return;
                        lastProgress[0] = percent;
                        onUi(() -> status.setText("Preparing offline chat… " + percent + "%"));
                    });
        }
    }

    private void loadModel() {
        if (closing.get()) return;
        if (model == null) model = new NativeModel();
        model.open(modelPath.toString());
        complete(true, "Ready.");
    }

    private void send() {
        if (!ready || busy) return;
        String input = composer.getText().toString().trim();
        if (input.isEmpty()) return;
        if (currentTurns.size() >= ChatArchive.MAX_TURNS) {
            status.setText("This chat is full. Start a new chat to keep going.");
            return;
        }
        if (FileCommand.isFileCommand(input)) {
            sendFileCommand(input);
            return;
        }
        LocalDateTime local = LocalDateTime.now();
        boolean use24Hour = DateFormat.is24HourFormat(this);
        String prompt;
        try {
            prompt = chat.format(input);
        } catch (IllegalArgumentException e) {
            status.setText(e.getMessage());
            return;
        }
        composer.setText("");
        append(true, input);
        String preset = "test".equalsIgnoreCase(input)
                ? ChatPrompt.TEST_REPLY : ChatPrompt.deviceClockReply(input, local, use24Hour);
        if (preset == null) preset = ChatPrompt.capabilityReply(input);
        if (preset == null) preset = chat.clarificationReply(input);
        if (preset == null) preset = ChatPrompt.personaReply(input);
        if (preset != null) {
            append(false, preset);
            // Keep persona replies out of model context, but preserve a clarification for the follow-up.
            boolean keepContext = preset.equals(ChatPrompt.COUNTRY_CLARIFICATION);
            if (keepContext) chat.rememberTurn(input, preset);
            status.setText("Ready.");
            rememberVisibleTurn(input, preset, keepContext);
            return;
        }
        ReplyInProgress reply = new ReplyInProgress(input);
        generation = reply;
        busy = true;
        status.setText(THINKING);
        updateControls();
        worker.execute(() -> {
            try {
                Consumer<String> progress = partial -> onUi(() -> {
                    if (generation == reply && !reply.canceled.get()) {
                        boolean firstText = reply.shown.isEmpty() && !partial.isEmpty();
                        renderReply(reply, partial);
                        if (firstText) status.setText(TYPING);
                    }
                });
                String text = model.reply(prompt, reply.canceled, progress);
                onUi(() -> finishReply(reply, text, null));
            } catch (TimeoutException e) {
                onUi(() -> finishReply(reply, "", "Reply stopped at the one-minute limit. Try a shorter message."));
            } catch (RuntimeException | LinkageError e) {
                onUi(() -> finishReply(reply, "", "Couldn’t generate a reply. Try a shorter message or clear the chat."));
            }
        });
    }

    private void manageFiles() {
        if (busy) return;
        var dialog = new AlertDialog.Builder(this).setTitle("Local file access")
                .setMessage((localFiles == null ? "No folder selected. " : "A folder is selected for this session. ")
                        + FileCommand.HELP + " Only local plain-text files up to 1 KiB are supported. Edits need confirmation.")
                .setPositiveButton("Choose folder", (d, b) -> {
                    Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
                    picker.putExtra(Intent.EXTRA_LOCAL_ONLY, true);
                    picker.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                    try { startActivityForResult(picker, PICK_LOCAL_TREE); }
                    catch (RuntimeException e) { status.setText("Local folder picker unavailable."); }
                }).setNegativeButton("Close", null);
        if (localFiles != null) dialog.setNeutralButton("Forget folder", (d, b) -> {
            localFiles = null;
            // Drop transient private file turns from the visible transcript.
            showChat(activeChatId, new ArrayList<>(currentTurns));
            status.setText("Folder access removed.");
        });
        dialog.show();
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != PICK_LOCAL_TREE || result != RESULT_OK || data == null) return;
        try {
            if ((data.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION) == 0)
                throw new IllegalArgumentException("No read permission granted.");
            localFiles = new LocalFiles(getContentResolver(), data.getData(),
                    (data.getFlags() & Intent.FLAG_GRANT_WRITE_URI_PERMISSION) != 0);
            showChat(activeChatId, new ArrayList<>(currentTurns));
            status.setText("Local folder selected.");
        } catch (IllegalArgumentException e) {
            status.setText("Choose a folder from local device storage.");
        }
    }

    private void sendFileCommand(String input) {
        if (localFiles == null) { status.setText("Select a local folder using Files first."); return; }
        FileCommand command;
        try { command = FileCommand.parse(input); }
        catch (IllegalArgumentException e) { status.setText(e.getMessage()); return; }
        LocalFiles scope = localFiles;
        transientFiles = true;
        composer.setText("");
        append(true, input);
        busy = true;
        updateControls();
        status.setText(THINKING);
        worker.execute(() -> {
            try {
                if (command.name.equals("/files") || command.name.equals("/find")) {
                    String answer = command.name.equals("/files") ? scope.list(command.path)
                            : scope.find(command.path, command.instruction);
                    onUi(() -> finishFile(answer));
                    return;
                }
                String original = scope.read(command.path);
                if (command.name.equals("/read")) {
                    onUi(() -> finishFile(original.isEmpty() ? "(Empty file)" : original));
                    return;
                }
                String reply = model.reply(FileCommand.modelPrompt(command, original),
                        closing, ignored -> {});
                if (command.name.equals("/ask")) {
                    onUi(() -> finishFile(reply.isEmpty() ? "No reply. Try rephrasing." : reply));
                } else {
                    LocalFiles.Proposal proposal = scope.propose(command.path, original, reply);
                    onUi(() -> previewFileEdit(scope, proposal));
                }
            } catch (IOException | TimeoutException | RuntimeException | LinkageError e) {
                onUi(() -> finishFile("File operation failed. Check the folder, path, and permissions. No edit was approved."));
            }
        });
    }

    private void finishFile(String answer) {
        append(false, answer);
        busy = false;
        status.setText("Ready.");
        updateControls();
        // Never call rememberVisibleTurn or put file data into normal model context.
    }

    private void previewFileEdit(LocalFiles scope, LocalFiles.Proposal proposal) {
        TextView preview = new TextView(this);
        preview.setText("File: " + proposal.path() + "\n\nBefore:\n" + proposal.original()
                + "\n\nAfter:\n" + proposal.replacement());
        preview.setTextIsSelectable(true);
        preview.setPadding(dp(16), dp(12), dp(16), dp(12));
        ScrollView content = new ScrollView(this);
        content.addView(preview);
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("Review file replacement")
                .setView(content)
                .setNegativeButton("Cancel", (d, b) -> finishFile("Edit canceled. File unchanged."))
                .setPositiveButton("Apply edit", (d, b) -> worker.execute(() -> {
                    try {
                        if (closing.get() || localFiles != scope) throw new IOException("Folder access changed.");
                        scope.apply(proposal);
                        onUi(() -> finishFile("Saved and verified: " + proposal.path()));
                    } catch (IOException | RuntimeException e) {
                        onUi(() -> finishFile("Could not verify this edit. Check the file before retrying."));
                    }
                })).create();
        dialog.setOnCancelListener(d -> finishFile("Edit canceled. File unchanged."));
        dialog.show();
    }

    private void renderReply(ReplyInProgress reply, String text) {
        if (!reply.shown.equals(text)) {
            if (reply.bubble == null) reply.bubble = addBubble(false);
            transcriptLength -= reply.bubble.length();
            reply.shown = text;
            setBubbleText(reply.bubble, false, text);
            transcriptLength += reply.bubble.length();
            scrollToLatest();
        }
    }

    private void finishReply(ReplyInProgress reply, String text, String failure) {
        if (generation != reply) return;
        if (!reply.canceled.get() && !text.isEmpty()) renderReply(reply, text);
        trimTranscript();
        if (reply.canceled.get()) {
            status.setText("Reply stopped.");
        } else if (failure != null) {
            status.setText(failure);
        } else if (text.isEmpty()) {
            status.setText("No reply. Try rephrasing.");
        } else {
            chat.rememberTurn(reply.input, text);
            status.setText("Ready.");
        }
        generation = null;
        busy = false;
        rememberVisibleTurn(reply.input, reply.shown, !reply.canceled.get() && failure == null && !text.isEmpty());
    }

    private void complete(boolean available, String message) {
        onUi(() -> {
            ready = available;
            busy = false;
            status.setText(message);
            updateControls();
        });
    }

    private void onUi(Runnable task) {
        runOnUiThread(() -> { if (!closing.get()) task.run(); });
    }

    private void updateControls() {
        retryButton.setVisibility(!busy && !ready ? android.view.View.VISIBLE : android.view.View.GONE);
        boolean canChat = ready && !busy;
        newButton.setEnabled(canChat);
        filesButton.setEnabled(!busy);
        sendButton.setEnabled(canChat);
        composer.setEnabled(canChat);
    }

    private void append(boolean user, String message) {
        TextView bubble = addBubble(user);
        setBubbleText(bubble, user, message);
        transcriptLength += bubble.length();
        trimTranscript();
        scrollToLatest();
    }

    private TextView addBubble(boolean user) {
        TextView bubble = label("", 16);
        bubble.setTextIsSelectable(true);
        bubble.setGravity(Gravity.START);
        LinearLayout.LayoutParams space = new LinearLayout.LayoutParams(-2, -2);
        space.gravity = user ? Gravity.END : Gravity.START;
        space.setMarginStart(user ? dp(48) : 0);
        space.setMarginEnd(user ? 0 : dp(20));
        space.bottomMargin = dp(8);
        applyBubbleTheme(bubble, user);
        transcript.addView(bubble, space);
        return bubble;
    }

    private void setBubbleText(TextView bubble, boolean user, String message) {
        String speaker = user ? "You" : "Frankesso";
        bubble.setText(message);
        bubble.setContentDescription(speaker + ": " + message);
    }

    private void applyBubbleTheme(TextView bubble, boolean user) {
        bubble.setTextColor(foregroundColor());
        bubble.setHighlightColor(feedbackColor());
        int assistantFill = (foregroundColor() & 0x00ffffff) | (dark ? 0x25000000 : 0x1c000000);
        bubble.setBackground(surface(user ? feedbackColor() : assistantFill));
        bubble.setPadding(dp(10), dp(7), dp(10), dp(7));
    }

    private void trimTranscript() {
        if (transcriptLength <= 24_000) return;
        while (transcriptLength > 20_000 && transcript.getChildCount() > 1) {
            transcriptLength -= ((TextView) transcript.getChildAt(0)).length();
            transcript.removeViewAt(0);
        }
    }

    private void scrollToLatest() {
        scroll.post(() -> scroll.smoothScrollTo(0, transcript.getHeight()));
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    private TextView label(String text, int size) {
        TextView label = new TextView(this);
        label.setText(text);
        label.setTextSize(size);
        return label;
    }

    private int backgroundColor() { return getColor(dark ? R.color.ink : R.color.cream); }
    private int foregroundColor() { return getColor(dark ? R.color.cream : R.color.ink); }
    private int mutedColor() { return getColor(dark ? R.color.cream_muted : R.color.ink_muted); }
    private int feedbackColor() { return getColor(dark ? R.color.cream_feedback : R.color.ink_feedback); }

    private static boolean systemUsesDark(int uiMode) {
        return (uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
    }

    @Override public void onConfigurationChanged(Configuration configuration) {
        super.onConfigurationChanged(configuration);
        if (dark != systemUsesDark(configuration.uiMode)) applyTheme(configuration.uiMode);
    }

    private void applyTheme(int uiMode) {
        dark = systemUsesDark(uiMode);
        page.setBackgroundColor(getColor(R.color.shell));
        title.setTextColor(getColor(R.color.cream));
        status.setTextColor(getColor(R.color.cream));
        composer.setTextColor(foregroundColor());
        bunny.setImageResource(R.drawable.frankesso_full_dark);
        scroll.setBackground(field(false));
        for (int i = 0; i < transcript.getChildCount(); i++) {
            TextView bubble = (TextView) transcript.getChildAt(i);
            applyBubbleTheme(bubble, ((LinearLayout.LayoutParams) bubble.getLayoutParams()).gravity == Gravity.END);
        }
        composer.setHintTextColor(mutedColor());
        composer.setHighlightColor(feedbackColor());
        composer.setBackground(field(true));
        composer.setPadding(dp(10), dp(7), dp(10), dp(7));
        if (Build.VERSION.SDK_INT >= 29 && composer.getTextCursorDrawable() != null) {
            var cursor = composer.getTextCursorDrawable().mutate();
            cursor.setTint(foregroundColor());
            composer.setTextCursorDrawable(cursor);
        }
        for (View button : new View[]{retryButton, newButton, sendButton, filesButton}) {
            applyButtonTheme(button, button == sendButton || button == newButton || button == filesButton);
        }

        if (Build.VERSION.SDK_INT >= 30) {
            if (Build.VERSION.SDK_INT < 35) {
                getWindow().setStatusBarColor(android.graphics.Color.TRANSPARENT);
                getWindow().setNavigationBarColor(android.graphics.Color.TRANSPARENT);
            }
            WindowInsetsController controller = getWindow().getInsetsController();
            int lightBars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                    | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if (controller != null) controller.setSystemBarsAppearance(0, lightBars);
        } else {
            // On older versions the OS draws opaque app-colored system bars.
            getWindow().setStatusBarColor(getColor(R.color.shell));
            getWindow().setNavigationBarColor(getColor(R.color.shell));
            View decor = getWindow().getDecorView();
            int lightBars = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            decor.setSystemUiVisibility(decor.getSystemUiVisibility() & ~lightBars);
        }
    }

    private GradientDrawable surface(int color) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(10));
        return shape;
    }

    private GradientDrawable field(boolean input) {
        GradientDrawable shape = surface(backgroundColor());
        if (!dark) shape.setStroke(dp(1), input ? foregroundColor() : mutedColor());
        return shape;
    }

    private Button actionButton(boolean primary) {
        Button button = new Button(this);
        button.setAllCaps(false);
        applyButtonTheme(button, primary);
        button.setMinHeight(dp(48));
        LinearLayout.LayoutParams space = new LinearLayout.LayoutParams(-2, -2);
        space.setMargins(dp(4), dp(4), dp(4), dp(4));
        button.setLayoutParams(space);
        return button;
    }

    private ImageButton iconButton(boolean primary) {
        ImageButton button = new ImageButton(this);
        button.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        LinearLayout.LayoutParams space = new LinearLayout.LayoutParams(dp(48), dp(48));
        space.setMargins(dp(4), dp(4), dp(4), dp(4));
        button.setLayoutParams(space);
        applyButtonTheme(button, primary);
        return button;
    }

    private void setActionIcon(ImageButton button, int resource, String label) {
        button.setImageResource(resource);
        button.setContentDescription(label);
        button.setTooltipText(label);
    }

    private void applyButtonTheme(View button, boolean primary) {
        int[] disabledState = {-android.R.attr.state_enabled};
        int[] focusState = {android.R.attr.state_enabled, android.R.attr.state_focused};
        int[] defaultState = {};
        int shell = getColor(R.color.shell);
        int cream = getColor(R.color.cream);
        int charcoal = getColor(R.color.action_charcoal);
        int feedback = getColor(R.color.cream_feedback);
        boolean icon = button instanceof ImageButton;
        int disabledInk = icon ? getColor(R.color.action_disabled_icon)
                : (cream & 0x00ffffff) | 0x66000000;
        var content = new ColorStateList(new int[][]{disabledState, defaultState},
                new int[]{disabledInk, cream});
        if (icon) ((ImageButton) button).setImageTintList(content);
        if (button instanceof Button) ((Button) button).setTextColor(content);

        int normalFill = primary ? charcoal : shell;
        int disabledFill = primary ? getColor(R.color.action_disabled_fill) : shell;
        GradientDrawable focused = surface(normalFill);
        focused.setStroke(dp(2), cream);
        StateListDrawable fill = new StateListDrawable();
        fill.addState(disabledState, surface(disabledFill));
        fill.addState(focusState, focused);
        fill.addState(defaultState, surface(normalFill));
        button.setBackgroundTintList(null);
        button.setBackground(new RippleDrawable(ColorStateList.valueOf(feedback), fill,
                surface(android.graphics.Color.WHITE)));
        button.setPadding(dp(12), 0, dp(12), 0);
    }

    private LinearLayout row() {
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER_VERTICAL);
        return row;
    }

    @Override protected void onDestroy() {
        closing.set(true);
        if (generation != null) {
            generation.canceled.set(true);
            model.cancel();
        }
        worker.execute(() -> { if (model != null) model.close(); });
        worker.shutdown();
        super.onDestroy();
    }
}
