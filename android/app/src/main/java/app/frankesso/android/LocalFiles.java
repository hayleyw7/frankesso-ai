package app.frankesso.android;

import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Local-only, session-scoped Android document tree. Never accepts model-supplied URIs. */
final class LocalFiles {
    private static final String LOCAL = "com.android.externalstorage.documents";
    private static final String[] COLUMNS = {
            DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME,
            DocumentsContract.Document.COLUMN_MIME_TYPE,
            DocumentsContract.Document.COLUMN_FLAGS
    };
    private final ContentResolver resolver;
    private final Uri tree;
    private final boolean writable;
    private final String root;
    private record Entry(String id, String name, String mime, int flags) {
        boolean directory() { return DocumentsContract.Document.MIME_TYPE_DIR.equals(mime); }
    }

    LocalFiles(ContentResolver resolver, Uri tree, boolean writable) {
        if (tree == null || !"content".equals(tree.getScheme()) ||
                !LOCAL.equals(tree.getAuthority()) || !DocumentsContract.isTreeUri(tree))
            throw new IllegalArgumentException("Choose a folder from local device storage.");
        this.resolver = resolver;
        this.tree = tree;
        this.writable = writable;
        root = DocumentsContract.getTreeDocumentId(tree);
    }

    private Uri document(String id) {
        return DocumentsContract.buildDocumentUriUsingTree(tree, id);
    }

    private List<Entry> children(String id) throws IOException {
        var result = new ArrayList<Entry>();
        Uri folder = DocumentsContract.buildChildDocumentsUriUsingTree(tree, id);
        try (Cursor cursor = resolver.query(folder, COLUMNS, null, null, null)) {
            if (cursor == null) throw new IOException("Folder unavailable.");
            while (cursor.moveToNext()) {
                if (result.size() >= 500) throw new IOException("Folder exceeds the 500 entry limit.");
                result.add(new Entry(cursor.getString(0), cursor.getString(1), cursor.getString(2), cursor.getInt(3)));
            }
        }
        return result;
    }

    private Entry resolve(String path) throws IOException {
        Entry entry = new Entry(root, "", DocumentsContract.Document.MIME_TYPE_DIR, 0);
        if (path.isEmpty()) return entry;
        // Re-validate at the boundary, not just at the command parser.
        FileCommand.parse("/read " + path);
        for (String part : path.split("/")) {
            if (!entry.directory()) throw new IOException("Not a folder.");
            Entry match = null;
            for (Entry child : children(entry.id)) {
                if (!part.equals(child.name)) continue;
                if (match != null) throw new IOException("Ambiguous file name.");
                match = child;
            }
            if (match == null) throw new IOException("File not found in the chosen folder.");
            entry = match;
        }
        return entry;
    }

    String list(String path) throws IOException {
        Entry dir = resolve(path);
        if (!dir.directory()) throw new IOException("Not a folder.");
        StringBuilder result = new StringBuilder();
        for (Entry child : children(dir.id)) {
            String line = child.name + (child.directory() ? "/" : "") + "\n";
            if (result.length() + line.length() > 5000) {
                result.append("… (listing truncated)");
                break;
            }
            result.append(line);
        }
        return result.length() == 0 ? "Folder is empty." : result.toString();
    }

    String find(String path, String query) throws IOException {
        // Bound total traversal, depth and output. No content or arbitrary URI traversal.
        StringBuilder result = new StringBuilder();
        Entry start = resolve(path);
        if (!start.directory()) throw new IOException("Not a folder.");
        int[] budget = {500};
        findIn(start, path.isEmpty() ? "" : path + "/", query.toLowerCase(java.util.Locale.ROOT), 0, budget, result);
        if (budget[0] <= 0) result.append("… (search truncated)");
        return result.length() == 0 ? "No matching names." : result.toString();
    }

    private void findIn(Entry dir, String prefix, String query, int depth, int[] budget, StringBuilder out)
            throws IOException {
        if (depth > 5) return;
        for (Entry child : children(dir.id)) {
            if (budget[0]-- <= 0 || out.length() >= 5000) { budget[0] = 0; return; }
            String name = prefix + child.name;
            if (child.name.toLowerCase(java.util.Locale.ROOT).contains(query)) out.append(name).append(child.directory() ? "/" : "").append("\n");
            if (child.directory()) findIn(child, name + "/", query, depth + 1, budget, out);
        }
    }

    private String read(Entry entry) throws IOException {
        if (entry.directory() || entry.mime == null || !entry.mime.startsWith("text/"))
            throw new IOException("Only plain-text documents are supported.");
        try (var stream = resolver.openInputStream(document(entry.id))) {
            if (stream == null) throw new IOException("File unavailable.");
            var out = new ByteArrayOutputStream();
            byte[] buffer = new byte[512];
            int count;
            while ((count = stream.read(buffer)) != -1) {
                if (out.size() + count > FileCommand.MAX_TEXT)
                    throw new IOException("File exceeds the 1 KiB text limit.");
                out.write(buffer, 0, count);
            }
            String text = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(out.toByteArray())).toString();
            if (text.indexOf(0) >= 0) throw new IOException("Binary file is not supported.");
            return text;
        }
    }

    String read(String path) throws IOException { return read(resolve(path)); }

    record Proposal(String path, String id, String original, String replacement) { }

    Proposal propose(String path, String original, String replacement) throws IOException {
        Entry entry = resolve(path);
        if (!writable || (entry.flags & DocumentsContract.Document.FLAG_SUPPORTS_WRITE) == 0)
            throw new IOException("This file is read-only.");
        if (replacement.isEmpty() || FileCommand.size(replacement) > FileCommand.MAX_TEXT ||
                replacement.indexOf(0) >= 0 || replacement.contains("<|"))
            throw new IOException("Replacement is empty, too large, or not safe text.");
        if (!read(entry).equals(original)) throw new IOException("File changed while preparing the edit.");
        return new Proposal(path, entry.id, original, replacement);
    }

    void apply(Proposal proposal) throws IOException {
        Entry entry = resolve(proposal.path);
        if (!writable || !entry.id.equals(proposal.id)
                || (entry.flags & DocumentsContract.Document.FLAG_SUPPORTS_WRITE) == 0
                || !read(entry).equals(proposal.original))
            throw new IOException("The file or its permissions changed; nothing was written.");
        byte[] bytes = proposal.replacement.getBytes(StandardCharsets.UTF_8);
        try (var out = resolver.openOutputStream(document(entry.id), "wt")) {
            if (out == null) throw new IOException("Could not open file for editing.");
            out.write(bytes);
            out.flush();
        }
        if (!read(entry).equals(proposal.replacement)) throw new IOException("Could not verify saved contents.");
    }
}
