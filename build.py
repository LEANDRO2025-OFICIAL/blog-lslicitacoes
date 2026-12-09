#!/usr/bin/env python3
"""Gera o blog estático a partir de conteudo/*.md. Só biblioteca padrão.

Uso:  python build.py            -> gera em ./site
      python build.py --serve    -> gera e abre http://localhost:8000
"""
import html, json, re, shutil, sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).parent
CONF = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
SAIDA = RAIZ / "site"
from urllib.parse import urlparse
BASE = urlparse(CONF["url"]).path.rstrip("/")  # subpasta do GitHub Pages, ex.: /blog-lslicitacoes
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


def data_br(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


# ---------- Markdown mínimo ----------
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: (
        f'<a href="{m.group(2)}"' + (' rel="noopener" target="_blank"' if m.group(2).startswith("http") else "")
        + f">{m.group(1)}</a>"), t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return t


def slugify(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def markdown(md):
    out, para, lista, tipo, quote, toc = [], [], [], None, [], []

    def fecha():
        nonlocal para, lista, tipo, quote
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>"); para = []
        if lista:
            out.append(f"<{tipo}>" + "".join(f"<li>{inline(i)}</li>" for i in lista) + f"</{tipo}>"); lista = []
        if quote:
            out.append("<blockquote>" + markdown(chr(10).join(quote))[0] + "</blockquote>"); quote = []

    tabela = []

    def fecha_tabela():
        nonlocal tabela
        linhas = [[c.strip() for c in l.strip("|").split("|")] for l in tabela
                  if not re.match(r"^\|[\s:|-]+\|$", l)]
        cab, *resto = linhas
        out.append('<div class="rolagem"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in cab)
                   + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r)
                   + "</tr>" for r in resto) + "</tbody></table></div>")
        tabela = []

    for linha in md.splitlines():
        s = linha.rstrip()
        if s.startswith("|"):
            fecha(); tabela.append(s); continue
        elif tabela:
            fecha_tabela()
        if s.startswith(">"):
            if para or lista: fecha()
            quote.append(s[1:].lstrip()); continue
        elif quote:
            fecha()
        m = re.match(r"(#{2,4})\s+(.*)", s)
        if m:
            fecha(); n = len(m.group(1)); txt = m.group(2); ident = slugify(txt)
            if n == 2: toc.append((ident, txt))
            out.append(f'<h{n} id="{ident}">{inline(txt)}</h{n}>'); continue
        m = re.match(r"\s*(?:[-*]|(\d+)\.)\s+(.*)", s)
        if m:
            t = "ol" if m.group(1) else "ul"
            if para or (lista and t != tipo): fecha()
            tipo = t; lista.append(m.group(2)); continue
        if not s.strip():
            fecha(); continue
        if lista and linha.startswith("  "):
            lista[-1] += " " + s.strip(); continue
        if lista: fecha()
        para.append(s.strip())
    if tabela: fecha_tabela()
    fecha()
    return "\n".join(out), toc


def le_post(p):
    txt = p.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", txt, re.S)
    meta = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M))
    meta["corpo"], meta["toc"] = markdown(m.group(2))
    meta["slug"] = p.stem
    meta["tags"] = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    return meta


# ---------- Layout ----------
def pagina(titulo, descricao, caminho, corpo, extra_head="", tipo="website"):
    url = CONF["url"].rstrip("/") + caminho
    t = titulo if titulo == CONF["titulo"] else f"{titulo} | {CONF['titulo']}"
    nav = "".join(f'<a href="{h}">{n}</a>' for n, h in
                  [("Artigos", "/artigos/"), ("Notícias", "/noticias/"), ("Sobre", "/sobre/")])
    doc = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t)}</title>
<meta name="description" content="{html.escape(descricao)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{tipo}">
<meta property="og:title" content="{html.escape(titulo)}">
<meta property="og:description" content="{html.escape(descricao)}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{CONF['titulo']}">
<meta property="og:locale" content="pt_BR">
<meta name="twitter:card" content="summary">
<link rel="alternate" type="application/rss+xml" title="{CONF['titulo']}" href="/feed.xml">
<link rel="stylesheet" href="/estilo.css">
{extra_head}
</head>
<body>
<header class="topo"><div class="faixa">
<a class="marca" href="/"><span class="selo">§</span> {CONF['titulo']}</a>
<nav>{nav}</nav>
</div></header>
<main>
{corpo}
</main>
<footer class="rodape"><div class="faixa">
<p><strong>{CONF['titulo']}</strong> · {CONF['subtitulo']}</p>
<p>Instagram <a href="https://www.instagram.com/{CONF['instagram_autor']}/" rel="noopener" target="_blank">@{CONF['instagram_autor']}</a>
 e <a href="https://www.instagram.com/{CONF['instagram_empresa']}/" rel="noopener" target="_blank">@{CONF['instagram_empresa']}</a>
 · YouTube <a href="{CONF['youtube']}" rel="noopener" target="_blank">{CONF['youtube_nome']}</a> · <a href="/feed.xml">RSS</a></p>
