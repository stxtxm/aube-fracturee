package com.stxtxm.aubefracturee.installer;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.util.Log;

import org.godotengine.godot.Godot;
import org.godotengine.godot.plugin.GodotPlugin;
import org.godotengine.godot.plugin.UsedByGodot;

import java.io.File;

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
        return "started";
    }

    @UsedByGodot
    public String install_apk(String absolutePath) {
        return installApk(absolutePath);
    }
}
