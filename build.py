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
TEMAS = [(t, d, slugify(t)) for t, d in CONF["trilhas"]]
PUBLICOS = [("orgaos", "Para órgãos públicos", "/para-orgaos-publicos/", "Sou de órgão público",
             "Planejamento, pesquisa de preços, edital e fiscalização."),
            ("fornecedores", "Para fornecedores", "/para-fornecedores/", "Sou fornecedor",
             "Prazos, impugnação, recursos e oportunidades de negócio.")]


def tem(arquivo):
    return (RAIZ / "tema" / arquivo).exists()


def secao(p):
    return "artigos" if p["tipo"] == "artigo" else "noticias"


def nome_tipo(p):
    return "Artigo" if p["tipo"] == "artigo" else "Notícia"


def serve(p, chave):
    """O texto interessa a este público? (campo 'publico' do cabeçalho)"""
    pub = p.get("publico", "").lower()
    return ("rgãos" in pub) if chave == "orgaos" else ("ornecedores" in pub)


def para_quem(p):
    pub = p.get("publico", "")
    return f"Para {pub[0].lower()}{pub[1:]}" if pub else ""


def conta(n):
    return "Em breve" if n == 0 else ("1 texto" if n == 1 else f"{n} textos")


def pagina(titulo, descricao, caminho, corpo, extra_head="", tipo="website"):
    url = CONF["url"].rstrip("/") + caminho
    t = titulo if titulo == CONF["titulo"] else f"{titulo} | {CONF['titulo']}"

    def elo(n, h):
        aqui = ' aria-current="page"' if caminho.startswith(h) else ""
        return f'<a href="{h}"{aqui}>{n}</a>'
    nav = "".join(elo(n, h) for n, h in [("Artigos", "/artigos/"), ("Notícias", "/noticias/"), ("Sobre", "/sobre/")])
    temas = "".join(elo(n, f"/temas/{s}/") for n, _, s in TEMAS)
    temas_rodape = "".join(f'<li><a href="/temas/{s}/">{n}</a></li>' for n, _, s in TEMAS)
    doc = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t)}</title>
