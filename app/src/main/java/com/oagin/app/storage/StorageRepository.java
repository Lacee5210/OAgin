package com.oagin.app.storage;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONException;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** SAF and managed OAgin shared-storage access. */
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
        public FileEntry(String name, String relativePath, Uri uri, boolean directory) {
            this.name = name;
            this.relativePath = relativePath;
            this.uri = uri;
            this.directory = directory;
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

    /**
     * Stable cache key for the current scan sources. External file changes inside
     * OAgin/Games require an explicit rescan; permission, SAF tree or manual-file
     * changes automatically invalidate the persisted index.
     */
    public String scanSourceKey() {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        Uri tree = getTree();
        boolean treeReadGranted = false;
        if (tree != null) {
            try {
                for (android.content.UriPermission permission
                        : context.getContentResolver().getPersistedUriPermissions()) {
                    if (tree.equals(permission.getUri()) && permission.isReadPermission()) {
                        treeReadGranted = true;
                        break;
                    }
                }
            } catch (RuntimeException ignored) {
                // Older providers can expose a usable grant without listing it in persisted permissions.
                treeReadGranted = true;
            }
        }
        StringBuilder catalog = new StringBuilder();
        for (GameDefinition game : GameCatalog.all()) {
            catalog.append("|game=").append(game.id);
            for (String pattern : game.dataPatterns) catalog.append("|file=").append(pattern);
            for (String engineId : game.engineIds) catalog.append("|engine=").append(engineId);
            for (String extension : game.modExtensions) catalog.append("|mod=").append(extension);
        }
        String material = "v2|catalog=" + catalog
                + "|shared=" + OAginPublicStorage.hasAccess(context)
                + "|tree=" + (tree == null ? "" : tree.toString())
                + "|treeRead=" + treeReadGranted
                + "|manual=" + prefs.getString("manual_files", "[]");
        try {
            java.security.MessageDigest digest = java.security.MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(material.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder output = new StringBuilder(64);
            for (byte value : hash) output.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (Exception e) {
            return Integer.toHexString(material.hashCode());
        }
    }
    /**
     * Scans OAgin/Games when Android's all-files access is enabled. Shared files are
     * exposed as file:// URIs; FileStager copies them into the same private profile
     * directories used by the existing SAF import path.
     */
    public List<FileEntry> scanOaginGamesDirectory() throws IOException {
        List<FileEntry> result = new ArrayList<>();
        if (!OAginPublicStorage.hasAccess(context)) return result;
        File gamesRoot = new File(OAginPublicStorage.ensureCreated(context), OAginStorageLayout.GAMES_NAME)
                .getCanonicalFile();
        if (!gamesRoot.isDirectory()) throw new IOException("OAgin/Games is not available.");
        walkSharedDirectory(gamesRoot, gamesRoot, "", 0, result);
        return result;
    }

    private void walkSharedDirectory(File root, File directory, String parentPath,
                                     int depth, List<FileEntry> out) throws IOException {
        if (depth > MAX_DEPTH || out.size() >= MAX_FILES) return;
        File[] children = directory.listFiles();
        if (children == null) throw new IOException("Could not read the OAgin/Games folder.");
        Arrays.sort(children, Comparator.comparing(File::getName, String.CASE_INSENSITIVE_ORDER));
        String rootPrefix = root.getPath() + File.separator;
        for (File child : children) {
            if (out.size() >= MAX_FILES) break;
            if (Files.isSymbolicLink(child.toPath())) continue;
            File canonical = child.getCanonicalFile();
            if (!canonical.getPath().startsWith(rootPrefix)) continue;
            boolean isDirectory = child.isDirectory();
            if (!isDirectory && !child.isFile()) continue;
            String path = parentPath.isEmpty() ? child.getName() : parentPath + "/" + child.getName();
            out.add(new FileEntry(child.getName(), path, Uri.fromFile(canonical), isDirectory));
            if (isDirectory) walkSharedDirectory(root, canonical, path, depth + 1, out);
        }
    }

    public List<FileEntry> scanSavedTree() throws Exception {
        Uri tree = getTree();
        if (tree == null) return new ArrayList<>();
        List<FileEntry> result = new ArrayList<>();
        Set<String> visitedDocumentIds = new HashSet<>();
        String rootId = DocumentsContract.getTreeDocumentId(tree);
        Uri root = DocumentsContract.buildDocumentUriUsingTree(tree, rootId);
        visitedDocumentIds.add(rootId);
        // Preserve the selected root name as a relative-path prefix. The
        // Jedi inspector uses the recognised Jedi title-parent folder names
        // and requires assets0.pk3 directly beneath that installation's base/.
        String rootName = readDocumentDisplayName(root);
        walk(tree, root, rootName, 0, result, visitedDocumentIds);
        return result;
    }

    private String readDocumentDisplayName(Uri documentUri) {
        try (Cursor cursor = context.getContentResolver().query(documentUri,
                new String[]{DocumentsContract.Document.COLUMN_DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                String name = cursor.getString(0);
                return name == null ? "" : name.trim();
            }
        } catch (Exception ignored) {
            // The child-document walk below remains authoritative for access errors.
        }
        return "";
    }

    static String appendRootDisplayName(String rootName, String relativePath) {
        String root = rootName == null ? "" : rootName.trim();
        String child = relativePath == null ? "" : relativePath.trim();
        while (root.endsWith("/")) root = root.substring(0, root.length() - 1);
        while (child.startsWith("/")) child = child.substring(1);
        if (root.isEmpty()) return child;
        if (child.isEmpty()) return root;
        return root + "/" + child;
    }

    private void walk(Uri tree, Uri parent, String parentPath, int depth, List<FileEntry> out,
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
                String path = appendRootDisplayName(parentPath, name);
                Uri documentUri = DocumentsContract.buildDocumentUriUsingTree(tree, id);
                out.add(new FileEntry(name, path, documentUri, directory));
                if (directory && visitedDocumentIds.add(id)) {
                    walk(tree, documentUri, path, depth + 1, out, visitedDocumentIds);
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
