package com.stxtxm.aubefracturee.installer;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.util.Log;
import android.widget.Toast;

public final class ApkInstallReceiver extends BroadcastReceiver {
    private static final String TAG = "ApkInstaller";

    @Override
    @SuppressWarnings("deprecation")
    public void onReceive(Context context, Intent intent) {
        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirmationIntent;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                confirmationIntent = intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class);
            } else {
                confirmationIntent = intent.getParcelableExtra(Intent.EXTRA_INTENT);
            }
            if (confirmationIntent == null) {
                Log.e(TAG, "PackageInstaller requested confirmation without an intent");
                return;
            }
            confirmationIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            try {
                context.startActivity(confirmationIntent);
            } catch (RuntimeException error) {
                Log.e(TAG, "Unable to open the PackageInstaller confirmation screen", error);
                Toast.makeText(context, "Impossible d'ouvrir la confirmation d'installation.", Toast.LENGTH_LONG).show();
            }
            return;
        }

        if (status == PackageInstaller.STATUS_SUCCESS) {
            Toast.makeText(context, "Mise à jour installée.", Toast.LENGTH_LONG).show();
            return;
        }

        String message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);
        Log.e(TAG, "PackageInstaller failed (" + status + "): " + message);
        Toast.makeText(context, "Installation impossible : " + message, Toast.LENGTH_LONG).show();
    }
}