<meta name="description" content="{html.escape(descricao)}">
<meta name="theme-color" content="#0B1F3A">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{tipo}">
<meta property="og:title" content="{html.escape(titulo)}">
<meta property="og:description" content="{html.escape(descricao)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{CONF['url'].rstrip('/')}/og.png">
<meta property="og:site_name" content="{CONF['titulo']}">
<meta property="og:locale" content="pt_BR">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{CONF['titulo']}" href="/feed.xml">
<link rel="preload" href="/fontes/source-serif-4.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/estilo.css">
{extra_head}
</head>
<body>
<a class="pular" href="#conteudo">Pular para o conteúdo</a>
<header class="topo">
<div class="faixa topo-linha">
<a class="marca" href="/"><span class="selo" aria-hidden="true">§</span>{CONF['titulo']}</a>
<nav class="nav" aria-label="Seções">{nav}</nav>
</div>
<nav class="temas-nav" aria-label="Temas"><div class="faixa">{temas}</div></nav>
</header>
<main id="conteudo">
{corpo}
</main>
<footer class="rodape"><div class="faixa">
<div class="rodape-grade">
<div>
<p class="marca"><span class="selo" aria-hidden="true">§</span>{CONF['titulo']}</p>
<p>{CONF['subtitulo']}</p>
</div>
<div>
<h2>Temas</h2>
<ul>{temas_rodape}</ul>
</div>
<div>
<h2>Acompanhe</h2>
<ul>
<li><a href="https://www.instagram.com/{CONF['instagram_autor']}/" rel="noopener" target="_blank">Instagram @{CONF['instagram_autor']}</a></li>
<li><a href="https://www.instagram.com/{CONF['instagram_empresa']}/" rel="noopener" target="_blank">Instagram @{CONF['instagram_empresa']}</a></li>
<li><a href="{CONF['youtube']}" rel="noopener" target="_blank">YouTube {CONF['youtube_nome']}</a></li>
<li><a href="/feed.xml">RSS</a></li>
</ul>
</div>
</div>
<p class="aviso">Conteúdo informativo. Não substitui parecer jurídico sobre o caso concreto. Confira sempre o texto da lei no Planalto.</p>
</div></footer>
</body>
</html>
"""
    return doc.replace('href="/', f'href="{BASE}/').replace('src="/', f'src="{BASE}/')


def cartao(p, nivel=3, destaque=False):
    tema = f'<span>{html.escape(p["tags"][0])}</span>' if p["tags"] else ""
    quem = f'<span class="para">{html.escape(para_quem(p))}</span>' if p.get("publico") else ""
    return (f'<article class="item{" item-destaque" if destaque else ""}">'
            f'<p class="item-meta"><span class="tipo">{nome_tipo(p)}</span>{tema}'
            f'<time datetime="{p["data"]}">{data_br(p["data"])}</time></p>'
            f'<h{nivel}><a href="/{secao(p)}/{p["slug"]}/">{html.escape(p["titulo"])}</a></h{nivel}>'
            f'<p class="item-resumo">{html.escape(p["resumo"])}</p>'
            f'<p class="item-pe">{quem}<span>{p.get("leitura", "5")} min de leitura</span></p></article>')


def capa(titulo, linha_fina="", antes="", depois=""):
    lf = f'<p class="linha-fina">{linha_fina}</p>' if linha_fina else ""
    return (f'<header class="capa"><div class="faixa">{antes}<h1>{html.escape(titulo)}</h1>{lf}{depois}</div></header>')


def pagina_post(p, posts):
    caminho = f"/{secao(p)}/{p['slug']}/"
    ld = {"@context": "https://schema.org", "@type": "NewsArticle" if p["tipo"] == "noticia" else "Article",
          "headline": p["titulo"], "description": p["resumo"], "datePublished": p["data"],
          "dateModified": p.get("atualizado", p["data"]), "inLanguage": "pt-BR",
          "author": {"@type": "Person", "name": CONF["autor"],
                     "image": CONF["url"].rstrip("/") + "/leandro-santos-retrato.webp",
                     "url": f"https://www.instagram.com/{CONF['instagram_autor']}/"},
          "publisher": {"@type": "Organization", "name": CONF["empresa"]},
          "mainEntityOfPage": CONF["url"].rstrip("/") + caminho}
    head = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    head += f'\n<meta property="article:published_time" content="{p["data"]}">'
    toc = ""
    if len(p["toc"]) >= 3:
        toc = '<nav class="indice" aria-label="Neste texto"><p>Neste texto</p><ol>' + "".join(
            f'<li><a href="#{i}">{inline(t)}</a></li>' for i, t in p["toc"]) + "</ol></nav>"
    trilho = f'<p class="trilho"><a href="/{secao(p)}/">{nome_tipo(p)}</a>' + "".join(
        f'<a href="/temas/{slugify(t)}/">{html.escape(t)}</a>' for t in p["tags"]) + "</p>"
    atual = f'<span>Atualizado em {data_br(p["atualizado"])}</span>' if p.get("atualizado") else ""
    quem = f'<span class="para">{html.escape(para_quem(p))}</span>' if p.get("publico") else ""
    avatar = ('<img class="avatar" src="/leandro-santos-avatar.webp" alt="" width="36" height="36">'
              if tem("leandro-santos-avatar.webp") else "")
    meta = (f'<p class="meta"><span class="autor">{avatar}Por <a href="/sobre/">{CONF["autor"]}</a></span><time datetime="{p["data"]}">{data_br(p["data"])}</time>'
            f'{atual}<span>{p.get("leitura", "5")} min de leitura</span>{quem}</p>')
    video = ""
    if p.get("video"):
        video = (f'<aside class="chamada"><div><h2>Em vídeo</h2><p>{html.escape(p["video_titulo"])}</p></div>'
                 f'<p class="botoes"><a class="botao" href="{p["video"]}" rel="noopener" target="_blank">Assistir no YouTube</a></p></aside>')
    # perfil certo para cada público: fornecedores -> empresa; órgãos -> autor; os dois -> ambos
    perfis = []
    if serve(p, "orgaos") or not serve(p, "fornecedores"): perfis.append(CONF["instagram_autor"])
    if serve(p, "fornecedores"): perfis.append(CONF["instagram_empresa"])
    botoes = "".join(f'<a class="botao" href="https://www.instagram.com/{u}/" rel="noopener" target="_blank">Seguir @{u}</a>'
                     for u in perfis)
    outros = [o for o in posts if o is not p]
    rel = [o for o in outros if set(o["tags"]) & set(p["tags"])]
    rel = (rel + [o for o in outros if o not in rel])[:3]
    relacionados = (f'<section class="relacionados"><h2>Continue lendo</h2><div class="lista lista-3">'
                    f'{"".join(cartao(o) for o in rel)}</div></section>') if rel else ""
    corpo = f"""<article class="post">
{capa(p["titulo"], html.escape(p["resumo"]), trilho, meta)}
<div class="faixa leitura{"" if toc else " leitura-simples"}">
{toc}
<div class="texto">
{p["corpo"]}
</div>
</div>
<div class="faixa pos">
{video}
<aside class="chamada">
<div><h2>Quer receber o próximo texto?</h2>
<p>Siga no Instagram ou assine o <a href="/feed.xml">RSS</a>.</p></div>
<p class="botoes">{botoes}</p>
</aside>
{relacionados}
</div>
</article>"""
    return caminho, pagina(p["titulo"], p["resumo"], caminho, corpo, head, "article")


def main():
    if SAIDA.exists(): shutil.rmtree(SAIDA)
    shutil.copytree(RAIZ / "tema", SAIDA)  # estilo.css, fontes/, favicon.svg, og.png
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
        c, h = pagina_post(p, posts); grava(c, h); urls.append(c)

    artigos = [p for p in posts if p["tipo"] == "artigo"]
    noticias = [p for p in posts if p["tipo"] == "noticia"]

    def grade(itens, vazio="Primeiros textos em breve."):
        return (f'<div class="lista">{"".join(cartao(p) for p in itens)}</div>' if itens
                else f'<p class="vazio">{vazio}</p>')

    portas = "".join(
        f'<a class="porta" href="{h}"><strong>{rot}</strong><span>{d}</span>'
        f'<em>{conta(len([p for p in posts if serve(p, k)]))}</em></a>' for k, _, h, rot, d in PUBLICOS)
    trilhas = "".join(
        f'<a class="trilha" href="/temas/{s}/"><strong>{t}</strong><span>{d}</span>'
        f'<em>{conta(len([p for p in posts if t in p["tags"]]))}</em></a>' for t, d, s in TEMAS)
    recentes = ""
    if posts:
        recentes = (f'<section class="faixa bloco"><h2 class="titulo-bloco">Mais recentes</h2>'
                    f'{cartao(posts[0], destaque=True)}'
                    f'<div class="lista lista-3">{"".join(cartao(p) for p in posts[1:7])}</div></section>')
    figura = '<span class="paragrafo" aria-hidden="true">§</span>'
    if tem("leandro-santos-capa.webp"):
        figura = (f'<figure class="heroi-foto"><img src="/leandro-santos-capa.webp" alt="{CONF["autor"]}" '
                  f'width="899" height="1270" fetchpriority="high"><figcaption>{CONF["autor"]}, autor do blog</figcaption></figure>')
    home = f"""<section class="heroi{' heroi-com-foto' if tem("leandro-santos-capa.webp") else ''}">{figura}<div class="faixa">
