package app.frankesso.android;

import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import java.util.regex.Pattern;

/** Local app-private transcripts; nothing is uploaded or included in Android backup. */
final class ChatArchive {
    private static final int VERSION = 1;
    static final int MAX_TURNS = 2000;
    private static final Pattern ID = Pattern.compile("[0-9a-f-]{36}");
    private final Path folder;

    static final class Turn {
        final String input;
        final String reply;
        final boolean remember;
        Turn(String input, String reply, boolean remember) {
            this.input = input;
            this.reply = reply;
            this.remember = remember;
        }
    }

    static final class Entry {
        final String id;
        final String title;
        final long updated;
        Entry(String id, String title, long updated) {
            this.id = id;
            this.title = title;
            this.updated = updated;
        }
    }

    ChatArchive(Path folder) { this.folder = folder; }

    static String newId() { return UUID.randomUUID().toString(); }

    private Path chatFile(String id) throws IOException {
        if (id == null || !ID.matcher(id).matches()) throw new IOException("Invalid chat ID.");
        return folder.resolve(id + ".chat");
    }

    String active() throws IOException {
        Path marker = folder.resolve("active");
        if (!Files.exists(marker)) return null;
        try (var input = new DataInputStream(Files.newInputStream(marker))) {
            String id = input.readUTF();
            return Files.exists(chatFile(id)) ? id : null;
        }
    }

    void activate(String id) throws IOException {
        Path marker = folder.resolve("active");
        if (id == null) Files.deleteIfExists(marker);
        else {
            if (!Files.exists(chatFile(id))) throw new IOException("Chat does not exist.");
            writeAtomic(marker, output -> output.writeUTF(id));
        }
    }

    void save(String id, List<Turn> turns) throws IOException {
        if (turns.isEmpty() || turns.size() > MAX_TURNS) throw new IOException("Invalid chat size.");
        Path target = chatFile(id);
        writeAtomic(target, output -> {
            output.writeInt(VERSION);
            output.writeUTF(title(turns.get(0).input));
            output.writeInt(turns.size());
            for (Turn turn : turns) {
                output.writeUTF(turn.input);
                output.writeUTF(turn.reply);
                output.writeBoolean(turn.remember);
            }
        });
    }

    private static String title(String input) {
        var summary = input.replaceAll("\\s+", " ").trim();
        int points = summary.codePointCount(0, summary.length());
        return points <= 64 ? summary : summary.substring(0, summary.offsetByCodePoints(0, 63)) + "…";
    }

    List<Turn> load(String id) throws IOException {
        try (var input = new DataInputStream(Files.newInputStream(chatFile(id)))) {
            readTitle(input);
            int count = input.readInt();
            if (count < 1 || count > MAX_TURNS) throw new IOException("Invalid chat size.");
            var turns = new ArrayList<Turn>(count);
            for (int i = 0; i < count; i++) {
                turns.add(new Turn(input.readUTF(), input.readUTF(), input.readBoolean()));
            }
            return turns;
        }
    }

    List<Entry> list() throws IOException {
        var results = new ArrayList<Entry>();
        if (!Files.exists(folder)) return results;
        try (DirectoryStream<Path> files = Files.newDirectoryStream(folder, "*.chat")) {
            for (Path path : files) {
                String filename = path.getFileName().toString();
                String id = filename.substring(0, filename.length() - 5);
                if (!ID.matcher(id).matches()) continue;
                try (var input = new DataInputStream(Files.newInputStream(path))) {
                    results.add(new Entry(id, readTitle(input), Files.getLastModifiedTime(path).toMillis()));
                } catch (IOException ignored) {
                    // An unreadable file must not hide the remaining chats or be silently erased.
                }
            }
        }
        results.sort(Comparator.comparingLong((Entry entry) -> entry.updated).reversed()
                .thenComparing(entry -> entry.id));
        return results;
    }

    void delete(String id) throws IOException {
        if (id != null) Files.deleteIfExists(chatFile(id));
        // If the marker still points at the deleted file, active() resolves it to an empty chat.
    }

    private static String readTitle(DataInputStream input) throws IOException {
        if (input.readInt() != VERSION) throw new IOException("Unsupported chat format.");
        return input.readUTF();
    }

    private interface Writer { void write(DataOutputStream output) throws IOException; }

    private void writeAtomic(Path target, Writer writer) throws IOException {
        Files.createDirectories(folder);
        Path temp = Files.createTempFile(folder, "chat-", ".part");
        try {
            try (var output = new DataOutputStream(Files.newOutputStream(temp))) {
                writer.write(output);
            }
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
