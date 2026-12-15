"""Stock search page."""
from __future__ import annotations

from podsight.site.theme import (
    SITE_URL,
    THEMES,
    analytics_for,
    html_escape,
    route_for,
)


def generate_stock_search_page(stock_index: dict[str, list[dict]]) -> str:
    """Generate the stock search page."""
    # Sort stocks alphabetically
    sorted_stocks = sorted(stock_index.keys())

    # Build stock list HTML
    stocks_html = ""
    for stock_name in sorted_stocks:
        episodes = stock_index[stock_name]
        ep_count = len(episodes)
        # Get unique podcasts
        podcasts = [pid for pid in THEMES if any(ep["podcast_id"] == pid for ep in episodes)]
        podcast_badges = " ".join([f'<span class="stock-podcast-badge">{THEMES.get(p, {}).get("short_name", p)}</span>' for p in podcasts[:3]])

        stocks_html += f'''
            <div class="stock-index-item" data-stock="{html_escape(stock_name.lower())}">
                <div class="stock-index-name">{html_escape(stock_name)}</div>
                <div class="stock-index-meta">
                    {podcast_badges}
                    <span class="stock-index-count">{ep_count} 集提及</span>
                </div>
                <div class="stock-index-episodes">'''

        for ep in episodes[:5]:
            podcast_id = ep["podcast_id"]
            ep_id = ep["id"]
            ep_title = ep.get("title", "")[:40]
            stocks_html += f'''
                    <a href="/{route_for(podcast_id)}/{ep_id}/" class="stock-episode-link">{html_escape(ep_title)}</a>'''

        if ep_count > 5:
            stocks_html += f'<span class="stock-more">+{ep_count - 5} 更多</span>'

        stocks_html += '''
                </div>
            </div>'''

    html = f'''<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>股票搜尋 - PodSight</title>
    <meta name="description" content="搜尋台灣財經 Podcast 中提到的股票與 ETF — 跨節目標的追蹤｜PodSight">

    <link rel="canonical" href="{SITE_URL}/stocks/">
    <meta property="og:url" content="{SITE_URL}/stocks/">
    <meta property="og:title" content="股票搜尋 - PodSight 聲見">
    <meta property="og:description" content="搜尋台灣財經 Podcast 中提到的股票與 ETF — 跨節目標的追蹤">
    <meta property="og:image" content="{SITE_URL}/assets/og-image.png">
    <meta property="og:type" content="website">
    <meta name="twitter:card" content="summary_large_image">

    <link rel="icon" type="image/jpeg" href="/assets/PodSight-Logo-cropped.jpeg">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Noto+Sans+TC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Noto+Sans+TC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap"></noscript>
    <script src="https://unpkg.com/lucide@0.460.0/dist/umd/lucide.min.js" defer></script>

    <script type="application/ld+json">
    {{
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "股票搜尋 - PodSight",
        "description": "搜尋台灣財經 Podcast 中提到的股票與 ETF — 跨節目標的追蹤",
        "url": "{SITE_URL}/stocks/",
        "isPartOf": {{
            "@type": "WebSite",
            "name": "PodSight",
            "url": "{SITE_URL}"
        }}
    }}
    </script>

    <style>
        :root {{
            --bg-primary: #050508;
            --bg-secondary: #0a0a0f;
            --bg-card: rgba(255, 255, 255, 0.03);
            --bg-card-hover: rgba(255, 255, 255, 0.06);
            --border-subtle: rgba(255, 255, 255, 0.08);
            --text-primary: #ffffff;
            --text-secondary: rgba(255, 255, 255, 0.7);
            --text-muted: rgba(255, 255, 255, 0.4);
            --accent-primary: #4DB8E8;
            --accent-bg: rgba(77, 184, 232, 0.12);
            --transition-smooth: cubic-bezier(0.4, 0, 0.2, 1);
        }}

        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Noto Sans TC', 'Outfit', sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            line-height: 1.6;
        }}

        .container {{
            max-width: 900px;
            margin: 0 auto;
            padding: 0 24px;
        }}

        .nav {{
            padding: 24px 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }}

        .nav-back {{
            display: flex;
            align-items: center;
            gap: 8px;
            color: var(--text-secondary);
            text-decoration: none;
            font-size: 0.9rem;
            transition: color 0.2s;
        }}

        .nav-back:hover {{ color: var(--text-primary); }}
        .nav-back svg {{ width: 18px; height: 18px; }}

        .nav-logo {{
            display: flex;
            align-items: center;
            gap: 8px;
            text-decoration: none;
            color: inherit;
        }}

        .nav-logo-icon {{
            width: 32px; height: 32px;
            border-radius: 8px;
            overflow: hidden;
        }}

        .nav-logo-icon img {{ width: 100%; height: 100%; object-fit: cover; }}
        .nav-logo-text {{ font-family: 'Outfit', sans-serif; font-size: 1.1rem; font-weight: 600; }}

        .page-header {{
            text-align: center;
            padding: 60px 0;
        }}

        .page-header h1 {{
            font-family: 'Outfit', sans-serif;
            font-size: 2.5rem;
            font-weight: 700;
            margin-bottom: 16px;
            background: linear-gradient(135deg, var(--accent-primary), #ffffff);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}

        .page-header p {{
            color: var(--text-muted);
            font-size: 1.05rem;
        }}

        .search-box {{
            position: relative;
            max-width: 500px;
            margin: 0 auto 48px;
        }}

        .search-box svg {{
            position: absolute;
            left: 20px; top: 50%;
            transform: translateY(-50%);
            width: 20px; height: 20px;
            color: var(--text-muted);
        }}

        .search-box input {{
            width: 100%;
            padding: 18px 24px 18px 56px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            color: var(--text-primary);
            font-size: 1rem;
            font-family: inherit;
            transition: all 0.2s;
        }}

        .search-box input::placeholder {{ color: var(--text-muted); }}
        .search-box input:focus {{ outline: none; border-color: var(--accent-primary); }}

        .stock-count {{
            text-align: center;
            font-size: 0.85rem;
            color: var(--text-muted);
            margin-bottom: 32px;
        }}

        .stock-index {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}

        .stock-index-item {{
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 20px;
            transition: all 0.2s;
        }}

        .stock-index-item:hover {{
            border-color: var(--accent-primary);
            background: var(--bg-card-hover);
        }}

        .stock-index-item.hidden {{ display: none; }}

        .stock-index-name {{
            font-weight: 600;
            font-size: 1.1rem;
            color: var(--accent-primary);
            margin-bottom: 8px;
        }}

        .stock-index-meta {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 12px;
            flex-wrap: wrap;
        }}

        .stock-podcast-badge {{
            font-size: 0.7rem;
            padding: 3px 8px;
            background: var(--accent-bg);
            border-radius: 4px;
            color: var(--text-secondary);
        }}

        .stock-index-count {{
            font-size: 0.8rem;
            color: var(--text-muted);
        }}

        .stock-index-episodes {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }}

        .stock-episode-link {{
            font-size: 0.85rem;
            color: var(--text-secondary);
            text-decoration: none;
            padding: 6px 12px;
            background: var(--bg-secondary);
            border-radius: 6px;
            transition: all 0.2s;
        }}

        .stock-episode-link:hover {{
            color: var(--accent-primary);
            background: var(--accent-bg);
        }}

        .stock-more {{
            font-size: 0.8rem;
            color: var(--text-muted);
            padding: 6px 12px;
        }}

        .no-results {{
            text-align: center;
            padding: 60px 0;
            color: var(--text-muted);
            display: none;
        }}

        .footer {{
            padding: 48px 0;
            border-top: 1px solid var(--border-subtle);
            text-align: center;
            margin-top: 60px;
        }}

        .footer-text {{ font-size: 0.85rem; color: var(--text-muted); }}
        .footer-text a {{ color: var(--text-secondary); text-decoration: none; }}

        @media (max-width: 768px) {{
            .container {{ padding: 0 16px; }}
            .page-header {{ padding: 40px 0; }}
            .page-header h1 {{ font-size: 2rem; }}
        }}
    </style>
{analytics_for()}</head>
<body>
    <div class="container">
        <nav class="nav">
            <a href="/" class="nav-back">
                <i data-lucide="arrow-left"></i>
                返回首頁
            </a>
            <a href="/" class="nav-logo">
                <div class="nav-logo-icon">
                    <img src="/assets/PodSight-Logo-cropped.jpeg" alt="PodSight">
                </div>
                <span class="nav-logo-text">PodSight 聲見</span>
            </a>
        </nav>

        <header class="page-header">
            <h1>股票搜尋</h1>
            <p>搜尋 Podcast 中提到的股票與 ETF</p>
        </header>

        <div class="search-box">
            <i data-lucide="search"></i>
            <input type="text" placeholder="搜尋股票名稱或代號..." id="stockSearch">
        </div>

        <div class="stock-count">
            共 <strong>{len(stock_index)}</strong> 檔股票 / ETF
        </div>

        <div class="stock-index" id="stockIndex">{stocks_html}
        </div>

        <div class="no-results" id="noResults">
            找不到符合的股票
        </div>

        <footer class="footer">
            <p class="footer-text">
                摘要由 AI 自動生成，僅供參考 · <a href="/">PodSight</a> · <a href="https://t.me/podsight" target="_blank">Telegram</a>
            </p>
        </footer>
    </div>

    <script>
        window.addEventListener('DOMContentLoaded', function () {{
            if (window.lucide) lucide.createIcons();
        }});

        const searchInput = document.getElementById('stockSearch');
        const stockItems = document.querySelectorAll('.stock-index-item');
        const noResults = document.getElementById('noResults');

        // Check URL params for initial search
        const urlParams = new URLSearchParams(window.location.search);
        const initialQuery = urlParams.get('q');
        if (initialQuery) {{
            searchInput.value = initialQuery;
            filterStocks(initialQuery);
        }}

        searchInput.addEventListener('input', (e) => {{
            filterStocks(e.target.value);
        }});

        function filterStocks(query) {{
            query = query.toLowerCase().trim();
            let visibleCount = 0;

            stockItems.forEach(item => {{
                const stockName = item.getAttribute('data-stock');
                if (!query || stockName.includes(query)) {{
                    item.classList.remove('hidden');
                    visibleCount++;
                }} else {{
                    item.classList.add('hidden');
                }}
            }});

            noResults.style.display = visibleCount === 0 ? 'block' : 'none';
        }}
    </script>
</body>
</html>'''
    return html
