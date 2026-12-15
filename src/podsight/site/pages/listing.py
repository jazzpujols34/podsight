"""Podcast listing page."""
from __future__ import annotations

from podsight.site.theme import (
    SITE_URL,
    THEMES,
    analytics_for,
    get_freshness_label,
    html_escape,
    robots_meta_for,
    route_for,
)


def generate_listing_html(podcast_id: str, episodes: list) -> str:
    """Generate HTML for podcast listing page."""
    config = THEMES[podcast_id]

    # Build episode list HTML
    episodes_html = ""
    for ep in episodes:  # Show all episodes
        ep_id = ep["id"]
        ep_title = ep.get("title", f"{config['episode_prefix']}{ep_id}")
        ep_preview = ep.get("preview", "AI 智慧摘要...")
        ep_date = ep["date_str"]

        # Date-based podcasts show MM.DD, numbered ones their episode number
        if ep["date"]:
            date_parts = ep_id.split("-")
            date_display = f"{date_parts[1]}.{date_parts[2]}"
        else:
            date_display = f"{config['episode_prefix']}{ep_id}"

        # Freshness badge
        fresh_label, fresh_class = get_freshness_label(ep_date)
        fresh_badge = f'<span class="fresh-badge {fresh_class}">{fresh_label}</span>' if fresh_label else ""

        # Truncate title nicely - try to cut at a good point
        truncated_title = ep_title[:100] if len(ep_title) <= 100 else ep_title[:97] + "..."

        episodes_html += f"""
            <a href="/{route_for(podcast_id)}/{ep_id}/" class="episode-card">
                <span class="episode-date-badge">{date_display}{fresh_badge}</span>
                <div class="episode-content">
                    <div class="episode-title">{html_escape(truncated_title)}</div>
                    <div class="episode-preview">{html_escape(ep_preview[:100])}...</div>
                </div>
                <div class="episode-arrow">
                    <i data-lucide="arrow-right"></i>
                </div>
            </a>"""

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{config['name']} Podcast 完整逐字稿與 AI 分析 — {len(episodes)}+ 集｜PodSight</title>
    <meta name="description" content="{config['name']} Podcast 完整逐字稿與 AI 結構化摘要 — {len(episodes)}+ 集，涵蓋投資策略、市場觀察、個股分析｜PodSight">{robots_meta_for(podcast_id)}

    <!-- Canonical & Open Graph -->
    <link rel="canonical" href="{SITE_URL}/{route_for(podcast_id)}/">
    <meta property="og:url" content="{SITE_URL}/{route_for(podcast_id)}/">
    <meta property="og:title" content="{config['name']} Podcast 完整逐字稿與 AI 分析 — PodSight 聲見">
    <meta property="og:description" content="{config['name']} Podcast 完整逐字稿與 AI 結構化摘要 — {len(episodes)}+ 集，涵蓋投資策略、市場觀察、個股分析">
    <meta property="og:image" content="{SITE_URL}/assets/og-image.png">
    <meta property="og:type" content="website">
    <meta name="twitter:card" content="summary_large_image">

    <!-- Favicon -->
    <link rel="icon" type="image/jpeg" href="/assets/PodSight-Logo-cropped.jpeg">

    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Noto+Sans+TC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Noto+Sans+TC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap"></noscript>

    <script src="https://unpkg.com/lucide@0.460.0/dist/umd/lucide.min.js" defer></script>

    <script type="application/ld+json">
    {{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "{config['name']} Podcast 完整逐字稿與 AI 分析",
        "description": "{config['name']} Podcast 完整逐字稿與 AI 結構化摘要 — {len(episodes)}+ 集，涵蓋投資策略、市場觀察、個股分析",
        "url": "{SITE_URL}/{route_for(podcast_id)}/",
        "numberOfItems": {len(episodes)},
        "isPartOf": {{
            "@type": "WebSite",
            "name": "PodSight",
            "url": "{SITE_URL}"
        }}
    }}
    </script>

    <style>
        :root {{
            {config['css_vars']}
            --glass-blur: 20px;
            --transition-smooth: cubic-bezier(0.4, 0, 0.2, 1);
        }}

        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        html {{ scroll-behavior: smooth; }}
        body {{
            font-family: 'Noto Sans TC', 'Outfit', sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            overflow-x: hidden;
            line-height: 1.6;
        }}

        .bg-ambient {{
            position: fixed;
            top: 0; left: 0;
            width: 100%; height: 100%;
            pointer-events: none;
            z-index: 0;
            background:
                radial-gradient(ellipse at top right, var(--accent-glow) 0%, transparent 50%),
                radial-gradient(ellipse at bottom left, rgba(255,255,255,0.02) 0%, transparent 50%);
        }}

        .container {{
            position: relative;
            z-index: 10;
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

        .podcast-header {{
            text-align: center;
            padding: 60px 0 80px;
            border-bottom: 1px solid var(--border-subtle);
        }}

        .podcast-badge {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 16px;
            background: transparent;
            border: 1px solid var(--accent-border);
            border-radius: 100px;
            font-size: 0.85rem;
            color: var(--text-secondary);
            margin-bottom: 24px;
        }}

        .podcast-badge svg {{ width: 16px; height: 16px; }}

        .podcast-header h1 {{
            font-family: 'Outfit', sans-serif;
            font-size: clamp(2.5rem, 6vw, 4rem);
            font-weight: 800;
            margin-bottom: 16px;
            letter-spacing: -0.03em;
            line-height: 1.1;
            background: var(--accent-gradient);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }}

        .podcast-header .host {{
            font-size: 1.1rem;
            color: var(--text-secondary);
            margin-bottom: 24px;
        }}

        .podcast-header .description {{
            font-size: 1.05rem;
            color: var(--text-muted);
            max-width: 500px;
            margin: 0 auto;
            line-height: 1.8;
        }}

        .controls {{ padding: 32px 0; }}

        .search-box {{
            position: relative;
            max-width: 400px;
        }}

        .search-box svg {{
            position: absolute;
            left: 16px; top: 50%;
            transform: translateY(-50%);
            width: 18px; height: 18px;
            color: var(--text-muted);
        }}

        .search-box input {{
            width: 100%;
            padding: 14px 16px 14px 48px;
            background: transparent;
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
            color: var(--text-primary);
            font-size: 0.95rem;
            font-family: inherit;
            transition: all 0.2s;
        }}

        .search-box input::placeholder {{ color: var(--text-muted); }}
        .search-box input:focus {{ outline: none; border-color: var(--accent-primary); }}

        .episode-count {{
            font-size: 0.85rem;
            color: var(--text-muted);
            margin-bottom: 24px;
            text-transform: uppercase;
            letter-spacing: 0.1em;
        }}

        .episode-list {{
            display: flex;
            flex-direction: column;
            gap: 1px;
            background: var(--border-subtle);
            border-radius: 12px;
            overflow: hidden;
            margin-bottom: 80px;
        }}

        .episode-card {{
            display: flex;
            align-items: center;
            gap: 24px;
            padding: 24px;
            background: var(--bg-secondary);
            text-decoration: none;
            color: inherit;
            transition: all 0.2s var(--transition-smooth);
        }}

        .episode-card:hover {{ background: var(--bg-card-hover); }}

        .episode-date-badge {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            font-weight: 500;
            color: var(--text-secondary);
            background: var(--accent-bg);
            padding: 10px 14px;
            border-radius: 6px;
            min-width: 80px;
            text-align: center;
            border: 1px solid var(--border-subtle);
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 4px;
        }}

        .fresh-badge {{
            font-size: 0.65rem;
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 600;
            letter-spacing: 0.02em;
        }}

        .fresh-today {{
            background: rgba(34, 197, 94, 0.2);
            color: #22c55e;
        }}

        .fresh-yesterday {{
            background: rgba(59, 130, 246, 0.2);
            color: #60a5fa;
        }}

        .fresh-week {{
            background: rgba(168, 85, 247, 0.15);
            color: #c084fc;
        }}

        .episode-content {{ flex: 1; min-width: 0; }}

        .episode-title {{
            font-weight: 600;
            font-size: 1.05rem;
            margin-bottom: 6px;
            color: var(--text-primary);
        }}

        .episode-preview {{
            font-size: 0.9rem;
            color: var(--text-muted);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}

        .episode-arrow {{
            width: 36px; height: 36px;
            border-radius: 50%;
            border: 1px solid var(--border-subtle);
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--text-muted);
            opacity: 0;
            transform: translateX(-8px);
            transition: all 0.2s var(--transition-smooth);
        }}

        .episode-card:hover .episode-arrow {{
            opacity: 1;
            transform: translateX(0);
            color: var(--text-primary);
            border-color: var(--accent-primary);
        }}

        .episode-arrow svg {{ width: 16px; height: 16px; }}

        .footer {{
            padding: 40px 0;
            text-align: center;
            border-top: 1px solid var(--border-subtle);
        }}

        .footer-text {{ font-size: 0.85rem; color: var(--text-muted); }}
        .footer-text a {{ color: var(--text-secondary); text-decoration: none; }}

        @keyframes fadeIn {{
            from {{ transform: translateY(12px); }}
            to {{ transform: translateY(0); }}
        }}

        /* transform-only reveal: opacity stays 1 so content is LCP-eligible (avoids NO_LCP) */
        .animate-in {{ animation: fadeIn 0.6s var(--transition-smooth) both; }}

        .episode-card {{
            animation: fadeIn 0.4s var(--transition-smooth) both;
        }}

        .episode-card:nth-child(1) {{ animation-delay: 0.05s; }}
        .episode-card:nth-child(2) {{ animation-delay: 0.1s; }}
        .episode-card:nth-child(3) {{ animation-delay: 0.15s; }}
        .episode-card:nth-child(4) {{ animation-delay: 0.2s; }}
        .episode-card:nth-child(5) {{ animation-delay: 0.25s; }}
        .episode-card:nth-child(n+6) {{ animation-delay: 0.3s; }}

        /* Pagination */
        .pagination {{
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 8px;
            margin: 32px 0;
            flex-wrap: wrap;
        }}

        .pagination button {{
            background: var(--bg-secondary);
            border: 1px solid var(--border-subtle);
            color: var(--text-secondary);
            padding: 10px 16px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.9rem;
            transition: all 0.2s var(--transition-smooth);
            display: flex;
            align-items: center;
            gap: 6px;
        }}

        .pagination button:hover:not(:disabled) {{
            background: var(--bg-card-hover);
            border-color: var(--accent-primary);
            color: var(--text-primary);
        }}

        .pagination button:disabled {{
            opacity: 0.4;
            cursor: not-allowed;
        }}

        .pagination button.active {{
            background: var(--accent-primary);
            border-color: var(--accent-primary);
            color: var(--bg-primary);
            font-weight: 600;
        }}

        .pagination button svg {{ width: 16px; height: 16px; }}

        .page-info {{
            color: var(--text-muted);
            font-size: 0.85rem;
            padding: 0 12px;
        }}

        @media (max-width: 768px) {{
            .container {{ padding: 0 16px; }}
            .podcast-header {{ padding: 40px 0 60px; }}
            .episode-card {{
                flex-direction: column;
                align-items: flex-start;
                gap: 12px;
                position: relative;
            }}
            .episode-arrow {{
                opacity: 1;
                transform: translateX(0);
                position: absolute;
                right: 24px; top: 50%;
                transform: translateY(-50%);
            }}
        }}

        /* Skeleton loading */
        @keyframes shimmer {{
            0% {{ background-position: -400px 0; }}
            100% {{ background-position: 400px 0; }}
        }}

        .skeleton-container {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}

        .skeleton-card {{
            display: flex;
            align-items: center;
            gap: 16px;
            padding: 20px 24px;
            border-radius: 12px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
        }}

        .skeleton-badge {{
            width: 60px;
            height: 24px;
            border-radius: 6px;
            background: linear-gradient(90deg, var(--bg-card) 25%, var(--bg-card-hover) 50%, var(--bg-card) 75%);
            background-size: 800px 100%;
            animation: shimmer 1.5s infinite linear;
            flex-shrink: 0;
        }}

        .skeleton-content {{
            flex: 1;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}

        .skeleton-title {{
            height: 18px;
            width: 70%;
            border-radius: 4px;
            background: linear-gradient(90deg, var(--bg-card) 25%, var(--bg-card-hover) 50%, var(--bg-card) 75%);
            background-size: 800px 100%;
            animation: shimmer 1.5s infinite linear;
        }}

        .skeleton-text {{
            height: 14px;
            width: 90%;
            border-radius: 4px;
            background: linear-gradient(90deg, var(--bg-card) 25%, var(--bg-card-hover) 50%, var(--bg-card) 75%);
            background-size: 800px 100%;
            animation: shimmer 1.5s infinite linear;
        }}

        body:not(.loaded) .episode-list,
        body:not(.loaded) .episode-count,
        body:not(.loaded) .pagination {{
            display: none;
        }}

        body.loaded .skeleton-container {{
            display: none;
        }}
    </style>
{analytics_for(podcast_id)}</head>
<body>
    <div class="bg-ambient"></div>

    <div class="container">
        <nav class="nav animate-in">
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

        <header class="podcast-header animate-in">
            <div class="podcast-badge">
                <i data-lucide="{config['badge_icon']}"></i>
                {config['badge_text']}
            </div>
            <h1>{config['name']}</h1>
            <p class="host">主持人：{config['host']}</p>
            <p class="description">{config['description']}</p>
        </header>

        <div class="controls">
            <div class="search-box">
                <i data-lucide="search"></i>
                <input type="text" placeholder="搜尋集數..." id="searchInput">
            </div>
        </div>

        <noscript><style>.skeleton-container {{ display: none !important; }} .episode-list, .episode-count, .pagination {{ display: revert !important; }}</style></noscript>

        <div class="skeleton-container" aria-hidden="true">
            <div class="skeleton-card"><div class="skeleton-badge"></div><div class="skeleton-content"><div class="skeleton-title"></div><div class="skeleton-text"></div></div></div>
            <div class="skeleton-card"><div class="skeleton-badge"></div><div class="skeleton-content"><div class="skeleton-title"></div><div class="skeleton-text"></div></div></div>
            <div class="skeleton-card"><div class="skeleton-badge"></div><div class="skeleton-content"><div class="skeleton-title"></div><div class="skeleton-text"></div></div></div>
            <div class="skeleton-card"><div class="skeleton-badge"></div><div class="skeleton-content"><div class="skeleton-title"></div><div class="skeleton-text"></div></div></div>
            <div class="skeleton-card"><div class="skeleton-badge"></div><div class="skeleton-content"><div class="skeleton-title"></div><div class="skeleton-text"></div></div></div>
        </div>

        <div class="episode-count">
            共 <strong>{len(episodes)}</strong> 集摘要
        </div>

        <div class="episode-list" id="episodeList">{episodes_html}
        </div>

        <div class="pagination" id="pagination"></div>

        <footer class="footer">
            <p class="footer-text">
                摘要由 AI 自動生成，僅供參考 · <a href="/">PodSight</a> · <a href="https://t.me/podsight" target="_blank">Telegram</a>
            </p>
        </footer>
    </div>

    <script>
        document.body.classList.add('loaded');
        window.addEventListener('DOMContentLoaded', function () {{
            if (window.lucide) lucide.createIcons();
        }});

        const ITEMS_PER_PAGE = 10;
        let currentPage = 1;
        let filteredCards = [];

        const searchInput = document.getElementById('searchInput');
        const episodeCards = Array.from(document.querySelectorAll('.episode-card'));
        const paginationContainer = document.getElementById('pagination');

        function getFilteredCards() {{
            const query = searchInput.value.toLowerCase();
            return episodeCards.filter(card => card.textContent.toLowerCase().includes(query));
        }}

        function renderPagination() {{
            filteredCards = getFilteredCards();
            const totalPages = Math.ceil(filteredCards.length / ITEMS_PER_PAGE);

            if (currentPage > totalPages) currentPage = Math.max(1, totalPages);

            // Hide all cards first
            episodeCards.forEach(card => card.style.display = 'none');

            // Show only current page cards
            const start = (currentPage - 1) * ITEMS_PER_PAGE;
            const end = start + ITEMS_PER_PAGE;
            filteredCards.slice(start, end).forEach((card, i) => {{
                card.style.display = 'flex';
                card.style.animationDelay = `${{i * 0.05}}s`;
            }});

            // Build pagination HTML
            if (totalPages <= 1) {{
                paginationContainer.innerHTML = '';
                return;
            }}

            let html = `
                <button onclick="goToPage(${{currentPage - 1}})" ${{currentPage === 1 ? 'disabled' : ''}}>
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg>
                    上一頁
                </button>
            `;

            // Page numbers
            const maxVisible = 5;
            let startPage = Math.max(1, currentPage - Math.floor(maxVisible / 2));
            let endPage = Math.min(totalPages, startPage + maxVisible - 1);
            if (endPage - startPage < maxVisible - 1) startPage = Math.max(1, endPage - maxVisible + 1);

            if (startPage > 1) {{
                html += `<button onclick="goToPage(1)">1</button>`;
                if (startPage > 2) html += `<span class="page-info">...</span>`;
            }}

            for (let i = startPage; i <= endPage; i++) {{
                html += `<button onclick="goToPage(${{i}})" class="${{i === currentPage ? 'active' : ''}}">${{i}}</button>`;
            }}

            if (endPage < totalPages) {{
                if (endPage < totalPages - 1) html += `<span class="page-info">...</span>`;
                html += `<button onclick="goToPage(${{totalPages}})">${{totalPages}}</button>`;
            }}

            html += `
                <button onclick="goToPage(${{currentPage + 1}})" ${{currentPage === totalPages ? 'disabled' : ''}}>
                    下一頁
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18l6-6-6-6"/></svg>
                </button>
            `;

            paginationContainer.innerHTML = html;
        }}

        function goToPage(page) {{
            currentPage = page;
            renderPagination();
            window.scrollTo({{ top: 0, behavior: 'smooth' }});
        }}

        searchInput.addEventListener('input', () => {{
            currentPage = 1;
            renderPagination();
        }});

        // Initial render
        renderPagination();
    </script>
</body>
</html>"""
    return html
