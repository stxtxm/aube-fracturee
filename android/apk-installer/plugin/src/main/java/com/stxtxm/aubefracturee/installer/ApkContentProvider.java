package com.stxtxm.aubefracturee.installer;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;

public final class ApkContentProvider extends ContentProvider {
    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public String getType(Uri uri) {
        return "application/vnd.android.package-archive";
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        File apk;
        try {
            apk = resolveApk(uri);
        } catch (IOException | SecurityException error) {
            return null;
        }

        String[] columns = projection != null
                ? projection
                : new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor cursor = new MatrixCursor(columns);
        Object[] values = new Object[columns.length];
        for (int i = 0; i < columns.length; i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(columns[i])) {
                values[i] = apk.getName();
            } else if (OpenableColumns.SIZE.equals(columns[i])) {
                values[i] = apk.length();
            }
        }
        cursor.addRow(values);
        return cursor;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) {
            throw new FileNotFoundException("APK provider is read-only");
        }
        try {
            return ParcelFileDescriptor.open(resolveApk(uri), ParcelFileDescriptor.MODE_READ_ONLY);
        } catch (IOException | SecurityException error) {
            throw new FileNotFoundException("APK is not inside the application's private storage");
        }
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException();
    }

    private File resolveApk(Uri uri) throws IOException {
        String path = uri.getQueryParameter("path");
        if (path == null) {
            throw new SecurityException("Missing APK path");
        }
        File apk = new File(path).getCanonicalFile();
        Context context = getContext();
        if (context == null || !apk.isFile()) {
            throw new FileNotFoundException("APK does not exist");
        }
        if (isInside(apk, context.getFilesDir()) || isInside(apk, context.getExternalFilesDir(null))) {
            return apk;
        }
        throw new SecurityException("APK path is outside the application's private storage");
    }

    private boolean isInside(File file, File root) throws IOException {
        if (root == null) {
            return false;
        }
        String rootPath = root.getCanonicalPath() + File.separator;
        return file.getCanonicalPath().startsWith(rootPath);
    }
}
