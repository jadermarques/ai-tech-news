import os
import tempfile

os.environ["NEWS_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["NEWS_DISABLE_SCHEDULER"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import collector, db  # noqa: E402
from app.categorize import categorize  # noqa: E402
from app.main import app  # noqa: E402

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Teste</title>
<item><title>OpenAI launches new GPT model with better reasoning</title><link>https://ex.com/a</link>
<pubDate>Wed, 09 Dec 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;The new large language model improves reasoning. It is available today in the API.&lt;/p&gt;</description></item>
<item><title>Nvidia unveils next-generation GPU for data centers</title><link>https://ex.com/b</link>
<pubDate>Thu, 10 Dec 2026 08:00:00 GMT</pubDate><description>The chip targets AI training clusters.</description></item>
<item><title>EU lawmakers debate AI Act regulation update</title><link>https://ex.com/c</link>
<pubDate>Thu, 10 Dec 2026 09:00:00 GMT</pubDate><description>New policy on AI safety and copyright.</description></item>
</channel></rss>"""

YT = b"""<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">
<title>Canal</title><entry><yt:videoId>x1</yt:videoId><title>Robot learns to walk with diffusion policy</title>
<link rel="alternate" href="https://www.youtube.com/watch?v=x1"/><published>2026-12-10T12:00:00+00:00</published>
<media:group><media:description>A humanoid robot trained in simulation.</media:description></media:group></entry></feed>"""

SITE = b"""<html><head><title>Blog</title></head><body>
<a href="/news/claude-new-agent-features">Introducing new agent features in Claude for developers</a>
<a href="/news/">News</a><a href="/about">About us page link here</a>
<a href="https://other.com/news/x">External article title should be ignored</a>
<a href="/news/interpretability-research"><h3>Interpretability research: tracing model thoughts</h3><p>We publish a paper.</p></a>
</body></html>"""


def fake_fetch(url):
    if "youtube" in url:
        return YT
    if "site.test" in url:
        return SITE
    return RSS


client = TestClient(app)
client.__enter__()


def test_seed_sources_loaded():
    r = client.get("/api/sources")
    assert r.status_code == 200
    assert len(r.json()) >= 50


def test_categorize():
    assert categorize("Nvidia unveils new GPU chip")[0] == "Hardware e Infraestrutura"
    assert categorize("EU AI Act regulation and copyright policy")[0] == "Ética, Segurança e Regulação"
    assert categorize("Something unrelated", default="Pesquisa")[0] == "Pesquisa"


def test_resolve_youtube():
    assert collector.resolve_youtube("UCbfYPyITQ-7l4upoX8nvctg").endswith("channel_id=UCbfYPyITQ-7l4upoX8nvctg")
    page = b'..."channelId":"UCZHmQk67mSJgfCCTn7xBfew"...'
    assert "UCZHmQk67mSJgfCCTn7xBfew" in collector.resolve_youtube("@YannicKilcher", fetch=lambda u: page)


def test_parse_site():
    items = collector.parse_site(SITE.decode(), "https://site.test/news", 10)
    urls = [i["url"] for i in items]
    assert urls == ["https://site.test/news/claude-new-agent-features", "https://site.test/news/interpretability-research"]


def test_collect_and_filters_and_export():
    with db.get_conn() as conn:
        conn.execute("UPDATE sources SET enabled=0")
        conn.execute("INSERT INTO sources(name,url,type,group_name,enabled,max_items,created_at) VALUES ('RSS T','https://rss.test/feed','rss','Teste',1,20,'x')")
        conn.execute("INSERT INTO sources(name,url,type,group_name,enabled,max_items,created_at) VALUES ('YT T','https://www.youtube.com/feeds/videos.xml?channel_id=UCtest0000000000000000000','youtube','Teste',1,20,'x')")
        conn.execute("INSERT INTO sources(name,url,type,group_name,enabled,max_items,created_at) VALUES ('Site T','https://site.test/news','site','Teste',1,20,'x')")
    res = collector.run_collection(trigger="teste", fetch=fake_fetch)
    assert res["new_items"] == 6 and res["errors"] == 0
    # segunda coleta não duplica
    assert collector.run_collection(trigger="teste", fetch=fake_fetch)["new_items"] == 0

    all_items = client.post("/api/items/search", json={"period": "all"}).json()
    assert all_items["total"] == 6
    cats = {i["title"][:6]: i["category"] for i in all_items["items"]}
    assert cats["Nvidia"] == "Hardware e Infraestrutura"
    assert cats["Robot "] == "Robótica"

    r = client.post("/api/items/search", json={"period": "all", "types": ["youtube"]}).json()
    assert r["total"] == 1
    r = client.post("/api/items/search", json={"period": "all", "q": "GPU"}).json()
    assert r["total"] == 1
    st = client.post("/api/items/stats", json={"period": "all"}).json()
    assert st["total"] == 6 and st["unread"] == 6

    ids = [i["id"] for i in all_items["items"][:2]]
    assert client.post("/api/items/bulk", json={"ids": ids, "action": "star"}).status_code == 200
    assert client.post("/api/items/search", json={"period": "all", "starred": True}).json()["total"] == 2

    dg = client.post("/api/digest", json={"filters": {"period": "all"}}).json()
    assert "6 itens" in dg["markdown"]
    for fmt, sig in [("csv", b"\xef\xbb\xbf"), ("json", b"{"), ("md", b"# "), ("pdf", b"%PDF")]:
        r = client.post("/api/export", json={"format": fmt, "filters": {"period": "all", "ids": ids}, "digest": dg["markdown"]})
        assert r.status_code == 200, r.text
        assert r.content.startswith(sig)


def test_source_crud_and_settings():
    r = client.post("/api/sources", json={"name": "Novo", "url": "https://novo.test/feed", "type": "rss", "group_name": "Meu grupo"})
    assert r.status_code == 200
    sid = r.json()["id"]
    assert client.post("/api/sources", json={"name": "Dup", "url": "https://novo.test/feed"}).status_code == 409
    r = client.put(f"/api/sources/{sid}", json={"name": "Novo 2", "url": "https://novo.test/feed", "type": "rss", "group_name": "G", "enabled": False})
    assert r.status_code == 200
    assert client.delete(f"/api/sources/{sid}").status_code == 200

    s = client.put("/api/settings", json={"schedule_hours": "3", "anthropic_api_key": "sk-ant-abcdef1234"}).json()
    assert s["schedule_hours"] == "3" and s["anthropic_api_key"] == "••••1234" and s["has_api_key"]
    # salvar de novo com o valor mascarado não apaga a chave
    s = client.put("/api/settings", json={"anthropic_api_key": "••••1234"}).json()
    assert db.get_settings()["anthropic_api_key"] == "sk-ant-abcdef1234"
    client.put("/api/settings", json={"anthropic_api_key": ""})
