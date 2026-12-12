package com.oagin.app.storage;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** SAF-only storage access; OAgin does not request broad filesystem permissions. */
public final class StorageRepository {
    public static final String PREFS = "oagin_storage";
    public static final String TREE_URI = "game_tree_uri";
    private static final int MAX_FILES = 50000;
    private static final int MAX_DEPTH = 16;

    public static final class FileEntry {
        public final String name;
        public final String relativePath;
        public final Uri uri;
        public final boolean directory;
        /** Display name of the selected SAF tree root; separate from relativePath used for staging. */
        public final String rootName;

        public FileEntry(String name, String relativePath, Uri uri, boolean directory) {
            this(name, relativePath, uri, directory, null);
        }

        public FileEntry(String name, String relativePath, Uri uri, boolean directory, String rootName) {
            this.name = name;
            this.relativePath = relativePath;
            this.uri = uri;
            this.directory = directory;
            this.rootName = rootName;
        }

        /** Path used only for game identity heuristics; the staged relative path remains unchanged. */
        public String detectionPath() {
            String path = relativePath == null || relativePath.isEmpty() ? name : relativePath;
            if (rootName == null || rootName.trim().isEmpty()) return path;
            if (path == null || path.isEmpty()) return rootName.trim();
            return rootName.trim() + "/" + path;
        }
    }

    private final Context context;
    public StorageRepository(Context context) { this.context = context.getApplicationContext(); }

    public void saveTree(Uri treeUri) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(TREE_URI, treeUri.toString()).apply();
    }
    public Uri getTree() {
        String raw = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(TREE_URI, null);
        return raw == null ? null : Uri.parse(raw);
    }
    public List<FileEntry> scanSavedTree() throws Exception {
        Uri tree = getTree();
        if (tree == null) return new ArrayList<>();
        List<FileEntry> result = new ArrayList<>();
        Set<String> visitedDocumentIds = new HashSet<>();
        String rootId = DocumentsContract.getTreeDocumentId(tree);
        Uri root = DocumentsContract.buildDocumentUriUsingTree(tree, rootId);
        visitedDocumentIds.add(rootId);
        String rootName = readDisplayName(root);
        walk(tree, root, "", rootName, 0, result, visitedDocumentIds);
        return result;
    }

    private String readDisplayName(Uri document) {
        String[] projection = {DocumentsContract.Document.COLUMN_DISPLAY_NAME};
        try (Cursor cursor = context.getContentResolver().query(document, projection, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                String value = cursor.getString(0);
                if (value != null) return value.trim();
            }
        } catch (RuntimeException ignored) {
            // Some document providers do not expose a queryable tree-root row.
        }
        return "";
    }

    private void walk(Uri tree, Uri parent, String parentPath, String rootName, int depth, List<FileEntry> out,
                      Set<String> visitedDocumentIds) throws Exception {
        if (depth > MAX_DEPTH || out.size() >= MAX_FILES) return;
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getDocumentId(parent));
        String[] projection = {DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE};
        try (Cursor cursor = context.getContentResolver().query(children, projection, null, null, null)) {
            if (cursor == null) return;
            while (cursor.moveToNext() && out.size() < MAX_FILES) {
                String id = cursor.getString(0);
                String name = cursor.getString(1);
                String mime = cursor.getString(2);
                if (name == null) continue;
                boolean directory = DocumentsContract.Document.MIME_TYPE_DIR.equals(mime);
                String path = parentPath.isEmpty() ? name : parentPath + "/" + name;
                Uri documentUri = DocumentsContract.buildDocumentUriUsingTree(tree, id);
                out.add(new FileEntry(name, path, documentUri, directory, rootName));
                if (directory && visitedDocumentIds.add(id)) {
                    walk(tree, documentUri, path, rootName, depth + 1, out, visitedDocumentIds);
                }
            }
        }
    }

    public void addManualFile(Uri uri) {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray files;
        try { files = new JSONArray(prefs.getString("manual_files", "[]")); }
        catch (JSONException e) { files = new JSONArray(); }
        String value = uri.toString();
        for (int i = 0; i < files.length(); i++) if (value.equals(files.optString(i))) return;
        if (files.length() >= 1024) return;
        files.put(value);
        prefs.edit().putString("manual_files", files.toString()).apply();
    }
    public List<FileEntry> getManualFiles() {
        List<FileEntry> result = new ArrayList<>();
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        try {
            JSONArray files = new JSONArray(prefs.getString("manual_files", "[]"));
            for (int i = 0; i < files.length(); i++) {
                Uri uri = Uri.parse(files.getString(i));
                result.add(describeFile(uri));
            }
        } catch (JSONException ignored) { }
        return result;
    }

    public FileEntry describeFile(Uri uri) {
        String name = uri.getLastPathSegment() == null ? "Imported file" : uri.getLastPathSegment();
        try (Cursor cursor = context.getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                String actual = cursor.getString(0);
                if (actual != null) name = actual;
            }
        } catch (Exception ignored) { }
        return new FileEntry(name, name, uri, false);
    }
}
