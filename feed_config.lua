-- KOReader News Downloader config.
-- Replace YOUR-USERNAME with your GitHub username, then copy this file to
-- koreader/news/feed_config.lua on your Kindle.
return {
    {
        "https://akshaychavan10.github.io/koreader-german-stories/feed.xml",
        limit = 1,                       -- only the newest story each sync
        download_full_article = false,   -- story text is already in the feed
        include_images = false,
        enable_filter = false,
    },
}
