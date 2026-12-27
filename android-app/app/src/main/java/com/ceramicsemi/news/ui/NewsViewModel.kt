package com.ceramicsemi.news.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.ceramicsemi.news.data.FeedRepository
import com.ceramicsemi.news.data.FeedResponse
import com.ceramicsemi.news.data.NewsItem
import com.ceramicsemi.news.worker.DailyScheduleManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class CategoryFilter(val label: String) {
    ALL("全部"),
    NEWS("產業新聞"),
    PAPER("學術論文 (DOI)"),
    BOOKMARKS("收藏"),
}

enum class LanguageFilter(val label: String) {
    ALL("全部語言"),
    EN("英譯繁中"),
    JA("日譯繁中"),
    ZH("中文"),
}

data class NewsUiState(
    val feed: FeedResponse = FeedResponse(),
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isSampleData: Boolean = false,
    val errorMessage: String? = null,
    val searchQuery: String = "",
    val categoryFilter: CategoryFilter = CategoryFilter.ALL,
    val languageFilter: LanguageFilter = LanguageFilter.ALL,
    val bookmarkedIds: Set<String> = emptySet(),
    val feedUrl: String = "",
    val dailyNotifyEnabled: Boolean = true,
) {
    val filteredItems: List<NewsItem>
        get() {
            val q = searchQuery.trim().lowercase()
            return feed.items.filter { item ->
                val matchesCategory = when (categoryFilter) {
                    CategoryFilter.ALL -> true
                    CategoryFilter.NEWS -> !item.isPaper
                    CategoryFilter.PAPER -> item.isPaper
                    CategoryFilter.BOOKMARKS -> item.id in bookmarkedIds
                }
                val matchesLang = when (languageFilter) {
                    LanguageFilter.ALL -> true
                    LanguageFilter.EN -> item.originalLanguage.equals("en", ignoreCase = true)
                    LanguageFilter.JA -> item.originalLanguage.equals("ja", ignoreCase = true)
                    LanguageFilter.ZH -> item.originalLanguage.startsWith("zh", ignoreCase = true)
                }
                val matchesSearch = q.isEmpty() ||
                    item.translatedTitle.lowercase().contains(q) ||
                    item.originalTitle.lowercase().contains(q) ||
                    item.translatedSummary.lowercase().contains(q) ||
                    item.sourceName.lowercase().contains(q) ||
                    (item.doi?.lowercase()?.contains(q) == true) ||
                    item.tags.any { it.lowercase().contains(q) }

                matchesCategory && matchesLang && matchesSearch
            }
        }
}

class NewsViewModel(application: Application) : AndroidViewModel(application) {
    private val repository = FeedRepository(application)

    private val _uiState = MutableStateFlow(
        NewsUiState(
            bookmarkedIds = repository.getBookmarkedIds(),
            feedUrl = repository.getFeedUrl(),
            dailyNotifyEnabled = repository.isDailyNotificationEnabled(),
        ),
    )
    val uiState: StateFlow<NewsUiState> = _uiState.asStateFlow()

    init {
        val initial = repository.getCachedFeedOrSample()
        _uiState.update {
            it.copy(
                feed = initial.feed,
                isSampleData = initial.isSampleData,
            )
        }
        refreshFeed(isUserInitiated = false)
    }

    fun refreshFeed(isUserInitiated: Boolean = true) {
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isLoading = !isUserInitiated && it.feed.items.isEmpty(),
                    isRefreshing = isUserInitiated,
                    errorMessage = null,
                )
            }
            val result = repository.fetchLatestFeed()
            _uiState.update {
                it.copy(
                    feed = result.feed,
                    isLoading = false,
                    isRefreshing = false,
                    isSampleData = result.isSampleData,
                    errorMessage = result.errorMessage,
                )
            }
        }
    }

    fun updateSearchQuery(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
    }

    fun selectCategory(filter: CategoryFilter) {
        _uiState.update { it.copy(categoryFilter = filter) }
    }

    fun selectLanguage(filter: LanguageFilter) {
        _uiState.update { it.copy(languageFilter = filter) }
    }

    fun toggleBookmark(itemId: String) {
        val updated = repository.toggleBookmark(itemId)
        _uiState.update { it.copy(bookmarkedIds = updated) }
    }

    fun saveSettings(feedUrl: String, dailyNotifyEnabled: Boolean) {
        repository.saveFeedUrl(feedUrl)
        repository.setDailyNotificationEnabled(dailyNotifyEnabled)

        val appContext = getApplication<Application>()
        if (dailyNotifyEnabled) {
            DailyScheduleManager.scheduleNextNoonSync(appContext)
        } else {
            DailyScheduleManager.cancelNoonSync(appContext)
        }

        _uiState.update {
            it.copy(
                feedUrl = feedUrl.trim(),
                dailyNotifyEnabled = dailyNotifyEnabled,
            )
        }
        refreshFeed(isUserInitiated = true)
    }
}
