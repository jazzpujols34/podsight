"""Homepage."""
from __future__ import annotations

from podsight.site.theme import (
    SITE_URL,
    THEMES,
    analytics_for,
    get_freshness_label,
    html_escape,
    route_for,
)


def generate_homepage(podcast_counts: dict, latest_episodes: list[dict] | None = None) -> str:
    """Generate the main homepage."""
    # Build latest episodes HTML
    latest_html = ""
    if latest_episodes:
        for ep in latest_episodes[:6]:
            podcast_id = ep.get("podcast_id", "")
            ep_id = ep.get("id", "")
            ep_title = ep.get("title", "")[:50]
            ep_preview = ep.get("preview", "")[:80]
            podcast_name = THEMES.get(podcast_id, {}).get("short_name", podcast_id)
            ep_date = ep.get("date_str", "")

            # Freshness badge
            fresh_label, fresh_class = get_freshness_label(ep_date)
            fresh_badge = f'<span class="fresh-badge {fresh_class}">{fresh_label}</span>' if fresh_label else ""

            latest_html += f'''
                <a href="/{route_for(podcast_id)}/{ep_id}/" class="latest-card">
                    <div class="latest-meta">
                        <span class="latest-podcast">{podcast_name}</span>
                        {fresh_badge}
                    </div>
                    <div class="latest-title">{html_escape(ep_title)}</div>
                    <div class="latest-preview">{html_escape(ep_preview)}...</div>
                </a>'''

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PodSight 聲見 - AI Podcast Summaries</title>
    <meta name="description" content="台灣財經 Podcast 逐字稿摘要 — 回顧、搜尋、找到他在某集講過的那段">

    <!-- Canonical & Open Graph -->
    <link rel="canonical" href="{SITE_URL}/">
    <meta property="og:url" content="{SITE_URL}/">
    <meta property="og:title" content="PodSight 聲見 - AI Podcast Summaries">
    <meta property="og:description" content="台灣財經 Podcast 逐字稿摘要 — 回顧、搜尋、找到他在某集講過的那段">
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
        "@type": "WebSite",
        "name": "PodSight",
        "url": "{SITE_URL}",
        "description": "台灣財經 Podcast 逐字稿摘要 — 回顧、搜尋、找到他在某集講過的那段",
        "potentialAction": {{
            "@type": "SearchAction",
            "target": "{SITE_URL}/stocks/?q={{search_term_string}}",
            "query-input": "required name=search_term_string"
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
            --text-muted: rgba(255, 255, 255, 0.6);

            --gooaye-primary: #4DB8E8;
            --gooaye-gradient: linear-gradient(135deg, #1A6FAF 0%, #4DB8E8 50%, #F5A623 100%);
            --yutinghao-primary: #ffffff;
            --yutinghao-gradient: linear-gradient(135deg, #1A1A1A 0%, #3a3a3a 50%, #ffffff 100%);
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
        }}

        .bg-ambient {{
            position: fixed;
            top: 0; left: 0;
            width: 100%; height: 100%;
            pointer-events: none;
            z-index: 0;
        }}

        .orb {{
            position: absolute;
            border-radius: 50%;
            filter: blur(80px);
            opacity: 0.4;
            animation: float 20s ease-in-out infinite;
        }}

        .orb-1 {{
            width: 600px; height: 600px;
            background: var(--gooaye-gradient);
            top: -200px; right: -200px;
            animation-delay: 0s;
        }}

        .orb-2 {{
            width: 500px; height: 500px;
            background: var(--yutinghao-gradient);
            bottom: -150px; left: -150px;
            animation-delay: -7s;
        }}

        .orb-3 {{
            width: 400px; height: 400px;
            background: linear-gradient(135deg, #ffffff 0%, #808080 100%);
            top: 50%; left: 50%;
            transform: translate(-50%, -50%);
            animation-delay: -14s;
            opacity: 0.2;
        }}

        @keyframes float {{
            0%, 100% {{ transform: translate(0, 0) scale(1); }}
            33% {{ transform: translate(30px, -30px) scale(1.05); }}
            66% {{ transform: translate(-20px, 20px) scale(0.95); }}
        }}

        .container {{
            position: relative;
            z-index: 10;
            max-width: 1200px;
            margin: 0 auto;
            padding: 0 24px;
        }}

        .nav {{
            padding: 32px 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }}

        .nav-logo {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .nav-logo-icon {{
            width: 48px; height: 48px;
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 8px 32px rgba(77, 184, 232, 0.3);
        }}

        .nav-logo-icon img {{
            width: 100%; height: 100%;
            object-fit: cover;
        }}

        .nav-logo-text {{
            font-family: 'Outfit', sans-serif;
            font-size: 1.5rem;
            font-weight: 700;
            letter-spacing: -0.02em;
        }}

        .hero {{
            text-align: center;
            padding: 100px 0 120px;
        }}

        .hero-badge {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 20px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 100px;
            font-size: 0.85rem;
            color: var(--text-secondary);
            margin-bottom: 32px;
            backdrop-filter: blur(10px);
        }}

        .hero-badge svg {{ width: 16px; height: 16px; }}

        .hero h1 {{
            font-family: 'Outfit', sans-serif;
            font-size: clamp(3rem, 8vw, 5.5rem);
            font-weight: 800;
            line-height: 1.05;
            letter-spacing: -0.04em;
            margin-bottom: 24px;
        }}

        .hero h1 .gradient {{
            background: linear-gradient(135deg, var(--gooaye-primary), var(--yutinghao-primary));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }}

        .hero-subtitle {{
            font-size: 1.25rem;
            color: var(--text-secondary);
            max-width: 600px;
            margin: 0 auto;
            line-height: 1.8;
        }}

        .podcasts-section {{
            padding: 40px 0 120px;
        }}

        .section-label {{
            font-size: 0.8rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.15em;
            color: var(--text-muted);
            margin-bottom: 32px;
        }}

        .podcast-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
            gap: 24px;
        }}

        .podcast-card {{
            position: relative;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 24px;
            padding: 40px 32px;
            text-decoration: none;
            color: inherit;
            transition: all 0.4s var(--transition-smooth);
            overflow: hidden;
        }}

        .podcast-card::before {{
            content: '';
            position: absolute;
            top: 0; left: 0;
            width: 100%; height: 100%;
            opacity: 0;
            transition: opacity 0.4s;
        }}

        .podcast-card.gooaye::before {{ background: linear-gradient(135deg, rgba(77,184,232,0.1), rgba(245,166,35,0.05)); }}
        .podcast-card.yutinghao::before {{ background: linear-gradient(135deg, rgba(255,255,255,0.05), rgba(128,128,128,0.03)); }}


        .podcast-card:hover {{
            transform: translateY(-8px);
            border-color: transparent;
            box-shadow: 0 20px 60px rgba(0,0,0,0.4);
        }}

        .podcast-card:hover::before {{ opacity: 1; }}

        .podcast-card-content {{ position: relative; z-index: 1; }}

        .podcast-icon {{
            width: 64px; height: 64px;
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 24px;
        }}

        .podcast-card.gooaye .podcast-icon {{ background: var(--gooaye-gradient); }}
        .podcast-card.yutinghao .podcast-icon {{ background: var(--yutinghao-gradient); }}

        .podcast-icon svg {{
            width: 32px; height: 32px;
            color: var(--bg-primary);
        }}

        .podcast-card h3 {{
            font-family: 'Outfit', sans-serif;
            font-size: 1.75rem;
            font-weight: 700;
            margin-bottom: 8px;
            letter-spacing: -0.02em;
        }}

        .podcast-card .host {{
            font-size: 0.95rem;
            color: var(--text-secondary);
            margin-bottom: 16px;
        }}

        .podcast-card .description {{
            font-size: 0.95rem;
            color: var(--text-muted);
            line-height: 1.7;
            margin-bottom: 24px;
        }}

        .podcast-card .stats {{
            display: flex;
            align-items: center;
            gap: 16px;
        }}

        .stat {{
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 0.85rem;
            color: var(--text-secondary);
        }}

        .stat svg {{ width: 16px; height: 16px; }}

        .podcast-card .arrow {{
            position: absolute;
            bottom: 32px; right: 32px;
            width: 48px; height: 48px;
            border-radius: 50%;
            border: 1px solid var(--border-subtle);
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--text-muted);
            opacity: 0;
            transform: translateX(-12px);
            transition: all 0.3s var(--transition-smooth);
        }}

        .podcast-card:hover .arrow {{
            opacity: 1;
            transform: translateX(0);
        }}

        .podcast-card.gooaye:hover .arrow {{ border-color: var(--gooaye-primary); color: var(--gooaye-primary); }}
        .podcast-card.yutinghao:hover .arrow {{ border-color: var(--yutinghao-primary); color: var(--yutinghao-primary); }}

        .arrow svg {{ width: 20px; height: 20px; }}

        .footer {{
            padding: 48px 0;
            border-top: 1px solid var(--border-subtle);
            text-align: center;
        }}

        .footer-text {{
            font-size: 0.9rem;
            color: var(--text-muted);
        }}

        @keyframes fadeInUp {{
            from {{ transform: translateY(24px); }}
            to {{ transform: translateY(0); }}
        }}

        /* transform-only reveal: opacity stays 1 so content is always an LCP candidate
           (opacity:0 entrance animations disqualify elements from LCP -> NO_LCP) */
        .animate-in {{
            animation: fadeInUp 0.8s var(--transition-smooth) both;
        }}

        .delay-1 {{ animation-delay: 0.1s; }}
        .delay-2 {{ animation-delay: 0.2s; }}
        .delay-3 {{ animation-delay: 0.3s; }}
        .delay-4 {{ animation-delay: 0.4s; }}

        /* Latest Episodes Section */
        .latest-section {{
            padding: 0 0 80px;
        }}

        .latest-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 16px;
        }}

        .latest-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 24px;
            text-decoration: none;
            color: inherit;
            transition: all 0.3s var(--transition-smooth);
        }}

        .latest-card:hover {{
            transform: translateY(-4px);
            border-color: rgba(255,255,255,0.15);
            background: var(--bg-card-hover);
        }}

        .latest-meta {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 12px;
        }}

        .latest-podcast {{
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text-muted);
        }}

        .latest-title {{
            font-weight: 600;
            font-size: 1rem;
            margin-bottom: 8px;
            color: var(--text-primary);
            line-height: 1.4;
        }}

        .latest-preview {{
            font-size: 0.85rem;
            color: var(--text-muted);
            line-height: 1.6;
        }}

        /* Freshness badges */
        .fresh-badge {{
            font-size: 0.65rem;
            padding: 3px 8px;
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

        /* Telegram CTA */
        .telegram-cta {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 12px 24px;
            background: rgba(0, 136, 204, 0.15);
            border: 1px solid rgba(0, 136, 204, 0.3);
            border-radius: 100px;
            color: #0088cc;
            text-decoration: none;
            font-size: 0.9rem;
            font-weight: 500;
            transition: all 0.2s;
            margin-top: 32px;
        }}

        .telegram-cta:hover {{
            background: rgba(0, 136, 204, 0.25);
            transform: translateY(-2px);
        }}

        .telegram-cta svg {{ width: 18px; height: 18px; }}

        .how-section {{
            padding: 0 0 80px;
        }}

        .how-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 20px;
        }}

        .how-card {{
            padding: 28px 24px;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
        }}

        .how-icon {{
            width: 40px; height: 40px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--text-secondary);
            margin-bottom: 16px;
        }}

        .how-icon svg {{ width: 20px; height: 20px; }}

        .how-card h2 {{
            font-family: 'Outfit', sans-serif;
            font-size: 1rem;
            font-weight: 600;
            margin-bottom: 8px;
        }}

        .how-card p {{
            font-size: 0.9rem;
            color: var(--text-muted);
            line-height: 1.6;
        }}

        @media (max-width: 768px) {{
            .container {{ padding: 0 16px; }}
            .hero {{ padding: 60px 0 80px; }}
            .podcast-grid {{ grid-template-columns: 1fr; }}
            .latest-grid {{ grid-template-columns: 1fr; }}
            .how-grid {{ grid-template-columns: 1fr; }}
            .orb {{ opacity: 0.25; }}
        }}
    </style>
{analytics_for()}</head>
<body>
    <div class="bg-ambient">
        <div class="orb orb-1"></div>
        <div class="orb orb-2"></div>
        <div class="orb orb-3"></div>
    </div>

    <div class="container">
        <nav class="nav animate-in">
            <div class="nav-logo">
                <div class="nav-logo-icon">
                    <img src="/assets/PodSight-Logo-cropped.jpeg" alt="PodSight">
                </div>
                <span class="nav-logo-text">PodSight 聲見</span>
            </div>
        </nav>

        <main>
        <section class="hero">
            <div class="hero-badge animate-in delay-1">
                <i data-lucide="sparkles"></i>
                AI-Powered Summaries
            </div>
            <h1 class="animate-in delay-2">
                某集 Podcast 上聽過<br><span class="gradient">但想不起來是哪一集？</span>
            </h1>
            <p class="hero-subtitle animate-in delay-3">
                全文逐字稿轉錄，AI 結構化整理。不加個人觀點，不做延伸解讀。<br>
                回顧、搜尋、找到「他在某集講過的那段」。
            </p>
        </section>

        <section class="how-section">
            <div class="section-label animate-in delay-2">運作方式</div>
            <div class="how-grid animate-in delay-3">
                <div class="how-card">
                    <div class="how-icon"><i data-lucide="file-audio"></i></div>
                    <h2>全文逐字稿轉錄</h2>
                    <p>每集音檔完整轉錄，不截取、不省略，確保內容忠於原始節目。</p>
                </div>
                <div class="how-card">
                    <div class="how-icon"><i data-lucide="layers"></i></div>
                    <h2>AI 結構化整理</h2>
                    <p>話題、提到的標的、觀點金句 — 只做整理，不加個人解讀。</p>
                </div>
                <div class="how-card">
                    <div class="how-icon"><i data-lucide="search"></i></div>
                    <h2>回顧與搜尋</h2>
                    <p>聽了上百集，想找「他在某集講過的那段」？摘要讓你快速定位。</p>
                </div>
            </div>
        </section>

        {"" if not latest_html else f'''
        <section class="latest-section">
            <div class="section-label animate-in delay-2">最新摘要</div>
            <div class="latest-grid animate-in delay-3">{latest_html}
            </div>
        </section>
        '''}

        <section class="podcasts-section">
            <div class="section-label animate-in delay-3">收錄節目</div>

            <div class="podcast-grid">
                <a href="/gooaye/" class="podcast-card gooaye animate-in delay-3">
                    <div class="podcast-card-content">
                        <div class="podcast-icon">
                            <i data-lucide="trending-up"></i>
                        </div>
                        <h3>股癌</h3>
                        <p class="host">謝孟恭</p>
                        <p class="description">台股投資心法、產業趨勢深度分析。每週三、六更新。</p>
                        <div class="stats">
                            <span class="stat">
                                <i data-lucide="file-text"></i>
                                {podcast_counts.get('gooaye', 0)} 集摘要
                            </span>
                        </div>
                    </div>
                    <div class="arrow">
                        <i data-lucide="arrow-right"></i>
                    </div>
                </a>

                <a href="/yutinghao/" class="podcast-card yutinghao animate-in delay-3">
                    <div class="podcast-card-content">
                        <div class="podcast-icon">
                            <i data-lucide="bar-chart-2"></i>
                        </div>
                        <h3>游庭皓的財經皓角</h3>
                        <p class="host">游庭皓</p>
                        <p class="description">每日早晨財經速解讀，總經、個股、冷笑話一次到位。</p>
                        <div class="stats">
                            <span class="stat">
                                <i data-lucide="file-text"></i>
                                {podcast_counts.get('yutinghao', 0)} 集摘要
                            </span>
                        </div>
                    </div>
                    <div class="arrow">
                        <i data-lucide="arrow-right"></i>
                    </div>
                </a>

            </div>
        </section>
        </main>

        <footer class="footer">
            <a href="https://t.me/podsight" target="_blank" class="telegram-cta">
                <i data-lucide="send"></i>
                訂閱 Telegram 頻道
            </a>
            <p class="footer-text" style="margin-top: 24px;">
                全文逐字稿轉錄，AI 結構化摘要，不加入個人觀點。內容僅供回顧參考，所有觀點歸屬原節目主持人。
            </p>
        </footer>
    </div>

    <script>
        // lucide loads deferred; DOMContentLoaded fires after deferred scripts execute
        window.addEventListener('DOMContentLoaded', function () {{
            if (window.lucide) lucide.createIcons();
        }});
    </script>
</body>
</html>"""
    return html
