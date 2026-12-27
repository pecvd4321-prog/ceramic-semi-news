package com.ceramicsemi.news

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import com.ceramicsemi.news.data.FeedRepository
import com.ceramicsemi.news.worker.DailyScheduleManager

class CeramicNewsApp : Application() {

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        val repo = FeedRepository(this)
        if (repo.isDailyNotificationEnabled()) {
            DailyScheduleManager.scheduleNextNoonSync(this)
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_DAILY_UPDATE,
                getString(R.string.notification_channel_name),
                NotificationManager.IMPORTANCE_DEFAULT,
            ).apply {
                description = getString(R.string.notification_channel_desc)
            }
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    companion object {
        const val CHANNEL_DAILY_UPDATE = "daily_noon_update_channel"
    }
}
