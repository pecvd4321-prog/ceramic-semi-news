package com.ceramicsemi.news.worker

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.time.Duration
import java.time.ZonedDateTime
import java.util.concurrent.TimeUnit

object DailyScheduleManager {
    private const val UNIQUE_WORK_NAME = "ceramic_daily_noon_sync"

    /**
     * 排程下一次中午 12:00（手機本地時區）自動同步。
     * 若目前時間已超過今天 12:00，則自動排至明天 12:00。
     */
    fun scheduleNextNoonSync(context: Context) {
        val now = ZonedDateTime.now()
        var nextNoon = now.withHour(12).withMinute(0).withSecond(0).withNano(0)
        if (!nextNoon.isAfter(now.plusMinutes(1))) {
            nextNoon = nextNoon.plusDays(1)
        }

        val delayMillis = Duration.between(now, nextNoon).toMillis().coerceAtLeast(60_000L)

        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request = OneTimeWorkRequestBuilder<DailySyncWorker>()
            .setInitialDelay(delayMillis, TimeUnit.MILLISECONDS)
            .setConstraints(constraints)
            .build()

        WorkManager.getInstance(context.applicationContext)
            .enqueueUniqueWork(UNIQUE_WORK_NAME, ExistingWorkPolicy.REPLACE, request)
    }

    fun cancelNoonSync(context: Context) {
        WorkManager.getInstance(context.applicationContext)
            .cancelUniqueWork(UNIQUE_WORK_NAME)
    }
}
