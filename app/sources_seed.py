"""Fontes pré-cadastradas. Todas podem ser editadas, desativadas ou removidas pela interface.

Tipos:
- rss: URL de um feed RSS/Atom.
- youtube: URL do canal (https://www.youtube.com/@handle ou /channel/UC...) ou o ID do canal (UC...).
- site: página HTML; o app procura um feed RSS na página e, se não houver, extrai os links de artigos.
"""

LABS = "Labs e Empresas de IA"
FUND = "Fundações, Pesquisa e Políticas"
REF = "Referências e Influenciadores"
NEWS_AI = "Notícias de IA"
NEWS_TECH = "Notícias de Tecnologia"
PAPERS = "Papers e Pesquisa Acadêmica"
YT = "YouTube"
BR = "Brasil"


def _yt(name, channel_id, category=None, notes=""):
    return {
        "name": name,
        "url": f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}",
        "type": "youtube",
        "group_name": YT,
        "category": category,
        "max_items": 10,
        "notes": notes,
    }


SEED_SOURCES = [
    # --- Labs e empresas ---
    {"name": "OpenAI News", "url": "https://openai.com/news/rss.xml", "group_name": LABS, "category": "Produtos e Lançamentos"},
    {"name": "Anthropic News", "url": "https://www.anthropic.com/news", "type": "site", "group_name": LABS, "category": "Produtos e Lançamentos"},
    {"name": "Google DeepMind Blog", "url": "https://deepmind.google/blog/rss.xml", "group_name": LABS, "category": "Pesquisa"},
    {"name": "Google AI (The Keyword)", "url": "https://blog.google/technology/ai/rss/", "group_name": LABS, "category": "Produtos e Lançamentos"},
    {"name": "Google Research Blog", "url": "https://research.google/blog/rss/", "group_name": LABS, "category": "Pesquisa"},
    {"name": "Meta AI Blog", "url": "https://ai.meta.com/blog/", "type": "site", "group_name": LABS, "category": "Pesquisa"},
    {"name": "Microsoft Research", "url": "https://www.microsoft.com/en-us/research/feed/", "group_name": LABS, "category": "Pesquisa"},
    {"name": "NVIDIA Blog", "url": "https://blogs.nvidia.com/feed/", "group_name": LABS, "category": "Hardware e Infraestrutura"},
    {"name": "Hugging Face Blog", "url": "https://huggingface.co/blog/feed.xml", "group_name": LABS, "category": "Open Source"},
    {"name": "Mistral AI News", "url": "https://mistral.ai/news", "type": "site", "group_name": LABS, "category": "Produtos e Lançamentos"},
    {"name": "AWS Machine Learning Blog", "url": "https://aws.amazon.com/blogs/machine-learning/feed/", "group_name": LABS, "category": "Tutoriais e Ferramentas"},
    {"name": "Apple Machine Learning Research", "url": "https://machinelearning.apple.com/rss.xml", "group_name": LABS, "category": "Pesquisa"},
    # --- Fundações, pesquisa e políticas ---
    {"name": "Berkeley AI Research (BAIR)", "url": "https://bair.berkeley.edu/blog/feed.xml", "group_name": FUND, "category": "Pesquisa"},
    {"name": "Stanford HAI News", "url": "https://hai.stanford.edu/news", "type": "site", "group_name": FUND, "category": "Ética, Segurança e Regulação"},
    {"name": "The Gradient", "url": "https://thegradient.pub/rss/", "group_name": FUND, "category": "Pesquisa"},
    {"name": "Future of Life Institute", "url": "https://futureoflife.org/feed/", "group_name": FUND, "category": "Ética, Segurança e Regulação"},
    {"name": "AI Safety Newsletter (CAIS)", "url": "https://newsletter.safe.ai/feed", "group_name": FUND, "category": "Ética, Segurança e Regulação"},
    {"name": "AI Alignment Forum", "url": "https://www.alignmentforum.org/feed.xml", "group_name": FUND, "category": "Ética, Segurança e Regulação", "enabled": False},
    {"name": "Electronic Frontier Foundation", "url": "https://www.eff.org/rss/updates.xml", "group_name": FUND, "category": "Ética, Segurança e Regulação", "enabled": False},
    # --- Referências e influenciadores ---
    {"name": "Simon Willison", "url": "https://simonwillison.net/atom/everything/", "group_name": REF, "category": "LLMs e Modelos de Linguagem"},
    {"name": "Andrej Karpathy (blog)", "url": "https://karpathy.bearblog.dev/feed/", "group_name": REF, "category": "LLMs e Modelos de Linguagem"},
    {"name": "Lilian Weng (Lil'Log)", "url": "https://lilianweng.github.io/index.xml", "group_name": REF, "category": "Pesquisa"},
    {"name": "Sebastian Raschka (Ahead of AI)", "url": "https://magazine.sebastianraschka.com/feed", "group_name": REF, "category": "LLMs e Modelos de Linguagem"},
    {"name": "Chip Huyen", "url": "https://huyenchip.com/feed.xml", "group_name": REF, "category": "Tutoriais e Ferramentas"},
    {"name": "Ethan Mollick (One Useful Thing)", "url": "https://www.oneusefulthing.org/feed", "group_name": REF, "category": "Negócios e Mercado"},
    {"name": "Jack Clark (Import AI)", "url": "https://importai.substack.com/feed", "group_name": REF, "category": "Pesquisa"},
    {"name": "Nathan Lambert (Interconnects)", "url": "https://www.interconnects.ai/feed", "group_name": REF, "category": "LLMs e Modelos de Linguagem"},
    {"name": "Latent Space (swyx)", "url": "https://www.latent.space/feed", "group_name": REF, "category": "Tutoriais e Ferramentas"},
    {"name": "Gary Marcus", "url": "https://garymarcus.substack.com/feed", "group_name": REF, "category": "Ética, Segurança e Regulação"},
    {"name": "Jay Alammar", "url": "https://jalammar.github.io/feed.xml", "group_name": REF, "category": "Tutoriais e Ferramentas"},
    {"name": "DeepLearning.AI – The Batch (Andrew Ng)", "url": "https://www.deeplearning.ai/the-batch/", "type": "site", "group_name": REF, "category": "Notícias Gerais de IA"},
    # --- Notícias de IA ---
    {"name": "MIT Technology Review – IA", "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed", "group_name": NEWS_AI},
    {"name": "The Verge – IA", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "group_name": NEWS_AI},
    {"name": "TechCrunch – IA", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "group_name": NEWS_AI},
    {"name": "VentureBeat – IA", "url": "https://venturebeat.com/category/ai/feed/", "group_name": NEWS_AI},
    {"name": "Ars Technica – IA", "url": "https://arstechnica.com/ai/feed/", "group_name": NEWS_AI},
    {"name": "Wired – IA", "url": "https://www.wired.com/feed/tag/ai/latest/rss", "group_name": NEWS_AI},
    {"name": "The Decoder", "url": "https://the-decoder.com/feed/", "group_name": NEWS_AI},
    {"name": "MarkTechPost", "url": "https://www.marktechpost.com/feed/", "group_name": NEWS_AI},
    {"name": "Hacker News – IA (100+ pontos)", "url": "https://hnrss.org/newest?q=AI+OR+LLM+OR+GPT+OR+Claude&points=100", "group_name": NEWS_AI},
    # --- Notícias de tecnologia ---
    {"name": "Hacker News – Front Page", "url": "https://hnrss.org/frontpage", "group_name": NEWS_TECH, "category": "Tecnologia em Geral"},
    {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/index", "group_name": NEWS_TECH, "category": "Tecnologia em Geral"},
    {"name": "The Verge", "url": "https://www.theverge.com/rss/index.xml", "group_name": NEWS_TECH, "category": "Tecnologia em Geral", "enabled": False},
    {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "group_name": NEWS_TECH, "category": "Tecnologia em Geral", "enabled": False},
    {"name": "Stratechery (Ben Thompson)", "url": "https://stratechery.com/feed/", "group_name": NEWS_TECH, "category": "Negócios e Mercado"},
    # --- Papers ---
    {"name": "arXiv cs.AI", "url": "https://rss.arxiv.org/rss/cs.AI", "group_name": PAPERS, "category": "Pesquisa", "max_items": 25},
    {"name": "arXiv cs.CL (NLP)", "url": "https://rss.arxiv.org/rss/cs.CL", "group_name": PAPERS, "category": "Pesquisa", "max_items": 25},
    {"name": "arXiv cs.LG (Machine Learning)", "url": "https://rss.arxiv.org/rss/cs.LG", "group_name": PAPERS, "category": "Pesquisa", "max_items": 25, "enabled": False},
    {"name": "arXiv cs.CV (Visão Computacional)", "url": "https://rss.arxiv.org/rss/cs.CV", "group_name": PAPERS, "category": "Visão Computacional e Multimodal", "max_items": 25, "enabled": False},
    # --- Brasil ---
    {"name": "Tecnoblog", "url": "https://tecnoblog.net/feed/", "group_name": BR, "category": "Tecnologia em Geral", "language": "pt"},
    {"name": "Canaltech", "url": "https://canaltech.com.br/rss/", "group_name": BR, "category": "Tecnologia em Geral", "language": "pt"},
    {"name": "Olhar Digital", "url": "https://olhardigital.com.br/feed/", "group_name": BR, "category": "Tecnologia em Geral", "language": "pt", "enabled": False},
    # --- YouTube ---
    _yt("Two Minute Papers", "UCbfYPyITQ-7l4upoX8nvctg", "Pesquisa"),
    _yt("Yannic Kilcher", "UCZHmQk67mSJgfCCTn7xBfew", "Pesquisa"),
    _yt("AI Explained", "UCNJ1Ymd5yFuUPtn21xtRbbw", "LLMs e Modelos de Linguagem"),
    _yt("Andrej Karpathy", "UCXUPKJO5MZQN11PqgIvyuvQ", "Tutoriais e Ferramentas"),
    _yt("Machine Learning Street Talk", "UCMLtBahI5DMrt0NPvDSoIRQ", "Pesquisa"),
    _yt("Lex Fridman", "UCSHZKyawb77ixDdsGog4iWA"),
    _yt("3Blue1Brown", "UCYO_jab_esuFRV4b17AJtAw", "Tutoriais e Ferramentas"),
    _yt("Matthew Berman", "UCawZsQWqfGSbCI5yjkdVkTA", "Produtos e Lançamentos"),
    _yt("Fireship", "UCsBjURrPoezykLs9EqgamOA", "Tecnologia em Geral"),
    _yt("Google DeepMind", "UCP7jMXSY2xbc3KCAE0MHQ-A", "Pesquisa"),
    _yt("OpenAI", "UCXZCJLdBC09xxGZ6gcdrc6A", "Produtos e Lançamentos"),
    _yt("Anthropic", "UCrDwWp7EBBv4NwvScIpBDOA", "Produtos e Lançamentos"),
    _yt("StatQuest", "UCtYLUTtgS3k1Fg4y5tAhLbw", "Tutoriais e Ferramentas"),
]