<p class="aviso">Conteúdo informativo. Não substitui parecer jurídico sobre o caso concreto. Confira sempre o texto da lei no Planalto.</p>
</div></footer>
</body>
</html>
"""
    return doc.replace('href="/', f'href="{BASE}/')


def cartao(p):
    secao = "artigos" if p["tipo"] == "artigo" else "noticias"
    return (f'<article class="cartao"><p class="rotulo">{"Artigo" if p["tipo"] == "artigo" else "Notícia"}'
            f' · {data_br(p["data"])}</p><h3><a href="/{secao}/{p["slug"]}/">{html.escape(p["titulo"])}</a></h3>'
            f'<p>{html.escape(p["resumo"])}</p></article>')


def pagina_post(p):
    secao = "artigos" if p["tipo"] == "artigo" else "noticias"
    caminho = f"/{secao}/{p['slug']}/"
    ld = {"@context": "https://schema.org", "@type": "NewsArticle" if p["tipo"] == "noticia" else "Article",
          "headline": p["titulo"], "description": p["resumo"], "datePublished": p["data"],
          "dateModified": p.get("atualizado", p["data"]), "inLanguage": "pt-BR",
          "author": {"@type": "Person", "name": CONF["autor"],
                     "url": f"https://www.instagram.com/{CONF['instagram_autor']}/"},
          "publisher": {"@type": "Organization", "name": CONF["empresa"]},
          "mainEntityOfPage": CONF["url"].rstrip("/") + caminho}
    head = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    head += f'\n<meta property="article:published_time" content="{p["data"]}">'
    toc = ""
    if len(p["toc"]) >= 3:
        toc = '<nav class="indice"><p>Neste texto</p><ol>' + "".join(
            f'<li><a href="#{i}">{inline(t)}</a></li>' for i, t in p["toc"]) + "</ol></nav>"
    publico = f'<span class="publico">{html.escape(p["publico"])}</span>' if p.get("publico") else ""
    atual = f' · atualizado em {data_br(p["atualizado"])}' if p.get("atualizado") else ""
    video = ""
    if p.get("video"):
        video = (f'<aside class="chamada"><p><strong>Em vídeo:</strong> {html.escape(p["video_titulo"])}</p>'
                 f'<a class="botao" href="{p["video"]}" rel="noopener" target="_blank">Assistir no YouTube</a></aside>')
    corpo = f"""<article class="post">
<header class="post-topo">
<p class="rotulo">{"Artigo" if p["tipo"] == "artigo" else "Notícia"} {publico}</p>
<h1>{html.escape(p["titulo"])}</h1>
<p class="linha-fina">{html.escape(p["resumo"])}</p>
<p class="meta">Por {CONF['autor']} · {data_br(p["data"])}{atual} · {p.get("leitura", "5")} min de leitura</p>
</header>
{toc}
<div class="texto">
{p["corpo"]}
</div>
{video}
<aside class="chamada">
<p><strong>Quer receber o próximo texto?</strong> Siga <a href="https://www.instagram.com/{CONF['instagram_autor']}/" rel="noopener" target="_blank">@{CONF['instagram_autor']}</a> no Instagram ou assine o <a href="/feed.xml">RSS</a>.</p>
</aside>
</article>"""
    return caminho, pagina(p["titulo"], p["resumo"], caminho, corpo, head, "article")


def main():
    if SAIDA.exists(): shutil.rmtree(SAIDA)
    SAIDA.mkdir()
    shutil.copy(RAIZ / "tema" / "estilo.css", SAIDA / "estilo.css")
    posts = []
    for pasta, tipo in [("artigos", "artigo"), ("noticias", "noticia")]:
        for f in sorted((RAIZ / "conteudo" / pasta).glob("*.md")):
            p = le_post(f); p["tipo"] = tipo
            if p.get("rascunho") == "sim" and "--rascunhos" not in sys.argv: continue
            posts.append(p)
    posts.sort(key=lambda p: p["data"], reverse=True)
    urls = ["/"]

    def grava(caminho, conteudo):
        destino = SAIDA / caminho.strip("/") / "index.html" if caminho != "/" else SAIDA / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8")

    for p in posts:
        c, h = pagina_post(p); grava(c, h); urls.append(c)

    artigos = [p for p in posts if p["tipo"] == "artigo"]
    noticias = [p for p in posts if p["tipo"] == "noticia"]
    trilhas = "".join(f'<a class="trilha" href="/artigos/#{slugify(t)}"><strong>{t}</strong><span>{d}</span></a>'
                      for t, d in CONF["trilhas"])
    home = f"""<section class="heroi"><div class="faixa">
