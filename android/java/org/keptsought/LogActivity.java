package org.keptsought;

import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.system.Os;
import android.util.Log;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.util.Date;

import org.kivy.android.PythonActivity;

/**
 * Starts the game with a log file: ClestAndPine-log.txt in the Download folder,
 * made new at every start. It holds Android's own log of this app, with what
 * is left from the start before, so a crash can be read by opening the app again.
 */
public class LogActivity extends PythonActivity {
    private static File log;

    @Override
    protected void onCreate(Bundle state) {
        if (log == null) {
            try {
                startLog();
            } catch (Throwable error) {          // the game matters more than its log
                Log.e("ClestLog", "no log file", error);
            }
        }
        super.onCreate(state);
        Toast.makeText(this, log == null ? "No log file could be made" : "Log: " + log.getPath(),
                Toast.LENGTH_LONG).show();
    }

    private void startLog() throws Exception {
        String about = about();
        File downloads = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
        // A file of an install that was removed can't be overwritten: take the next name.
        for (int i = 1; i < 10 && log == null; i++) {
            log = begin(new File(downloads, "ClestAndPine-log" + (i == 1 ? "" : "-" + i) + ".txt"), about);
        }
        if (log == null) {                       // Android 10 and older keep Download closed
            log = begin(new File(getExternalFilesDir(null), "ClestAndPine-log.txt"), about);
        }
        if (log == null) {
            return;
        }
        Os.setenv("CLEST_LOG", log.getPath(), true);
        new ProcessBuilder("logcat", "-v", "time", "-T", "3000", "-f", log.getPath()).start();
    }

    private static File begin(File file, String about) {
        try {
            file.delete();
            try (FileOutputStream out = new FileOutputStream(file)) {
                out.write(about.getBytes("UTF-8"));
            }
            return file;
        } catch (Exception error) {
            return null;
        }
    }

    private String about() {
        StringBuilder text = new StringBuilder("Clest & Pine, started " + new Date() + "\n");
        try {
            text.append("Version ").append(getPackageManager().getPackageInfo(getPackageName(), 0).versionName)
                .append(", ").append(Build.MANUFACTURER).append(" ").append(Build.MODEL)
                .append(", Android ").append(Build.VERSION.RELEASE).append(" (").append(Build.VERSION.SDK_INT)
                .append("), ").append(String.join(" ", Build.SUPPORTED_ABIS)).append("\n");
            if (Build.VERSION.SDK_INT >= 30) {
                ActivityManager manager = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                for (ApplicationExitInfo end : manager.getHistoricalProcessExitReasons(null, 0, 3)) {
                    text.append("Ended before: ").append(end).append("\n");
                }
            }
        } catch (Exception error) {
            text.append(error).append("\n");
        }
        return text.append("\n").toString();
    }
}
