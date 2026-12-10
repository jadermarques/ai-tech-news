"""Categorização por palavras-chave (sem custo, sem dependência externa)."""
from __future__ import annotations

import re

CATEGORIES: dict[str, list[str]] = {
    "LLMs e Modelos de Linguagem": [
        "llm", "large language model", "language model", "gpt", "claude", "gemini", "llama", "mistral",
        "chatgpt", "transformer", "token", "prompt", "fine-tun", "rlhf", "reasoning model", "context window",
        "deepseek", "qwen", "grok", "modelo de linguagem", "chatbot", "inference", "rag", "retrieval",
    ],
    "Agentes e Automação": [
        "agent", "agentic", "agente", "autonomous", "tool use", "computer use", "mcp", "workflow", "copilot",
        "automation", "automação", "coding assistant", "claude code", "codex",
    ],
    "Pesquisa": [
        "paper", "arxiv", "research", "pesquisa", "benchmark", "dataset", "study", "estudo", "neurips", "icml",
        "iclr", "acl", "cvpr", "theorem", "we propose", "novel method", "interpretability", "scaling law",
    ],
    "Produtos e Lançamentos": [
        "launch", "launches", "release", "released", "announc", "introducing", "now available", "lança", "lançamento",
        "anuncia", "new feature", "update", "beta", "rollout", "app", "api",
    ],
    "Negócios e Mercado": [
        "funding", "raises", "valuation", "acquisition", "acquire", "ipo", "revenue", "startup", "investment",
        "investor", "billion", "million", "market", "earnings", "partnership", "deal", "investimento", "mercado",
        "aquisição", "layoff", "ceo", "enterprise",
    ],
    "Ética, Segurança e Regulação": [
        "regulation", "regulat", "policy", "law", "lawsuit", "copyright", "ethic", "safety", "alignment", "bias",
        "privacy", "eu ai act", "congress", "senate", "governance", "risk", "misinformation", "deepfake",
        "regulação", "lei", "ética", "segurança", "privacidade", "processo judicial", "court",
    ],
    "Robótica": ["robot", "robô", "robotic", "humanoid", "autonomous vehicle", "self-driving", "drone", "waymo", "tesla bot"],
    "Visão Computacional e Multimodal": [
        "image", "video", "vision", "multimodal", "diffusion", "text-to-image", "text-to-video", "sora", "imagen",
        "midjourney", "stable diffusion", "visão computacional", "imagem", "vídeo", "3d", "speech", "voice", "audio",
    ],
    "Hardware e Infraestrutura": [
        "gpu", "chip", "nvidia", "tpu", "semiconductor", "data center", "datacenter", "compute", "hardware", "amd",
        "intel", "tsmc", "cluster", "energy", "power plant", "infraestrutura", "cloud", "blackwell",
    ],
    "Open Source": ["open source", "open-source", "open weights", "open-weight", "hugging face", "github", "código aberto", "license", "apache 2.0"],
    "Tutoriais e Ferramentas": [
        "tutorial", "how to", "guide", "explained", "introduction to", "learn", "course", "library", "framework",
        "python", "pytorch", "tips", "como usar", "guia", "curso", "aprenda", "walkthrough",
    ],
    "Ciência e Saúde": ["biology", "protein", "drug", "medical", "health", "medicine", "alphafold", "climate", "science", "saúde", "ciência", "weather"],
    "Tecnologia em Geral": [
        "apple", "google", "microsoft", "amazon", "meta", "smartphone", "iphone", "android", "software", "security",
        "cyber", "hack", "vulnerability", "linux", "windows", "browser", "tecnologia", "celular",
    ],
}

AI_HINTS = re.compile(
    r"\b(ai|a\.i\.|ia|artificial intelligence|inteligência artificial|machine learning|deep learning|neural|llm|gpt|"
    r"model|modelo|openai|anthropic|deepmind|claude|gemini)\b",
    re.I,
)

ALL_CATEGORIES = list(CATEGORIES.keys()) + ["Notícias Gerais de IA"]


def _score(text: str) -> dict[str, int]:
    text_l = text.lower()
    scores: dict[str, int] = {}
    for cat, words in CATEGORIES.items():
        s = 0
        for w in words:
            if len(w) <= 4:
                if re.search(rf"\b{re.escape(w)}\b", text_l):
                    s += 1
            elif w in text_l:
                s += 1
        if s:
            scores[cat] = s
    return scores


def categorize(title: str, content: str = "", default: str | None = None) -> tuple[str, list[str]]:
    """Devolve (categoria principal, lista de tags/categorias secundárias)."""
    title_scores = _score(title or "")
    body_scores = _score((content or "")[:3000])
    total: dict[str, float] = {}
    for cat, s in title_scores.items():
        total[cat] = total.get(cat, 0) + s * 3  # título pesa mais
    for cat, s in body_scores.items():
        total[cat] = total.get(cat, 0) + s
    if default:
        total[default] = total.get(default, 0) + 2.5  # a categoria da fonte desempata
    ranked = sorted(total.items(), key=lambda kv: kv[1], reverse=True)
    tags = [c for c, sc in ranked if sc >= 2][:4]
    if ranked and ranked[0][1] >= 2:
        main = ranked[0][0]
    elif default:
        main = default
    elif AI_HINTS.search(f"{title} {content[:500] if content else ''}"):
        main = "Notícias Gerais de IA"
    else:
        main = "Tecnologia em Geral"
    if main not in tags:
        tags.insert(0, main)
    return main, tags
