package com.example.widgets;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Bundle;
import android.provider.AlarmClock;
import android.widget.RemoteViews;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

/** Two views in one widget: the time, and the week so far. They turn by themselves; a tap on the right edge turns at once. */
public class DayWidget extends AppWidgetProvider {
    private static final String NEXT = "com.example.widgets.NEXT", MIDNIGHT = "com.example.widgets.MIDNIGHT";
    private static final int SECONDS = 10, FLAGS = PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT;

    @Override public void onReceive(Context c, Intent i) {
        String a = i.getAction();
        if (NEXT.equals(a)) draw(c, i.getIntExtra("face", 0));
        else if (MIDNIGHT.equals(a) || AppWidgetManager.ACTION_APPWIDGET_UPDATE.equals(a)
            || Intent.ACTION_TIMEZONE_CHANGED.equals(a) || Intent.ACTION_TIME_CHANGED.equals(a)) { draw(c, 0); wakeAtMidnight(c); }
        else super.onReceive(c, i);
    }

    @Override public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, Bundle o) { draw(c, 0); }
    @Override public void onDisabled(Context c) { c.getSystemService(AlarmManager.class).cancel(send(c, MIDNIGHT, 1, 0)); }

    private static void draw(Context c, int first) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        for (int id : m.getAppWidgetIds(new ComponentName(c, DayWidget.class))) {
            RemoteViews root = new RemoteViews(c.getPackageName(), R.layout.stack);
            // A new flipper on each draw restarts its clock, so no view turns away right after a tap.
            RemoteViews turning = new RemoteViews(c.getPackageName(), R.layout.flipper);
            turning.setInt(R.id.faces, "setFlipInterval", SECONDS * 1000);
            RemoteViews[] faces = {clock(c), week(c)};
            for (int i = 0; i < faces.length; i++) {
                RemoteViews wrap = new RemoteViews(c.getPackageName(), R.layout.face_wrap);
                wrap.addView(R.id.holder, faces[i]);
                // Each view knows which one follows: a launcher never tells the app what it shows.
                wrap.setOnClickPendingIntent(R.id.turn, send(c, NEXT, 100 + id * 10 + i, (i + 1) % faces.length));
                turning.addView(R.id.faces, wrap);
            }
            turning.setDisplayedChild(R.id.faces, first % faces.length);
            root.removeAllViews(android.R.id.background);
            root.addView(android.R.id.background, turning);
            m.updateAppWidget(id, root);
        }
    }

    /** TextClock ticks on its own: no alarm each minute. */
    private static RemoteViews clock(Context c) {
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.face_clock);
        v.setOnClickPendingIntent(R.id.clock, PendingIntent.getActivity(c, 2, new Intent(AlarmClock.ACTION_SHOW_ALARMS), FLAGS));
        return v;
    }

    /** What RemoteViews cannot lay out is drawn as a picture, with words for TalkBack. */
    private static RemoteViews week(Context c) {
        LocalDate today = LocalDate.now();
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.face_week);
        v.setTextViewText(R.id.title, today.format(DateTimeFormatter.ofPattern("EEEE, d MMMM")));
        v.setImageViewBitmap(R.id.dots, dots(c, today.getDayOfWeek().getValue()));
        v.setContentDescription(R.id.dots, "Day " + today.getDayOfWeek().getValue() + " of 7");
        return v;
    }

    private static Bitmap dots(Context c, int day) {
        float d = c.getResources().getDisplayMetrics().density, r = 9 * d, step = 34 * d;
        Bitmap b = Bitmap.createBitmap((int) (step * 6 + r * 2), (int) (r * 2), Bitmap.Config.ARGB_8888);
        Canvas g = new Canvas(b); Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        for (int i = 0; i < 7; i++) { p.setColor(c.getColor(i + 1 == day ? R.color.accent : i + 1 < day ? R.color.soft : R.color.track)); g.drawCircle(r + i * step, r, r, p); }
        return b;
    }

    private static void wakeAtMidnight(Context c) {
        long at = LocalDate.now().plusDays(1).atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli() + 1000;
        c.getSystemService(AlarmManager.class).set(AlarmManager.RTC, at, send(c, MIDNIGHT, 1, 0));
    }

    private static PendingIntent send(Context c, String action, int code, int face) {
        return PendingIntent.getBroadcast(c, code, new Intent(action).setClass(c, DayWidget.class).putExtra("face", face), FLAGS);
    }
}
