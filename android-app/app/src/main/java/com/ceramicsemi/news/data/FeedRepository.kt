package com.ceramicsemi.news.data

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.util.concurrent.TimeUnit

data class FeedLoadResult(
    val feed: FeedResponse,
    val isFromCache: Boolean = false,
    val isSampleData: Boolean = false,
    val isUpdatedSinceLastSync: Boolean = false,
    val errorMessage: String? = null,
)

class FeedRepository(context: Context) {

    private val prefs = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    private val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        coerceInputValues = true
    }

    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .build()

    fun getFeedUrl(): String {
        return prefs.getString(KEY_FEED_URL, DEFAULT_FEED_URL).orEmpty().trim()
    }

    fun saveFeedUrl(url: String) {
        prefs.edit().putString(KEY_FEED_URL, url.trim()).apply()
    }

    fun isDailyNotificationEnabled(): Boolean {
        return prefs.getBoolean(KEY_DAILY_NOTIFY, true)
    }

    fun setDailyNotificationEnabled(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_DAILY_NOTIFY, enabled).apply()
    }

    fun getBookmarkedIds(): Set<String> {
        return prefs.getStringSet(KEY_BOOKMARKS, emptySet()).orEmpty().toSet()
    }

    fun toggleBookmark(itemId: String): Set<String> {
        val current = getBookmarkedIds().toMutableSet()
        if (!current.add(itemId)) {
            current.remove(itemId)
        }
        prefs.edit().putStringSet(KEY_BOOKMARKS, current).apply()
        return current
    }

    fun getCachedFeedOrSample(): FeedLoadResult {
        val cached = prefs.getString(KEY_CACHED_FEED, null)
        if (!cached.isNullOrBlank()) {
            runCatching { json.decodeFromString<FeedResponse>(cached) }
                .onSuccess { return FeedLoadResult(feed = it, isFromCache = true) }
        }
        return FeedLoadResult(feed = SampleFeed.defaultFeed, isSampleData = true)
    }

    suspend fun fetchLatestFeed(): FeedLoadResult = withContext(Dispatchers.IO) {
        val rawUrl = getFeedUrl()
        if (rawUrl.isBlank()) {
            return@withContext FeedLoadResult(
                feed = SampleFeed.defaultFeed,
                isSampleData = true,
                errorMessage = null,
            )
        }

        val normalizedUrl = if (rawUrl.contains("?")) {
            "$rawUrl&t=${System.currentTimeMillis()}"
        } else {
            "$rawUrl?t=${System.currentTimeMillis()}"
        }

        return@withContext try {
            val request = Request.Builder()
                .url(normalizedUrl)
                .header("Accept", "application/json")
                .header("Cache-Control", "no-cache")
                .build()

            httpClient.newCall(request).execute().use { response ->
                if (!response.isSuccessful) {
                    throw IOException("HTTP ${response.code}")
                }
                val body = response.body?.string()
                    ?: throw IOException("伺服器回傳空白內容")

                val parsed = json.decodeFromString<FeedResponse>(body)
                val previousUpdatedAt = prefs.getString(KEY_LAST_UPDATED_AT, "")
                val isNew = parsed.updatedAt.isNotBlank() && parsed.updatedAt != previousUpdatedAt

                prefs.edit()
                    .putString(KEY_CACHED_FEED, json.encodeToString(parsed))
                    .putString(KEY_LAST_UPDATED_AT, parsed.updatedAt)
                    .apply()

                FeedLoadResult(
                    feed = parsed,
                    isFromCache = false,
                    isSampleData = false,
                    isUpdatedSinceLastSync = isNew,
                )
            }
        } catch (e: Exception) {
            val fallback = getCachedFeedOrSample()
            fallback.copy(
                errorMessage = "無法連線更新（${e.message ?: "請檢查網址或網路"}），已顯示本機快取",
            )
        }
    }

    companion object {
        private const val PREFS_NAME = "ceramic_semi_news_prefs"
        private const val KEY_FEED_URL = "feed_url"
        private const val KEY_DAILY_NOTIFY = "daily_notify_enabled"
        private const val KEY_BOOKMARKS = "bookmarked_ids"
        private const val KEY_CACHED_FEED = "cached_feed_json"
        private const val KEY_LAST_UPDATED_AT = "last_updated_at"

        /**
         * 若你已部署好自己的 GitHub Pages，可直接改成：
         * "https://<你的GitHub帳號>.github.io/<你的Repo名稱>/feed.json"
         * 或保留空字串，安裝 App 後直接在右上角「設定」貼上網址即可。
         */
        const val DEFAULT_FEED_URL = "https://pecvd4321-prog.github.io/ceramic-semi-news/feed.json"
    }
}
