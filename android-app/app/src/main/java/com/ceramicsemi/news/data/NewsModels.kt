package com.ceramicsemi.news.data

import kotlinx.serialization.Serializable

@Serializable
data class FeedResponse(
    val schemaVersion: Int = 1,
    val updatedAt: String = "",
    val updatedAtDisplay: String = "",
    val scheduleNote: String = "每日台灣時間 12:00 自動更新",
    val totalCount: Int = 0,
    val newAddedCount: Int = 0,
    val items: List<NewsItem> = emptyList(),
)

@Serializable
data class NewsItem(
    val id: String,
    val sourceType: String = "news", // "news" | "paper"
    val originalLanguage: String = "en", // "en" | "ja" | "zh-TW" | "zh-CN"
    val translatedTitle: String = "",
    val originalTitle: String = "",
    val translatedSummary: String = "",
    val originalSummary: String = "",
    val sourceName: String = "",
    val url: String = "",
    val doi: String? = null,
    val doiUrl: String? = null,
    val publishedAt: String = "",
    val fetchedAt: String = "",
    val tags: List<String> = emptyList(),
) {
    val isPaper: Boolean
        get() = sourceType.equals("paper", ignoreCase = true)

    val hasDoi: Boolean
        get() = !doi.isNullOrBlank()

    val effectiveDoiUrl: String?
        get() = when {
            !doiUrl.isNullOrBlank() -> doiUrl
            !doi.isNullOrBlank() -> "https://doi.org/${doi.trim()}"
            else -> null
        }

    val primaryLinkUrl: String
        get() = effectiveDoiUrl ?: url

    val isTranslated: Boolean
        get() = originalLanguage != "zh-TW" &&
            originalTitle.isNotBlank() &&
            originalTitle != translatedTitle

    val languageBadge: String
        get() = when (originalLanguage.lowercase()) {
            "en" -> "EN → 繁中"
            "ja" -> "JA → 繁中"
            "zh-cn" -> "簡 → 繁中"
            "zh-tw" -> "繁體中文"
            else -> "${originalLanguage.uppercase()} → 繁中"
        }

    val displayDate: String
        get() = if (publishedAt.length >= 10) publishedAt.substring(0, 10) else publishedAt
}
