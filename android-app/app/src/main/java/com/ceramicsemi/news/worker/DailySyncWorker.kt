package com.ceramicsemi.news.worker

import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.ceramicsemi.news.CeramicNewsApp
import com.ceramicsemi.news.MainActivity
import com.ceramicsemi.news.R
import com.ceramicsemi.news.data.FeedRepository

class DailySyncWorker(
    appContext: Context,
    workerParams: WorkerParameters,
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        val repository = FeedRepository(applicationContext)
        return try {
            val result = repository.fetchLatestFeed()

            if (repository.isDailyNotificationEnabled() && !result.isSampleData) {
                val topTitle = result.feed.items.firstOrNull()?.translatedTitle
                    ?: "點擊查看最新陶瓷基板與半導體陶瓷技術報導與論文"
                val added = result.feed.newAddedCount
                val title = if (added > 0) {
                    "今日 12:00 陶瓷半導體新知（新增 $added 篇）"
                } else {
                    "今日 12:00 陶瓷半導體新知已同步"
                }
                showUpdateNotification(title, topTitle)
            }
            Result.success()
        } catch (_: Exception) {
            Result.retry()
        } finally {
            // 永遠自動續排明天 12:00
            if (repository.isDailyNotificationEnabled()) {
                DailyScheduleManager.scheduleNextNoonSync(applicationContext)
            }
        }
    }

    private fun showUpdateNotification(title: String, body: String) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                applicationContext,
                Manifest.permission.POST_NOTIFICATIONS,
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) return
        }

        val intent = Intent(applicationContext, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val pendingIntent = PendingIntent.getActivity(
            applicationContext,
            1001,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

        val notification = NotificationCompat.Builder(
            applicationContext,
            CeramicNewsApp.CHANNEL_DAILY_UPDATE,
        )
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .build()

        NotificationManagerCompat.from(applicationContext).notify(1200, notification)
    }
}
