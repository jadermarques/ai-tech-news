# 📡 Radar de IA e Tecnologia

Aplicação web para acompanhar as principais notícias de **inteligência artificial e tecnologia** num só lugar: coleta de feeds RSS, canais do YouTube, blogs de referências em IA, labs, fundações e sites de notícias; resume e categoriza cada item; e deixa você **revisar, filtrar, selecionar e exportar** (Markdown, PDF, CSV ou JSON).

## Como rodar

Requisito: Python 3.10 ou mais novo.

**macOS / Linux**

```bash
git clone https://github.com/jadermarques/ai-tech-news.git
cd ai-tech-news
./run.sh
```

**Windows**: dê dois cliques em `run.bat`.

O navegador abre em http://localhost:8000. Clique em **⟳ Coletar agora** para a primeira coleta (leva de 30 s a 1 min).

**Docker** (opcional): `docker compose up -d` e abra http://localhost:8000. Os dados ficam na pasta `data/`.

## O que tem em cada tela

| Tela | Para que serve |
|---|---|
| **Revisão e exportação** | Painel com o que chegou: totais, gráfico por categoria (clique para filtrar), fontes que mais publicaram e volume por dia. Filtros por período, busca, categoria, grupo de fonte, tipo (RSS/YouTube/Site), fonte, não lidos e favoritos. Seleção de itens, marcar lido, favoritar, excluir, **Resumo do período** e **Exportar**. |
| **Fontes** | Lista de todas as fontes, agrupadas. Ativar/desativar, editar, coletar só uma fonte, remover, **+ Nova fonte** (com botão **Testar fonte**), exportar/importar a lista e restaurar as fontes padrão. |
| **Execuções** | Histórico das coletas com o resultado de cada fonte (útil para achar feeds quebrados). |
| **Configurações** | Coleta automática (intervalo em horas), chave da API da Anthropic para resumos com IA e tempo de retenção dos itens. |

## Fontes pré-cadastradas

Cerca de 65 fontes, todas editáveis:

- **Labs e empresas de IA:** OpenAI, Anthropic, Google DeepMind, Google AI, Google Research, Meta AI, Microsoft Research, NVIDIA, Hugging Face, Mistral, AWS ML, Apple ML Research.
- **Fundações, pesquisa e políticas:** BAIR (Berkeley), Stanford HAI, The Gradient, Future of Life Institute, AI Safety Newsletter (CAIS), AI Alignment Forum, EFF.
- **Referências e influenciadores:** Simon Willison, Andrej Karpathy, Lilian Weng, Sebastian Raschka, Chip Huyen, Ethan Mollick, Jack Clark (Import AI), Nathan Lambert, Latent Space, Gary Marcus, Jay Alammar, The Batch (Andrew Ng).
- **Notícias de IA:** MIT Technology Review, The Verge, TechCrunch, VentureBeat, Ars Technica, Wired, The Decoder, MarkTechPost, Hacker News (filtro IA).
- **Tecnologia em geral:** Hacker News, Ars Technica, The Verge, TechCrunch, Stratechery.
- **Papers:** arXiv cs.AI, cs.CL, cs.LG, cs.CV.
- **Brasil:** Tecnoblog, Canaltech, Olhar Digital.
- **YouTube:** Two Minute Papers, Yannic Kilcher, AI Explained, Andrej Karpathy, Machine Learning Street Talk, Lex Fridman, 3Blue1Brown, Matthew Berman, Fireship, Google DeepMind, OpenAI, Anthropic, StatQuest.

Algumas fontes de volume alto começam desativadas (arXiv cs.LG/cs.CV, The Verge geral, TechCrunch geral etc.). Ative na tela **Fontes**.

### Tipos de fonte

- **RSS / Atom:** cole a URL do feed.
- **YouTube:** cole o link do canal (`https://www.youtube.com/@canal`), o link `/channel/UC…` ou só o ID `UC…`. O app converte para o feed do canal.
- **Site:** cole a página que lista as notícias (ex.: `https://www.anthropic.com/news`). O app procura um feed RSS na página; se não houver, extrai os links dos artigos que ficam "abaixo" daquele endereço.

## Resumos e categorias

- **Resumo automático (padrão, sem custo):** as primeiras frases relevantes do texto do item.
- **Resumo com IA (opcional):** informe a chave da API da Anthropic em **Configurações** (ou defina a variável `ANTHROPIC_API_KEY`). Dá para resumir automaticamente os itens novos a cada coleta (com limite por coleta para controlar custo), resumir só os itens selecionados e gerar um **Resumo do período com IA** (destaques, por categoria e tendências).
- **Categorias:** LLMs e Modelos de Linguagem, Agentes e Automação, Pesquisa, Produtos e Lançamentos, Negócios e Mercado, Ética/Segurança/Regulação, Robótica, Visão Computacional e Multimodal, Hardware e Infraestrutura, Open Source, Tutoriais e Ferramentas, Ciência e Saúde, Tecnologia em Geral, Notícias Gerais de IA. A categoria vem de palavras-chave do título e do texto, com a categoria padrão da fonte como desempate. As palavras ficam em `app/categorize.py`.

## Agendamento

1. **Dentro do app:** em **Configurações**, ligue a coleta automática e escolha o intervalo (padrão: a cada 6 horas). Funciona enquanto o app estiver rodando.
2. **Pelo sistema, sem deixar o app aberto:** use a linha de comando.

```bash
# coleta todas as fontes ativas
.venv/bin/python -m app.cli collect
# exporta os itens dos últimos 7 dias (md, pdf, csv ou json) para data/exports/
.venv/bin/python -m app.cli export pdf 7d
```

Exemplo de `crontab -e` no macOS/Linux, coletando às 7h, 12h e 19h:

```
0 7,12,19 * * * cd /caminho/para/ai-tech-news && .venv/bin/python -m app.cli collect >> data/cron.log 2>&1
```

No Windows, use o Agendador de Tarefas apontando para `.venv\Scripts\python.exe -m app.cli collect`, com "Iniciar em" na pasta do projeto.

## Exportação

Na tela de revisão, escolha **Somente selecionados** ou **Todos os itens filtrados**, o formato e, se quiser, inclua o resumo do período:

- **Markdown:** agrupado por categoria, com links (bom para Obsidian, Notion, e-mail).
- **PDF:** mesmo conteúdo, com links clicáveis.
- **CSV:** separado por `;`, com acentos corretos no Excel.
- **JSON:** para usar em outros programas.

## Estrutura

```
app/
  main.py          API e servidor web (FastAPI)
  collector.py     coleta de RSS, YouTube e sites
  categorize.py    categorias por palavras-chave
  summarize.py     resumos extrativos e com Claude
  exporter.py      CSV, JSON, Markdown, PDF
  scheduler.py     coleta agendada
  sources_seed.py  fontes pré-cadastradas
  cli.py           linha de comando
  static/          interface web (HTML, CSS e JS puros)
tests/             testes automatizados (pytest)
data/              banco SQLite e exportações (criado ao rodar, fora do Git)
```

Variáveis de ambiente opcionais: `NEWS_DATA_DIR` (pasta de dados), `NEWS_DB_PATH` (arquivo do banco), `ANTHROPIC_API_KEY`, `NEWS_DISABLE_SCHEDULER=1`.

## Testes

```bash
pip install -r requirements-dev.txt
pytest -q
```