<h1>{CONF['chamada']}</h1>
<p class="linha-fina">{CONF['descricao']}</p>
<div class="portas">{portas}</div>
</div></section>
{recentes}
<section class="faixa bloco"><h2 class="titulo-bloco">Temas</h2><div class="trilhas">{trilhas}</div></section>"""
    grava("/", pagina(CONF["titulo"], CONF["descricao"], "/", home))

    def lista(titulo, desc, caminho, miolo):
        grava(caminho, pagina(titulo, desc, caminho, capa(titulo, desc) + f'<section class="faixa bloco">{miolo}</section>'))
        urls.append(caminho)

    blocos = "".join(f'<h2 class="titulo-bloco" id="{s}">{t}</h2>{grade([p for p in artigos if t in p["tags"]])}'
                     for t, _, s in TEMAS)
    lista("Artigos", "Guias práticos sobre licitações, contratos, PPPs, concessões e leilões da B3.", "/artigos/", blocos)
    lista("Notícias", "Decretos, valores, normas e decisões que mudam a rotina das licitações, com a fonte oficial.",
          "/noticias/", grade(noticias, "Em breve."))
    for t, d, s in TEMAS:
        lista(t, d, f"/temas/{s}/", grade([p for p in posts if t in p["tags"]]))
    for k, rot, h, _, d in PUBLICOS:
        lista(rot, d, h, grade([p for p in posts if serve(p, k)]))

    for f in sorted((RAIZ / "conteudo" / "paginas").glob("*.md")):
        p = le_post(f); c = f"/{p['slug']}/"
        retrato = ""
        if p["slug"] == "sobre" and tem("leandro-santos-retrato.webp"):
            retrato = (f'<figure class="retrato"><img src="/leandro-santos-retrato.webp" alt="{CONF["autor"]}" '
                       f'width="640" height="800"><figcaption>{CONF["autor"]}</figcaption></figure>')
        grava(c, pagina(p["titulo"], p["resumo"], c,
              f'<article class="post">{capa(p["titulo"], html.escape(p["resumo"]))}'
              f'<div class="faixa leitura leitura-simples{" com-retrato" if retrato else ""}">{retrato}'
              f'<div class="texto">{p["corpo"]}</div></div></article>'))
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
        f"<link>{base}/{secao(p)}/{p['slug']}/</link>"
        f"<guid>{base}/{secao(p)}/{p['slug']}/</guid>"
        f"<pubDate>{date.fromisoformat(p['data']).strftime('%a, %d %b %Y')} 09:00:00 -0300</pubDate>"
        f"<description>{html.escape(p['resumo'])}</description></item>\n" for p in posts)
    (SAIDA / "feed.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{CONF["titulo"]}</title>'
        f"<link>{base}/</link><description>{html.escape(CONF['descricao'])}</description><language>pt-br</language>\n"
        f"{itens}</channel></rss>\n", encoding="utf-8")
    (SAIDA / "404.html").write_text(pagina("Página não encontrada", CONF["descricao"], "/404.html",
        capa("Página não encontrada", "O endereço mudou ou nunca existiu.")
        + '<section class="faixa bloco"><p class="vazio"><a href="/">Voltar ao início</a> ou veja os '
          '<a href="/artigos/">artigos</a> e as <a href="/noticias/">notícias</a>.</p></section>'),
        encoding="utf-8")
    print(f"OK: {len(posts)} posts, {len(urls)} páginas em {SAIDA}")

    if "--serve" in sys.argv:
        import functools, http.server, webbrowser
        h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SAIDA))
        webbrowser.open("http://localhost:8000")
        http.server.ThreadingHTTPServer(("localhost", 8000), h).serve_forever()


if __name__ == "__main__":
    main()
