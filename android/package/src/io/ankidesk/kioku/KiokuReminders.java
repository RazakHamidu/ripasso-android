package io.ankidesk.kioku;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.AtomicFile;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Reminders of due cards, shown with the app closed. Python can't run then, so
 * the add-on (shared/addons/ripasso_programmato/avvisi.py) hands over the
 * coming days' reminders, {at: ms, title, text} in order, each time the cards
 * change. They are kept here; an alarm wakes this receiver for the next one.
 * Android forgets alarms at a restart and at an update of the app: it is
 * called then too.
 *
 * Alarms arrive in a process of their own (AndroidManifest.xml): the app's may
 * be busy or stuck in the background, and Android would drop the reminder and
 * end the app. The two processes share files; preferences are cached in each.
 */
public class KiokuReminders extends BroadcastReceiver {
    private static final String TAG = "Kioku";
    private static final String ACTION_DUE = "io.ankidesk.kioku.REMINDER";
    private static final String CHANNEL = "reminders";
    private static final int NOTIFICATION = 0x6b72;
    private static final int TEST_NOTIFICATION = 0x6b73;
    private static final String ITEMS = "reminders.json";  // written by the app
    private static final String SHOWN = "reminders-shown";  // by the receiver: the last one's time
    // Android may deliver an alarm a little early or late
    private static final long EARLY_MS = 30_000;
    private static final long WINDOW_MS = 10 * 60_000;
    // the phone was off: an older one says nothing useful any more
    private static final long TOO_OLD_MS = 20 * 3600_000L;

    /** From KiokuBridge: the reminders from now on, instead of the old ones. */
    static synchronized void set(Context context, JSONArray items) {
        write(context, ITEMS, items.toString());
        // the app is open: what the last one said is out of date
        manager(context).cancel(NOTIFICATION);
        schedule(context, items);
    }

    static boolean allowed(Context context) {
        if (!manager(context).areNotificationsEnabled()) {
            return false;
        }
        channel(context);
        return manager(context).getNotificationChannel(CHANNEL).getImportance()
                != NotificationManager.IMPORTANCE_NONE;
    }

    static void test(Context context, String title, String text) {
        show(context, TEST_NOTIFICATION, title, text);
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        synchronized (KiokuReminders.class) {
            try {
                JSONArray items = new JSONArray(read(context, ITEMS, "[]"));
                showDue(context, items);
                schedule(context, items);
            } catch (JSONException e) {
                Log.e(TAG, "reminders", e);
            }
        }
    }

    private static void showDue(Context context, JSONArray items) throws JSONException {
        long now = System.currentTimeMillis();
        long shown = shown(context);
        JSONObject due = null;
        for (int i = 0; i < items.length(); i++) {
            JSONObject item = items.getJSONObject(i);
            long at = item.getLong("at");
            if (at <= now + EARLY_MS && at > shown && at > now - TOO_OLD_MS) {
                due = item;
            }
        }
        if (due != null) {
            write(context, SHOWN, Long.toString(due.getLong("at")));
            show(context, NOTIFICATION, due.getString("title"), due.getString("text"));
        }
    }

    /** Wake up for the next reminder. Exact alarms need a permission that
     * Android 14 no longer grants by itself. Of the others, a window is kept
     * while the phone is in use, and "allow while idle" also comes when it
     * has been lying still for hours: set both, the second finds nothing to do. */
    private static void schedule(Context context, JSONArray items) {
        AlarmManager alarms = context.getSystemService(AlarmManager.class);
        long after = System.currentTimeMillis() + EARLY_MS;
        long shown = shown(context);
        long next = 0;
        for (int i = 0; i < items.length() && next == 0; i++) {
            long at = items.optJSONObject(i).optLong("at");
            if (at > after || at > shown && at > System.currentTimeMillis()) {
                next = at;
            }
        }
        PendingIntent window = alarm(context, 0), idle = alarm(context, 1);
        if (next == 0) {
            alarms.cancel(window);
            alarms.cancel(idle);
            return;
        }
        alarms.setWindow(AlarmManager.RTC_WAKEUP, next, WINDOW_MS, window);
        alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, next, idle);
    }

    private static PendingIntent alarm(Context context, int number) {
        return PendingIntent.getBroadcast(context, number,
                new Intent(context, KiokuReminders.class).setAction(ACTION_DUE),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private static void show(Context context, int id, String title, String text) {
        channel(context);
        PendingIntent open = PendingIntent.getActivity(context, 0,
                new Intent(context, KiokuActivity.class)
                        .setAction(Intent.ACTION_MAIN)
                        .addCategory(Intent.CATEGORY_LAUNCHER)
                        .setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_NEW_TASK),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        manager(context).notify(id, new Notification.Builder(context, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_popup_reminder)
                .setContentTitle(title)
                .setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .setContentIntent(open)
                .setAutoCancel(true)
                .build());
    }

    private static void channel(Context context) {
        if (manager(context).getNotificationChannel(CHANNEL) == null) {
            manager(context).createNotificationChannel(new NotificationChannel(CHANNEL,
                    "Ripassi", NotificationManager.IMPORTANCE_DEFAULT));
        }
    }

    private static NotificationManager manager(Context context) {
        return context.getSystemService(NotificationManager.class);
    }

    private static long shown(Context context) {
        try {
            return Long.parseLong(read(context, SHOWN, "0"));
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    // not in backups: another phone's reminders are of no use
    private static AtomicFile file(Context context, String name) {
        return new AtomicFile(new File(context.getNoBackupFilesDir(), name));
    }

    private static String read(Context context, String name, String otherwise) {
        try {
            return new String(file(context, name).readFully(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            return otherwise;  // none yet
        }
    }

    private static void write(Context context, String name, String text) {
        AtomicFile file = file(context, name);
        FileOutputStream out = null;
        try {
            out = file.startWrite();
            out.write(text.getBytes(StandardCharsets.UTF_8));
            file.finishWrite(out);
        } catch (IOException e) {
            Log.e(TAG, "reminders", e);
            if (out != null) {
                file.failWrite(out);
            }
        }
    }
}
