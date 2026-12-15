"""Episode page."""
from __future__ import annotations

import re

from podsight.site.theme import (
    SITE_URL,
    THEMES,
    analytics_for,
    html_escape,
    robots_meta_for,
    route_for,
)


def generate_episode_html(
    podcast_id: str, episode_id: str, sections: dict, episode_info: dict,
    prev_episode: dict | None = None, next_episode: dict | None = None
) -> str:
    """Generate HTML for an episode page."""
    config = THEMES[podcast_id]

    # Build title
    display_id = f"{config['episode_prefix']}{episode_id}" if config["episode_prefix"] else episode_id

    # Set for date-based podcasts only (their id is the date)
    date_display = episode_info.get("date", "")

    # Build prev/next navigation HTML
    nav_html = ""
    if prev_episode or next_episode:
        prev_btn = ""
        next_btn = ""
        if prev_episode:
            prev_id = prev_episode["id"]
            prev_title = prev_episode.get("title", f"{config['episode_prefix']}{prev_id}")[:30]
            prev_btn = f'''<a href="/{route_for(podcast_id)}/{prev_id}/" class="ep-nav-btn ep-nav-prev">
                <i data-lucide="chevron-left"></i>
                <span class="ep-nav-label">上一集</span>
                <span class="ep-nav-title">{html_escape(prev_title)}</span>
            </a>'''
        else:
            prev_btn = '<div class="ep-nav-btn ep-nav-disabled"></div>'

        if next_episode:
            next_id = next_episode["id"]
            next_title = next_episode.get("title", f"{config['episode_prefix']}{next_id}")[:30]
            next_btn = f'''<a href="/{route_for(podcast_id)}/{next_id}/" class="ep-nav-btn ep-nav-next">
                <span class="ep-nav-label">下一集</span>
                <span class="ep-nav-title">{html_escape(next_title)}</span>
                <i data-lucide="chevron-right"></i>
            </a>'''
        else:
            next_btn = '<div class="ep-nav-btn ep-nav-disabled"></div>'

        nav_html = f'''<nav class="episode-nav">{prev_btn}{next_btn}</nav>'''

    # Build TOC items based on available sections
    toc_items = []
    if sections["tldr"]:
        toc_items.append(("tldr", "摘要"))
    if sections["topics"]:
        toc_items.append(("topics", "話題"))
    if sections["strategies"]:
        toc_items.append(("strategies", "心法"))
    if sections["stocks"]:
        toc_items.append(("stocks", "股票"))
    if sections["quotes"]:
        toc_items.append(("quotes", "金句"))
    if sections["humor"]:
        toc_items.append(("humor", "幽默"))
    if sections["qa"]:
        toc_items.append(("qa", "留言"))
    if sections["risks"]:
        toc_items.append(("risks", "風險"))
    if sections["conclusion"]:
        toc_items.append(("conclusion", "結論"))

    toc_html = ""
    mobile_toc_html = ""
    if len(toc_items) > 2:
        toc_links = "".join([f'<a href="#{id}" class="toc-link" data-section="{id}">{label}</a>' for id, label in toc_items])
        toc_html = f'''<nav class="toc">{toc_links}</nav>'''
        mobile_toc_links = "".join([f'<a href="#{id}" class="mobile-toc-link" data-section="{id}">{label}</a>' for id, label in toc_items])
        mobile_toc_html = f'''<nav class="mobile-toc" id="mobileToc">{mobile_toc_links}</nav>'''

    # Build topics HTML
    topics_html = ""
    for i, topic in enumerate(sections["topics"], 1):
        topics_html += f"""
                    <div class="topic-card">
                        <div class="topic-number">TOPIC {i:02d}</div>
                        <div class="topic-title">{html_escape(topic['title'])}</div>
                        <div class="topic-content">{html_escape(topic['content'])}</div>
                    </div>"""

    # Build strategies HTML
    strategies_html = ""
    icons = ["target", "layers", "shield", "eye", "percent"]
    for i, strategy in enumerate(sections["strategies"]):
        icon = icons[i % len(icons)]
        strategies_html += f"""
                    <div class="strategy-card">
                        <div class="strategy-icon">
                            <i data-lucide="{icon}"></i>
                        </div>
                        <div class="strategy-text">{html_escape(strategy)}</div>
                    </div>"""

    # Build stocks HTML (clickable links to stock search)
    stocks_html = ""
    for stock in sections["stocks"]:
        stock_query = html_escape(stock['symbol'].split('(')[0].strip())
        stocks_html += f"""
                    <a href="/stocks/?q={stock_query}" class="stock-tag">
                        <span class="stock-symbol">{html_escape(stock['symbol'])}</span>
                        <span class="stock-name">{html_escape(stock['name'])}</span>
                    </a>"""

    # Build quotes HTML
    quotes_html = ""
    for quote in sections["quotes"]:
        quotes_html += f"""
                    <div class="quote-card">
                        <span class="quote-icon"><i data-lucide="quote"></i></span>
                        <p class="quote-text">{html_escape(quote)}</p>
                    </div>"""

    # Build risks HTML
    risks_html = ""
    for risk in sections["risks"]:
        risks_html += f"""
                    <div class="risk-item">
                        <span class="risk-icon"><i data-lucide="alert-circle"></i></span>
                        <span class="risk-text">{html_escape(risk)}</span>
                    </div>"""

    # Build humor HTML
    humor_html = ""
    for item in sections["humor"]:
        label_html = f'\n                        <span class="humor-label">{html_escape(item["label"])}</span>' if item.get("label") else ""
        text = item['text']
        # Split structured jokes on 笑點/寓意 labels to render as context lines
        parts = re.split(r'\s*(笑點[：:]\s*|寓意[：:]\s*)', text)
        if len(parts) > 1:
            # First part is the story (may contain 背景/情節 labels — strip them for cleaner display)
            story = parts[0].strip()
            # Remove 背景：... 情節： prefix to keep just the story
            story = re.sub(r'^背景[：:]\s*.*?\s*情節[：:]\s*', '', story)
            story_html = f'\n                        <p class="humor-quote">{html_escape(story)}</p>'
            context_html = ""
            i = 1
            while i < len(parts) - 1:
                prefix = parts[i].strip().rstrip("：: ")
                body = parts[i + 1].strip() if i + 1 < len(parts) else ""
                if body:
                    context_html += f'\n                        <span class="humor-context">{html_escape(prefix)}：{html_escape(body)}</span>'
                i += 2
            humor_html += f"""
                    <div class="humor-card">{label_html}{story_html}{context_html}
                    </div>"""
        else:
            humor_html += f"""
                    <div class="humor-card">{label_html}
                        <p class="humor-quote">{html_escape(text)}</p>
                    </div>"""

    # Build QA HTML
    qa_html = ""
    for item in sections["qa"]:
        qa_html += f"""
                    <div class="qa-card">
                        <div class="qa-question"><span class="qa-icon"><i data-lucide="message-circle-question"></i></span>{html_escape(item['question'])}</div>
                        <div class="qa-answer"><span class="qa-icon"><i data-lucide="message-circle"></i></span>{html_escape(item['answer'])}</div>
                    </div>"""

    # Episode title for display
    episode_title = episode_info.get("title", f"{display_id}")
    if episode_title.startswith("EP") and "|" in episode_title:
        # Clean up gooaye titles like "EP638 | 🐈‍⬛"
        episode_title = episode_title.split("|")[0].strip()

    # SEO: build search-friendly title and description
    seo_name = config["seo_name"]
    seo_title = f"{seo_name} {display_id} 重點整理｜AI 摘要 — PodSight"
    seo_desc = html_escape(sections['tldr'][:150]) if sections['tldr'] else f"{config['name']} {display_id} AI 智慧摘要"

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{seo_title}</title>
    <meta name="description" content="{seo_desc}">{robots_meta_for(podcast_id)}

    <!-- Open Graph -->
    <link rel="canonical" href="{SITE_URL}/{route_for(podcast_id)}/{episode_id}/">
    <meta property="og:url" content="{SITE_URL}/{route_for(podcast_id)}/{episode_id}/">
    <meta property="og:title" content="{seo_title}">
    <meta property="og:description" content="{seo_desc}">
    <meta property="og:image" content="{SITE_URL}/assets/og-image.png">
    <meta property="og:type" content="article">
    <meta name="twitter:card" content="summary_large_image">

    <!-- Favicon -->
    <link rel="icon" type="image/jpeg" href="/assets/PodSight-Logo-cropped.jpeg">

    <!-- Structured Data -->
    <script type="application/ld+json">
    {{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": "{seo_title}",
        "description": "{seo_desc}",
        "datePublished": "{episode_info.get('date_str', '')}",
        "author": {{
            "@type": "Organization",
            "name": "PodSight"
        }},
        "publisher": {{
            "@type": "Organization",
            "name": "PodSight",
            "url": "{SITE_URL}"
        }},
        "mainEntityOfPage": {{
            "@type": "WebPage",
            "@id": "{SITE_URL}/{route_for(podcast_id)}/{episode_id}/"
        }},
        "about": {{
            "@type": "PodcastEpisode",
            "name": "{html_escape(episode_info.get('title', display_id))}",
            "partOfSeries": {{
                "@type": "PodcastSeries",
                "name": "{config['name']}"
            }}
        }}
    }}
    </script>

    <!-- Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Noto+Sans+TC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Noto+Sans+TC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap"></noscript>

    <!-- Lucide Icons -->
    <script src="https://unpkg.com/lucide@0.460.0/dist/umd/lucide.min.js" defer></script>

    <style>
        :root {{
            {config['css_vars']}
            --glass-blur: 20px;
            --transition-smooth: cubic-bezier(0.4, 0, 0.2, 1);
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        html {{
            scroll-behavior: smooth;
        }}

        body {{
            font-family: 'Noto Sans TC', 'Outfit', sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            overflow-x: hidden;
            line-height: 1.8;
        }}

        .progress-bar {{
            position: fixed;
            top: 0;
            left: 0;
            height: 3px;
            background: var(--accent-gradient);
            z-index: 1000;
            transition: width 0.1s linear;
        }}

        .bg-ambient {{
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            pointer-events: none;
            z-index: 0;
            background:
                radial-gradient(ellipse at top right, var(--accent-glow) 0%, transparent 50%),
                radial-gradient(ellipse at bottom left, rgba(255,255,255,0.02) 0%, transparent 50%);
        }}

        .container {{
            position: relative;
            z-index: 10;
            max-width: 800px;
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

        .nav-back:hover {{
            color: var(--accent-primary);
        }}

        .nav-back svg {{
            width: 18px;
            height: 18px;
        }}

        .nav-logo {{
            display: flex;
            align-items: center;
            gap: 8px;
            text-decoration: none;
            color: inherit;
        }}

        .nav-logo-icon {{
            width: 32px;
            height: 32px;
            border-radius: 8px;
            overflow: hidden;
        }}

        .nav-logo-icon img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
        }}

        .nav-logo-text {{
            font-family: 'Outfit', sans-serif;
            font-size: 1.1rem;
            font-weight: 600;
        }}

        .episode-header {{
            padding: 40px 0 60px;
            border-bottom: 1px solid var(--border-subtle);
        }}

        .episode-meta {{
            display: flex;
            align-items: center;
            gap: 16px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}

        .episode-badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 6px 14px;
            background: var(--accent-bg);
            border: 1px solid var(--accent-border);
            border-radius: 100px;
            font-size: 0.85rem;
            color: var(--accent-primary);
        }}

        .episode-badge svg {{
            width: 14px;
            height: 14px;
        }}

        .episode-date {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            color: var(--text-muted);
        }}

        .episode-header h1 {{
            font-family: 'Outfit', sans-serif;
            font-size: clamp(2rem, 5vw, 3rem);
            font-weight: 700;
            margin-bottom: 16px;
            letter-spacing: -0.02em;
            line-height: 1.2;
            background: var(--accent-gradient);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }}

        .episode-subtitle {{
            font-size: 1.1rem;
            color: var(--text-secondary);
            line-height: 1.7;
        }}

        .share-buttons {{
            display: flex;
            gap: 12px;
            margin-top: 24px;
        }}

        .share-btn {{
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 10px 18px;
            background: transparent;
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
            color: var(--text-secondary);
            font-size: 0.9rem;
            cursor: pointer;
            transition: all 0.2s;
            text-decoration: none;
        }}

        .share-btn:hover {{
            border-color: var(--accent-primary);
            color: var(--accent-primary);
            background: var(--accent-bg);
        }}

        .share-btn svg {{
            width: 16px;
            height: 16px;
        }}

        .listen-btn {{
            border-color: var(--accent-primary);
            color: var(--accent-primary);
            background: var(--accent-bg);
        }}

        .listen-btn:hover {{
            background: var(--accent-primary);
            color: #fff;
        }}

        .content {{
            padding: 60px 0;
        }}

        .section {{
            margin-bottom: 56px;
        }}

        .section-header {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 24px;
        }}

        .section-icon {{
            width: 40px;
            height: 40px;
            background: var(--accent-bg);
            border: 1px solid var(--accent-border);
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--accent-primary);
        }}

        .section-icon svg {{
            width: 20px;
            height: 20px;
        }}

        .section-title {{
            font-family: 'Outfit', sans-serif;
            font-size: 1.4rem;
            font-weight: 600;
            color: var(--text-primary);
        }}

        .tldr-box {{
            background: var(--accent-bg);
            border: 1px solid var(--accent-border);
            border-radius: 16px;
            padding: 28px;
            margin-bottom: 48px;
        }}

        .tldr-label {{
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.15em;
            color: var(--accent-primary);
            margin-bottom: 12px;
        }}

        .tldr-text {{
            font-size: 1.25rem;
            font-weight: 500;
            line-height: 1.6;
            color: var(--text-primary);
        }}

        .topic-list {{
            display: flex;
            flex-direction: column;
            gap: 16px;
        }}

        .topic-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 24px;
            transition: all 0.2s var(--transition-smooth);
        }}

        .topic-card:hover {{
            border-color: var(--accent-border);
            background: var(--bg-card-hover);
        }}

        .topic-number {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            font-weight: 600;
            color: var(--accent-secondary);
            margin-bottom: 8px;
        }}

        .topic-title {{
            font-weight: 600;
            font-size: 1.1rem;
            margin-bottom: 10px;
            color: var(--text-primary);
        }}

        .topic-content {{
            color: var(--text-secondary);
            font-size: 0.95rem;
            line-height: 1.8;
        }}

        .strategy-list {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}

        .strategy-card {{
            display: flex;
            align-items: flex-start;
            gap: 16px;
            padding: 20px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            transition: all 0.2s;
        }}

        .strategy-card:hover {{
            border-color: var(--accent-border);
        }}

        .strategy-icon {{
            width: 32px;
            height: 32px;
            background: var(--accent-bg);
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--accent-secondary);
            flex-shrink: 0;
        }}

        .strategy-icon svg {{
            width: 16px;
            height: 16px;
        }}

        .strategy-text {{
            color: var(--text-secondary);
            font-size: 0.95rem;
            line-height: 1.7;
        }}

        .stock-grid {{
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
        }}

        .stock-tag {{
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 12px 18px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            transition: all 0.2s;
        }}

        .stock-tag:hover {{
            border-color: var(--accent-primary);
            background: var(--accent-bg);
        }}

        .stock-symbol {{
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
            font-size: 0.9rem;
            color: var(--accent-primary);
        }}

        .stock-name {{
            color: var(--text-muted);
            font-size: 0.85rem;
        }}

        .quote-list {{
            display: flex;
            flex-direction: column;
            gap: 20px;
        }}

        .quote-card {{
            position: relative;
            padding: 24px 24px 24px 32px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-left: 3px solid var(--accent-primary);
            border-radius: 0 12px 12px 0;
        }}

        .quote-text {{
            font-size: 1.1rem;
            font-style: italic;
            line-height: 1.8;
            color: var(--text-primary);
        }}

        .quote-icon {{
            position: absolute;
            top: 16px;
            right: 16px;
            color: var(--accent-bg);
        }}

        .quote-icon svg {{
            width: 24px;
            height: 24px;
        }}

        .humor-list {{
            display: flex;
            flex-direction: column;
            gap: 16px;
        }}

        .humor-card {{
            padding: 20px 24px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            transition: all 0.2s;
        }}

        .humor-card:hover {{
            border-color: var(--accent-border);
            background: var(--bg-card-hover);
        }}

        .humor-label {{
            display: inline-block;
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--accent-secondary);
            background: var(--accent-bg);
            padding: 4px 10px;
            border-radius: 6px;
            margin-bottom: 12px;
        }}

        .humor-quote {{
            font-size: 1rem;
            line-height: 1.8;
            color: var(--text-primary);
        }}

        .humor-context {{
            display: block;
            margin-top: 8px;
            font-size: 0.85rem;
            color: var(--text-muted);
            font-style: italic;
        }}

        .qa-list {{
            display: flex;
            flex-direction: column;
            gap: 16px;
        }}

        .qa-card {{
            padding: 20px 24px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            transition: all 0.2s;
        }}

        .qa-card:hover {{
            border-color: var(--accent-border);
            background: var(--bg-card-hover);
        }}

        .qa-question {{
            display: flex;
            align-items: flex-start;
            gap: 10px;
            font-size: 0.95rem;
            font-weight: 600;
            color: var(--accent-secondary);
            margin-bottom: 12px;
            line-height: 1.6;
        }}

        .qa-answer {{
            display: flex;
            align-items: flex-start;
            gap: 10px;
            font-size: 0.95rem;
            color: var(--text-primary);
            line-height: 1.8;
        }}

        .qa-icon {{
            flex-shrink: 0;
            margin-top: 2px;
        }}

        .qa-icon svg {{
            width: 16px;
            height: 16px;
        }}

        .risk-list {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}

        .risk-item {{
            display: flex;
            align-items: flex-start;
            gap: 14px;
            padding: 18px;
            background: rgba(239, 68, 68, 0.08);
            border: 1px solid rgba(239, 68, 68, 0.2);
            border-radius: 10px;
        }}

        .risk-icon {{
            color: #ef4444;
            flex-shrink: 0;
            margin-top: 2px;
        }}

        .risk-icon svg {{
            width: 18px;
            height: 18px;
        }}

        .risk-text {{
            color: var(--text-secondary);
            font-size: 0.95rem;
            line-height: 1.7;
        }}

        .conclusion-box {{
            display: flex;
            gap: 20px;
            padding: 28px;
            background: linear-gradient(135deg, var(--accent-bg) 0%, rgba(255,255,255,0.03) 100%);
            border: 1px solid var(--accent-border);
            border-radius: 16px;
        }}

        .conclusion-icon {{
            width: 48px;
            height: 48px;
            background: var(--accent-bg);
            border: 1px solid var(--accent-border);
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--accent-primary);
            flex-shrink: 0;
        }}

        .conclusion-icon svg {{
            width: 24px;
            height: 24px;
        }}

        .conclusion-content {{
            flex: 1;
        }}

        .conclusion-label {{
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.15em;
            color: var(--accent-primary);
            margin-bottom: 8px;
        }}

        .conclusion-text {{
            font-size: 1.1rem;
            line-height: 1.8;
            color: var(--text-primary);
        }}

        .footer {{
            padding: 40px 0;
            text-align: center;
            border-top: 1px solid var(--border-subtle);
        }}

        .footer-text {{
            font-size: 0.85rem;
            color: var(--text-muted);
        }}

        .footer-text a {{
            color: var(--accent-primary);
            text-decoration: none;
        }}

        /* Episode Navigation */
        .episode-nav {{
            display: flex;
            justify-content: space-between;
            gap: 16px;
            margin-top: 32px;
            padding-top: 32px;
            border-top: 1px solid var(--border-subtle);
        }}

        .ep-nav-btn {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 16px 20px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            text-decoration: none;
            color: inherit;
            transition: all 0.2s;
            flex: 1;
            max-width: 45%;
        }}

        .ep-nav-btn:hover {{
            border-color: var(--accent-primary);
            background: var(--accent-bg);
        }}

        .ep-nav-prev {{ justify-content: flex-start; }}
        .ep-nav-next {{ justify-content: flex-end; text-align: right; }}

        .ep-nav-btn svg {{ width: 20px; height: 20px; color: var(--text-muted); flex-shrink: 0; }}
        .ep-nav-label {{ font-size: 0.75rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.05em; }}
        .ep-nav-title {{ font-size: 0.9rem; color: var(--text-primary); font-weight: 500; }}
        .ep-nav-disabled {{ visibility: hidden; }}

        .ep-nav-prev .ep-nav-label,
        .ep-nav-prev .ep-nav-title {{ display: block; }}
        .ep-nav-next .ep-nav-label,
        .ep-nav-next .ep-nav-title {{ display: block; }}

        /* Table of Contents */
        .toc {{
            position: fixed;
            top: 50%;
            right: 24px;
            transform: translateY(-50%);
            display: flex;
            flex-direction: column;
            gap: 8px;
            z-index: 100;
        }}

        .toc-link {{
            padding: 8px 12px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
            font-size: 0.75rem;
            color: var(--text-muted);
            text-decoration: none;
            transition: all 0.2s;
            backdrop-filter: blur(10px);
        }}

        .toc-link:hover,
        .toc-link.active {{
            border-color: var(--accent-primary);
            color: var(--accent-primary);
            background: var(--accent-bg);
        }}

        /* Clickable stock tags */
        .stock-tag {{
            cursor: pointer;
            text-decoration: none;
        }}

        a.stock-tag:hover {{
            border-color: var(--accent-primary);
            background: var(--accent-bg);
            transform: translateY(-2px);
        }}

        @media (max-width: 1200px) {{
            .toc {{ display: none; }}
        }}

        /* Mobile sticky bottom TOC - visible only when desktop TOC is hidden */
        .mobile-toc {{
            display: none;
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            z-index: 100;
            background: rgba(10, 10, 15, 0.92);
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            border-top: 1px solid var(--border-subtle);
            padding: 10px 12px;
            overflow-x: auto;
            white-space: nowrap;
            gap: 6px;
            -webkit-overflow-scrolling: touch;
            scrollbar-width: none;
        }}

        .mobile-toc::-webkit-scrollbar {{
            display: none;
        }}

        .mobile-toc-link {{
            display: inline-block;
            padding: 6px 14px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 20px;
            font-size: 0.75rem;
            color: var(--text-muted);
            text-decoration: none;
            transition: all 0.2s;
            flex-shrink: 0;
        }}

        .mobile-toc-link.active {{
            background: var(--accent-bg);
            border-color: var(--accent-primary);
            color: var(--accent-primary);
        }}

        @media (max-width: 1200px) {{
            .mobile-toc {{
                display: flex;
            }}
            /* Add bottom padding so content isn't hidden behind mobile TOC */
            body {{
                padding-bottom: 56px;
            }}
        }}

        @media (max-width: 768px) {{
            .episode-nav {{ flex-direction: column; }}
            .ep-nav-btn {{ max-width: 100%; }}
            .ep-nav-next {{ flex-direction: row-reverse; text-align: left; }}
        }}

        @keyframes fadeInUp {{
            from {{
                transform: translateY(20px);
            }}
            to {{
                transform: translateY(0);
            }}
        }}

        /* transform-only reveal: opacity stays 1 so content is LCP-eligible (avoids NO_LCP) */
        .animate-in {{
            animation: fadeInUp 0.6s var(--transition-smooth) both;
        }}

        .section {{
            animation: fadeInUp 0.6s var(--transition-smooth) both;
        }}

        .section:nth-child(1) {{ animation-delay: 0.1s; }}
        .section:nth-child(2) {{ animation-delay: 0.15s; }}
        .section:nth-child(3) {{ animation-delay: 0.2s; }}
        .section:nth-child(4) {{ animation-delay: 0.25s; }}
        .section:nth-child(5) {{ animation-delay: 0.3s; }}
        .section:nth-child(6) {{ animation-delay: 0.35s; }}

        @media (max-width: 768px) {{
            .container {{
                padding: 0 16px;
            }}

            .episode-header {{
                padding: 24px 0 40px;
            }}

            .share-buttons {{
                flex-wrap: wrap;
            }}

            .stock-grid {{
                gap: 8px;
            }}

            .stock-tag {{
                padding: 10px 14px;
            }}
        }}
    </style>
{analytics_for(podcast_id)}</head>
<body>
    <div class="progress-bar" id="progressBar"></div>
    <div class="bg-ambient"></div>

    <div class="container">
        <nav class="nav animate-in">
            <a href="/{route_for(podcast_id)}/" class="nav-back">
                <i data-lucide="arrow-left"></i>
                返回列表
            </a>
            <a href="/" class="nav-logo">
                <div class="nav-logo-icon">
                    <img src="/assets/PodSight-Logo-cropped.jpeg" alt="PodSight">
                </div>
                <span class="nav-logo-text">PodSight 聲見</span>
            </a>
        </nav>

        <header class="episode-header animate-in">
            <div class="episode-meta">
                <span class="episode-badge">
                    <i data-lucide="{config['badge_icon']}"></i>
                    {config['name']}
                </span>
                <span class="episode-date">{date_display}</span>
            </div>
            <h1>{html_escape(episode_info.get('title', display_id))}</h1>
            <p class="episode-subtitle">{html_escape(sections['tldr'][:200]) if sections['tldr'] else config['description']}</p>

            <div class="share-buttons">
                {"" if not episode_info.get("link") else f'''<a href="{episode_info["link"]}" class="share-btn listen-btn" target="_blank" rel="noopener">
                    <i data-lucide="headphones"></i>
                    收聽原節目
                </a>'''}
                <a href="#" class="share-btn" onclick="navigator.share({{title: document.title, url: window.location.href}}); return false;">
                    <i data-lucide="share-2"></i>
                    分享
                </a>
                <a href="https://t.me/share/url?url=${{encodeURIComponent(window.location.href)}}" class="share-btn" target="_blank">
                    <i data-lucide="send"></i>
                    Telegram
                </a>
            </div>
        </header>

        <main class="content">
            {"" if not sections['tldr'] else f'''
            <div class="tldr-box animate-in" id="tldr">
                <div class="tldr-label">一句話總結</div>
                <div class="tldr-text">{html_escape(sections['tldr'])}</div>
            </div>
            '''}

            {"" if not sections['topics'] else f'''
            <section class="section" id="topics">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="message-square"></i>
                    </div>
                    <h2 class="section-title">主要討論話題</h2>
                </div>
                <div class="topic-list">{topics_html}
                </div>
            </section>
            '''}

            {"" if not sections['strategies'] else f'''
            <section class="section" id="strategies">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="compass"></i>
                    </div>
                    <h2 class="section-title">操作心法與建議</h2>
                </div>
                <div class="strategy-list">{strategies_html}
                </div>
            </section>
            '''}

            {"" if not sections['stocks'] else f'''
            <section class="section" id="stocks">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="bar-chart-2"></i>
                    </div>
                    <h2 class="section-title">提到的股票 / ETF</h2>
                </div>
                <div class="stock-grid">{stocks_html}
                </div>
            </section>
            '''}

            {"" if not sections['quotes'] else f'''
            <section class="section" id="quotes">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="quote"></i>
                    </div>
                    <h2 class="section-title">金句摘錄</h2>
                </div>
                <div class="quote-list">{quotes_html}
                </div>
            </section>
            '''}

            {"" if not sections['humor'] else f'''
            <section class="section" id="humor">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="smile"></i>
                    </div>
                    <h2 class="section-title">冷笑話 / 幽默金句</h2>
                </div>
                <div class="humor-list">{humor_html}
                </div>
            </section>
            '''}

            {"" if not sections['qa'] else f'''
            <section class="section" id="qa">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="message-circle-question"></i>
                    </div>
                    <h2 class="section-title">精選留言</h2>
                </div>
                <div class="qa-list">{qa_html}
                </div>
            </section>
            '''}

            {"" if not sections['risks'] else f'''
            <section class="section" id="risks">
                <div class="section-header">
                    <div class="section-icon">
                        <i data-lucide="alert-triangle"></i>
                    </div>
                    <h2 class="section-title">風險提醒</h2>
                </div>
                <div class="risk-list">{risks_html}
                </div>
            </section>
            '''}

            {"" if not sections['conclusion'] else f'''
            <section class="section" id="conclusion">
                <div class="conclusion-box">
                    <div class="conclusion-icon">
                        <i data-lucide="flag"></i>
                    </div>
                    <div class="conclusion-content">
                        <div class="conclusion-label">本集結論</div>
                        <p class="conclusion-text">{html_escape(sections['conclusion'])}</p>
                    </div>
                </div>
            </section>
            '''}
            {nav_html}
        </main>

        <footer class="footer">
            <p class="footer-text">
                摘要由 AI 自動生成，僅供參考 · <a href="/">PodSight</a> · <a href="https://t.me/podsight" target="_blank">Telegram</a>
            </p>
        </footer>
    </div>

    {toc_html}
    {mobile_toc_html}

    <script>
        window.addEventListener('DOMContentLoaded', function () {{
            if (window.lucide) lucide.createIcons();
        }});

        window.addEventListener('scroll', () => {{
            const scrollTop = window.scrollY;
            const docHeight = document.documentElement.scrollHeight - window.innerHeight;
            const progress = (scrollTop / docHeight) * 100;
            document.getElementById('progressBar').style.width = progress + '%';

            // TOC active state
            const sections = document.querySelectorAll('.section[id], .tldr-box[id]');
            const tocLinks = document.querySelectorAll('.toc-link');
            let currentSection = '';

            sections.forEach(section => {{
                const sectionTop = section.offsetTop - 150;
                if (scrollTop >= sectionTop) {{
                    currentSection = section.getAttribute('id');
                }}
            }});

            tocLinks.forEach(link => {{
                link.classList.remove('active');
                if (link.getAttribute('data-section') === currentSection) {{
                    link.classList.add('active');
                }}
            }});

            // Mobile TOC active state
            const mobileTocLinks = document.querySelectorAll('.mobile-toc-link');
            mobileTocLinks.forEach(link => {{
                link.classList.remove('active');
                if (link.getAttribute('data-section') === currentSection) {{
                    link.classList.add('active');
                    // Scroll active link into view in the mobile TOC
                    link.scrollIntoView({{ behavior: 'smooth', inline: 'center', block: 'nearest' }});
                }}
            }});
        }});
    </script>
</body>
</html>"""
    return html
