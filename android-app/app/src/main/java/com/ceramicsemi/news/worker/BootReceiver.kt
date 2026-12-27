package com.ceramicsemi.news.worker

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.ceramicsemi.news.data.FeedRepository

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action == Intent.ACTION_BOOT_COMPLETED) {
            val repo = FeedRepository(context)
            if (repo.isDailyNotificationEnabled()) {
                DailyScheduleManager.scheduleNextNoonSync(context)
            }
        }
    }
}