<p class="rotulo">Contratações públicas, sem enrolação</p>
<h1>{CONF['chamada']}</h1>
<p class="linha-fina">{CONF['descricao']}</p>
<div class="trilhas">{trilhas}</div>
</div></section>
<section class="faixa bloco"><h2>Mais recentes</h2><div class="grade">{"".join(cartao(p) for p in posts[:6])}</div></section>"""
    grava("/", pagina(CONF["titulo"], CONF["descricao"], "/", home))

    def lista(titulo, desc, caminho, itens, agrupar=False):
        if agrupar:
            blocos = ""
            for t, _ in CONF["trilhas"]:
                sel = [p for p in itens if t in p["tags"]]
                conteudo_t = f'<div class="grade">{"".join(cartao(p) for p in sel)}</div>' if sel else "<p>Primeiros textos em breve.</p>"
                blocos += f'<h2 id="{slugify(t)}">{t}</h2>{conteudo_t}'
            corpo_l = blocos
        else:
            corpo_l = f'<div class="grade">{"".join(cartao(p) for p in itens)}</div>' if itens else "<p>Em breve.</p>"
        grava(caminho, pagina(titulo, desc, caminho,
              f'<section class="faixa bloco"><h1>{titulo}</h1><p class="linha-fina">{desc}</p>{corpo_l}</section>'))
        urls.append(caminho)

    lista("Artigos", "Guias práticos sobre licitações, contratos, PPPs, concessões e leilões da B3.",
          "/artigos/", artigos, agrupar=True)
    lista("Notícias", "Decretos, valores, normas e decisões que mudam a rotina das licitações, com a fonte oficial.",
          "/noticias/", noticias)

    for f in sorted((RAIZ / "conteudo" / "paginas").glob("*.md")):
        p = le_post(f); c = f"/{p['slug']}/"
        grava(c, pagina(p["titulo"], p["resumo"], c,
              f'<article class="post"><header class="post-topo"><h1>{html.escape(p["titulo"])}</h1></header>'
              f'<div class="texto">{p["corpo"]}</div></article>'))
        urls.append(c)

    base = CONF["url"].rstrip("/")
    hoje = date.today().isoformat()
    (SAIDA / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{base}{u}</loc><lastmod>{hoje}</lastmod></url>\n" for u in urls) + "</urlset>\n",
        encoding="utf-8")
    (SAIDA / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    itens = "".join(
        f"<item><title>{html.escape(p['titulo'])}</title>"
        f"<link>{base}/{'artigos' if p['tipo'] == 'artigo' else 'noticias'}/{p['slug']}/</link>"
        f"<guid>{base}/{'artigos' if p['tipo'] == 'artigo' else 'noticias'}/{p['slug']}/</guid>"
        f"<pubDate>{date.fromisoformat(p['data']).strftime('%a, %d %b %Y')} 09:00:00 -0300</pubDate>"
        f"<description>{html.escape(p['resumo'])}</description></item>\n" for p in posts)
    (SAIDA / "feed.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{CONF["titulo"]}</title>'
        f"<link>{base}/</link><description>{html.escape(CONF['descricao'])}</description><language>pt-br</language>\n"
        f"{itens}</channel></rss>\n", encoding="utf-8")
    (SAIDA / "404.html").write_text(pagina("Página não encontrada", CONF["descricao"], "/404.html",
        '<section class="faixa bloco"><h1>Página não encontrada</h1><p><a href="/">Voltar ao início</a></p></section>'),
        encoding="utf-8")
    print(f"OK: {len(posts)} posts, {len(urls)} páginas em {SAIDA}")

    if "--serve" in sys.argv:
        import functools, http.server, webbrowser
        h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SAIDA))
        webbrowser.open("http://localhost:8000")
        http.server.ThreadingHTTPServer(("localhost", 8000), h).serve_forever()


if __name__ == "__main__":
    main()
