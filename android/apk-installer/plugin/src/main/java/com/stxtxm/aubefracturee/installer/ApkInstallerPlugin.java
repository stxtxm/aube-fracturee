package com.stxtxm.aubefracturee.installer;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.util.Log;

import org.godotengine.godot.Godot;
import org.godotengine.godot.plugin.GodotPlugin;
import org.godotengine.godot.plugin.UsedByGodot;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.OutputStream;

public final class ApkInstallerPlugin extends GodotPlugin {
    private static final String TAG = "ApkInstaller";

    public ApkInstallerPlugin(Godot godot) {
        super(godot);
    }

    @Override
    public String getPluginName() {
        return "ApkInstaller";
    }

    @UsedByGodot
    public String installApk(String absolutePath) {
        Activity activity = getActivity();
        File apk = new File(absolutePath);
        if (activity == null || !apk.isFile() || !apk.canRead()) {
            return "missing";
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                && !activity.getPackageManager().canRequestPackageInstalls()) {
            runOnHostThread(() -> {
                Intent settings = new Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + activity.getPackageName()));
                activity.startActivity(settings);
            });
            return "permission_required";
        }

        String sessionResult = installWithPackageInstaller(activity, apk);
        if ("started".equals(sessionResult)) {
            return sessionResult;
        }
        Log.w(TAG, "PackageInstaller session failed; trying the system APK installer");
        launchIntentInstaller(activity, apk);
        return "started_fallback";
    }

    private String installWithPackageInstaller(Activity activity, File apk) {
        PackageInstaller packageInstaller = activity.getPackageManager().getPackageInstaller();
        int sessionId = -1;
        try {
            PackageInstaller.SessionParams params =
                    new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            params.setSize(apk.length());
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED);
            }
            sessionId = packageInstaller.createSession(params);

            try (PackageInstaller.Session session = packageInstaller.openSession(sessionId);
                    FileInputStream input = new FileInputStream(apk);
                    OutputStream output = session.openWrite("base.apk", 0, apk.length())) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                }
                session.fsync(output);

                Intent statusIntent = new Intent(activity, ApkInstallReceiver.class);
                statusIntent.setAction(activity.getPackageName() + ".APK_INSTALL_STATUS." + sessionId);
                int flags = PendingIntent.FLAG_UPDATE_CURRENT;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    flags |= PendingIntent.FLAG_MUTABLE;
                }
                PendingIntent statusPendingIntent =
                        PendingIntent.getBroadcast(activity, sessionId, statusIntent, flags);
                session.commit(statusPendingIntent.getIntentSender());
            }
            return "started";
        } catch (IOException | RuntimeException error) {
            if (sessionId >= 0) {
                try {
                    packageInstaller.abandonSession(sessionId);
                } catch (RuntimeException cleanupError) {
                    Log.w(TAG, "Unable to abandon the failed install session", cleanupError);
                }
            }
            Log.e(TAG, "Unable to stage the APK with PackageInstaller", error);
            return "failed";
        }
    }

    private void launchIntentInstaller(Activity activity, File apk) {
        runOnHostThread(() -> {
            try {
                Uri apkUri = new Uri.Builder()
                        .scheme("content")
                        .authority(activity.getPackageName() + ".apkprovider")
                        .appendQueryParameter("path", apk.getAbsolutePath())
                        .build();
                Intent install = new Intent(Intent.ACTION_INSTALL_PACKAGE);
                install.setDataAndType(apkUri, "application/vnd.android.package-archive");
                install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                install.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                activity.startActivity(install);
            } catch (Exception error) {
                Log.e(TAG, "Unable to open the Android package installer", error);
            }
        });
    }

    @UsedByGodot
    public String install_apk(String absolutePath) {
        return installApk(absolutePath);
    }
}
