#!/usr/bin/env python3
"""Gera o blog estático a partir de conteudo/*.md. Só biblioteca padrão.

Uso:  python build.py            -> gera em ./site
      python build.py --serve    -> gera e abre http://localhost:8000
"""
import html, json, math, re, shutil, sys
from datetime import date
from pathlib import Path

import gravura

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


def texto_plano(fragmento):
    return html.unescape(re.sub(r"<[^>]*>", "", fragmento)).strip()


def markdown(md, ids=None):
    if ids is None:
        ids = {"conteudo"}
    out, para, lista, tipo, quote, toc = [], [], [], None, [], []

    def fecha():
        nonlocal para, lista, tipo, quote
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>"); para = []
        if lista:
            out.append(f"<{tipo}>" + "".join(f"<li>{inline(i)}</li>" for i in lista) + f"</{tipo}>"); lista = []
        if quote:
            trecho, titulos = markdown("\n".join(quote), ids)
            toc.extend(titulos)
            out.append(f"<blockquote>{trecho}</blockquote>")
            quote = []

    tabela = []

    def fecha_tabela():
        nonlocal tabela
        linhas = [[c.strip() for c in l.strip("|").split("|")] for l in tabela
                  if not re.match(r"^\|[\s:|-]+\|$", l)]
        cab, *resto = linhas
        out.append('<div class="rolagem" tabindex="0" role="region" aria-label="Tabela"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in cab)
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
            fecha()
            n = len(m.group(1))
            titulo = inline(m.group(2))
            texto = texto_plano(titulo)
            raiz = slugify(texto) or "secao"
            ident = raiz
            sufixo = 2
            while ident in ids:
                ident = f"{raiz}-{sufixo}"
                sufixo += 1
            ids.add(ident)
            if n in (2, 3):
                toc.append((n, ident, texto))
            out.append(f'<h{n} id="{ident}">{titulo}</h{n}>')
            continue
        m = re.match(r"!\[([^\]]*)\]\((/[^)\s]+)\)$", s.strip())
        if m:
            fecha()
            alt = html.escape(m.group(1))
            out.append(f'<figure class="imagem"><img src="{html.escape(m.group(2))}" alt="{alt}" loading="lazy" decoding="async">'
                       + (f"<figcaption>{alt}</figcaption>" if alt else "") + "</figure>")
            continue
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
    if not meta.get("leitura"):
        corpo = re.sub(r"</(li|td|th)>", " ", meta["corpo"])
        palavras = len(texto_plano(corpo).split())
        meta["leitura"] = max(1, math.ceil(palavras / 200))
    meta["slug"] = p.stem
    meta["tags"] = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    return meta


# ---------- Layout ----------
TEMAS = [(t, d, slugify(t)) for t, d in CONF["trilhas"]]
PUBLICOS = [("orgaos", "Para órgãos públicos", "/para-orgaos-publicos/",
             "Planejamento, pesquisa de preços, edital e fiscalização."),
            ("fornecedores", "Para fornecedores", "/para-fornecedores/",
             "Prazos, impugnação, recursos e oportunidades de negócio.")]


def secao(p):
    return "artigos" if p["tipo"] == "artigo" else "noticias"


def modificado(p):
    """Data da última mudança de conteúdo: 'atualizado' se houver, senão a de publicação."""
    return p.get("atualizado") or p["data"]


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


def pagina(titulo, descricao, caminho, corpo, extra_head="", tipo="website", titulo_busca=""):
    url = CONF["url"].rstrip("/") + caminho
    # titulo_busca (campo seo_titulo do texto) muda só o <title>; o título da página continua igual
    t = titulo_busca or (titulo if titulo == CONF["titulo"] else f"{titulo} | {CONF['titulo']}")
    chave = CONF.get("google_verificacao", "").strip()
    if chave:
        extra_head = f'<meta name="google-site-verification" content="{html.escape(chave)}">\n{extra_head}'

    def elo(n, h):
        aqui = ' aria-current="page"' if caminho.startswith(h) else ""
        return f'<a href="{h}"{aqui}>{n}</a>'
    secoes = [("Artigos", "/artigos/"), ("Notícias", "/noticias/"),
              ("Temas", "/#temas"), ("Sobre", "/sobre/")]
    nav = "".join(elo(n, h) for n, h in secoes)
    publicos = "".join(elo(n, h) for _, n, h, _ in PUBLICOS)
    temas_rodape = "".join(f'<li><a href="/temas/{s}/">{n}</a></li>' for n, _, s in TEMAS)
    doc = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t)}</title>
<meta name="description" content="{html.escape(descricao)}">
<meta name="theme-color" content="#0b203b">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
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
<link rel="preload" href="/fontes/plex-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/estilo.css">
<script src="/leitura.js" defer></script>
{extra_head}
</head>
<body>
<a class="pular" href="#conteudo">Pular para o conteúdo</a>
<header class="topo">
<div class="faixa topo-linha">
<a class="marca" href="/">{CONF['titulo']}</a>
<nav class="nav" aria-label="Seções">{nav}</nav>
<nav class="publicos" aria-label="Públicos">{publicos}</nav>
</div>
</header>
<main id="conteudo">
{corpo}
</main>
<footer class="rodape"><div class="faixa">
<div class="rodape-grade">
<div>
<p class="marca">{CONF['titulo']}</p>
<p>{CONF['subtitulo']}</p>
<ul>{''.join(f'<li><a href="{h}">{n}</a></li>' for _, n, h, _ in PUBLICOS)}
<li><a href="/creditos/">Créditos das fotos</a></li>
<li><a href="/privacidade/">Privacidade</a></li></ul>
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


FOTOS = json.loads((RAIZ / "conteudo" / "fotos.json").read_text(encoding="utf-8"))


def imagem(chave, preguica=True, medidas="(max-width: 48rem) 100vw, 45vw", ornamento=False):
    """Foto ligada à palavra central do texto; sem foto cadastrada, a gravura gerada (alt vazio)."""
    carga = ' loading="lazy"' if preguica else ' fetchpriority="high"'
    f = FOTOS.get(chave)
    if not f:
        return (f'<img src="/gravuras/{chave}.svg" alt="" width="{gravura.LARG}" height="{gravura.ALT}" decoding="async"'
                f'{carga} class="gravura">')
    return (f'<img src="/fotos/{chave}.webp" srcset="{BASE}/fotos/{chave}-560.webp 560w, {BASE}/fotos/{chave}.webp {f["largura"]}w"'
            f' sizes="{medidas}" alt="{'' if ornamento else html.escape(f["alt"])}" width="{f["largura"]}" height="{f["altura"]}" decoding="async"'
            f'{carga} class="gravura foto">')


def capa_img(p, preguica=True, medidas="(max-width: 48rem) 100vw, 45vw"):
    return imagem(p["slug"], preguica, medidas)


LICENCAS = {"CC BY 2.0": "https://creativecommons.org/licenses/by/2.0/", "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
            "CC0": "https://creativecommons.org/publicdomain/zero/1.0/", "Licença Pexels": "https://www.pexels.com/license/"}


def credito(chave):
    f = FOTOS[chave]
    return (f'<a href="{html.escape(f["fonte"])}" rel="noopener" target="_blank">{html.escape(f["autor"])}</a>, '
            f'<a href="{LICENCAS[f["licenca"]]}" rel="noopener" target="_blank">{f["licenca"]}</a>')


def capa_foto(p):
    """Imagem da página do texto, com o crédito embaixo quando é foto."""
    img = capa_img(p, False, "(max-width: 48rem) 100vw, 36vw")
    if p["slug"] not in FOTOS: return img
    return f'<figure class="foto-capa">{img}<figcaption>Foto: {credito(p["slug"])}</figcaption></figure>'


def destaque(p):
    titulo = html.escape(p["titulo"])
    titulo = re.sub(r"^([^:]{1,22}:) ", r"<em>\1</em> ", titulo)
    link = f"/{secao(p)}/{p['slug']}/"
    return f"""<section class="destaque">
<div class="faixa abertura">
<div class="entrada">
<p class="rubrica">{nome_tipo(p)} em destaque</p>
<h1><a href="{link}">{titulo}</a></h1>
<p class="resumo">{html.escape(p["resumo"])}</p>
<div class="acao">
<a class="botao seta" href="{link}">Ler {nome_tipo(p).lower()}</a>
<div class="dados"><time datetime="{p["data"]}">{data_br(p["data"])}</time>
<span>{p["leitura"]} min de leitura</span></div>
</div>
</div>
{capa_img(p, False)}
</div></section>"""


def manchete(p):
    """Texto recente com a gravura grande, para abrir a lista da página inicial."""
    tema = f'<span>{html.escape(p["tags"][0])}</span>' if p["tags"] else ""
    return f"""<article class="manchete">
{capa_img(p)}
<p class="dados"><strong>{nome_tipo(p)}</strong>{tema}<time datetime="{p["data"]}">{data_br(p["data"])}</time></p>
<h3><a href="/{secao(p)}/{p["slug"]}/">{html.escape(p["titulo"])}</a></h3>
<p class="resumo">{html.escape(p["resumo"])}</p>
</article>"""


def leitores(posts):
    """Os dois públicos do blog, lado a lado, com os textos mais novos de cada um."""
    lados = ""
    for chave, rotulo, h, desc in PUBLICOS:
        itens = "".join(f'<li><a href="/{secao(p)}/{p["slug"]}/">{html.escape(p["titulo"])}</a></li>'
                        for p in [p for p in posts if serve(p, chave)][:3])
        lados += (f'<div class="leitor leitor-{chave}"><h3>{rotulo}</h3><p>{desc}</p><ul>{itens}</ul>'
                  f'<a class="leitor-todos" href="{h}">Ver todos os textos {rotulo[0].lower()}{rotulo[1:]}</a></div>')
    return f'<section class="faixa bloco"><h2 class="titulo-bloco">De que lado da mesa você está?</h2><div class="leitores">{lados}</div></section>'


def cartao(p, nivel=3):
    data = date.fromisoformat(p["data"])
    tema = f'<span>{html.escape(p["tags"][0])}</span>' if p["tags"] else ""
    return f"""<article class="item">
<time datetime="{p["data"]}"><b>{data.day:02}</b> {MESES[data.month-1][:3]} {data.year}</time>
<div>
<p class="dados"><strong>{nome_tipo(p)}</strong>{tema}<span>{p["leitura"]} min de leitura</span></p>
<h{nivel}><a href="/{secao(p)}/{p["slug"]}/">{html.escape(p["titulo"])}</a></h{nivel}>
<p class="resumo">{html.escape(p["resumo"])}</p>
</div>
{capa_img(p, True, "13rem")}
</article>"""


# Apresentação literal de LS-AGI-BRASIL/index.html, #fundador (4096818).
APRESENTACAO = (
    "A LS AGI Brasil foi fundada por Leandro Santos, especialista em contratação pública, com nove "
    "anos de atuação na área. Ele conduziu e instruiu processos licitatórios de grande porte do lado "
    "da administração e acompanha empresas na disputa e na execução de contratos. Os produtos nascem "
    "dessa prática: cada função responde a um problema que apareceu em processo real."
)


def perfil():
    return f"""<div class="perfil faixa">
<img src="/img/fundador-400.webp"
     srcset="{BASE}/img/fundador-400.webp 400w, {BASE}/img/fundador-800.webp 800w"
     sizes="(min-width: 48rem) 240px, 160px" width="400" height="600"
     loading="lazy" decoding="async" alt="Leandro Santos, fundador da LS AGI Brasil">
<div><h2>{CONF["autor"]}</h2><p>{APRESENTACAO}</p></div>
</div>"""


# Faixa curta no topo da página inicial. Sem cargo público, sem órgão, sem e-mail pessoal.
FRASE_TOPO = (
    "Especialista em contratação pública há nove anos. Aqui eu explico licitações, contratos, "
    "PPPs e leilões da B3 com a fonte oficial de cada informação."
)


def contato():
    """Botão de contato: e-mail comercial da empresa se configurado; senão, Instagram da empresa."""
    email = CONF.get("email_contato", "").strip()
    if email:
        return f'<a class="botao" href="mailto:{html.escape(email)}">Fale comigo</a>'
    return (f'<a class="botao" href="https://www.instagram.com/{CONF["instagram_empresa"]}/" '
            f'rel="noopener" target="_blank">Fale comigo</a>')


def apresentacao():
    return f"""<section class="apresentacao" aria-label="Quem escreve">
<div class="faixa apresentacao-grade">
<img src="/leandro-santos-retrato.webp" width="640" height="800" decoding="async"
     alt="Leandro Santos">
<div class="apresentacao-texto">
<p class="apresentacao-nome">{CONF["autor"]}</p>
<p>{FRASE_TOPO}</p>
</div>
<div class="apresentacao-acao">{contato()}<a class="apresentacao-sobre" href="/sobre/">Conheça a trajetória</a></div>
</div></section>"""


def capa(titulo, linha_fina="", antes="", depois="", imagem=""):
    lf = f'<p class="linha-fina">{linha_fina}</p>' if linha_fina else ""
    texto = f'{antes}<h1>{html.escape(titulo)}</h1>{lf}{depois}'
    if imagem:
        return f'<header class="capa capa-texto"><div class="faixa"><div class="entrada">{texto}</div>{imagem}</div></header>'
    return f'<header class="capa"><div class="faixa entrada">{texto}</div></header>'


def pagina_post(p, posts):
    caminho = f"/{secao(p)}/{p['slug']}/"
    esquema = "NewsArticle" if p["tipo"] == "noticia" else "Article"
    head = f'<meta property="article:published_time" content="{p["data"]}">'
    toc = ""
    if p["toc"]:
        links = "".join(
            f'<li class="nivel-{n}"><a href="#{ident}">{html.escape(t)}</a></li>'
            for n, ident, t in p["toc"])
        toc = (f'<nav class="indice" aria-label="Índice do texto"><details open>'
               f'<summary>Índice do texto</summary><ol>{links}</ol></details></nav>')
    trilho = f'<p class="trilho"><a href="/{secao(p)}/">{nome_tipo(p)}</a>' + "".join(
        f'<a href="/temas/{slugify(t)}/">{html.escape(t)}</a>' for t in p["tags"]) + "</p>"
    atual = f'<span>Atualizado em {data_br(p["atualizado"])}</span>' if p.get("atualizado") else ""
    quem = f'<span class="para">{html.escape(para_quem(p))}</span>' if p.get("publico") else ""
    meta = (f'<p class="dados"><span>Por <a href="/sobre/">{CONF["autor"]}</a></span>'
            f'<time datetime="{p["data"]}">{data_br(p["data"])}</time>'
            f'{atual}<span>{p["leitura"]} min de leitura</span>{quem}</p>')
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
    relacionados = (f'<section class="relacionados"><h2>Continue lendo</h2><div class="lista">'
                    f'{"".join(cartao(o) for o in rel)}</div></section>') if rel else ""
    base = CONF["url"].rstrip("/")
    foto = (f'<link itemprop="image" href="{base}/fotos/{p["slug"]}.webp">\n' if p["slug"] in FOTOS else "")
    corpo = f"""<article class="post" itemscope itemtype="https://schema.org/{esquema}">
<meta itemprop="headline" content="{html.escape(p["titulo"])}">
<meta itemprop="description" content="{html.escape(p["resumo"])}">
<meta itemprop="datePublished" content="{p["data"]}">
<meta itemprop="dateModified" content="{modificado(p)}">
<meta itemprop="inLanguage" content="pt-BR">
<link itemprop="mainEntityOfPage" href="{base}{caminho}">
{foto}<span itemprop="author" itemscope itemtype="https://schema.org/Person">
<meta itemprop="name" content="{CONF["autor"]}">
<link itemprop="image" href="{base}/img/fundador-800.webp">
<link itemprop="url" href="{base}/sobre/">
</span>
<span itemprop="publisher" itemscope itemtype="https://schema.org/Organization">
<meta itemprop="name" content="{CONF["empresa"]}">
</span>
{capa(p["titulo"], html.escape(p["resumo"]), trilho, meta, capa_foto(p))}
<div class="faixa leitura{"" if toc else " leitura-simples"}">
{toc}
<div class="texto" itemprop="articleBody">
{p["corpo"]}
</div>
</div>
<footer>{perfil()}</footer>
</article>
<div class="faixa pos">
{video}
<aside class="chamada">
<div><h2>Quer receber o próximo texto?</h2>
<p>Siga no Instagram ou assine o <a href="/feed.xml">RSS</a>.</p></div>
<p class="botoes">{botoes}</p>
</aside>
{relacionados}
</div>"""
    return caminho, pagina(p["titulo"], p["resumo"], caminho, corpo, head, "article", p.get("seo_titulo", ""))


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
    def recente(itens):
        return max((modificado(p) for p in itens), default="")

    urls = {"/": recente(posts)}  # endereço -> data da última mudança real (vazia sai sem lastmod)
    (SAIDA / "gravuras").mkdir()
    for p in posts:
        tema = slugify(p["tags"][0]) if p["tags"] else ""
        (SAIDA / "gravuras" / f"{p['slug']}.svg").write_text(gravura.desenha(p["slug"], tema), encoding="utf-8")
    for _, _, s in TEMAS:
        (SAIDA / "gravuras" / f"tema-{s}.svg").write_text(gravura.desenha(s, s), encoding="utf-8")

    def grava(caminho, conteudo):
        destino = SAIDA / caminho.strip("/") / "index.html" if caminho != "/" else SAIDA / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8")

    for p in posts:
        c, h = pagina_post(p, posts); grava(c, h); urls[c] = modificado(p)

    artigos = [p for p in posts if p["tipo"] == "artigo"]
    noticias = [p for p in posts if p["tipo"] == "noticia"]

    def grade(itens, nivel=2):
        return (f'<div class="lista">{"".join(cartao(p, nivel) for p in itens)}</div>' if itens
                else '<p class="vazio">Primeiros textos em breve.</p>')

    trilhas = "".join(
        f'<a class="trilha" href="/temas/{s}/">{imagem(f"tema-{s}", True, "(max-width: 48rem) 7rem, 22vw", True)}<strong>{t}</strong><span>{d}</span>'
        f'<em>{conta(len([p for p in posts if t in p["tags"]]))}</em></a>' for t, d, s in TEMAS)
    principal = next(iter(artigos or noticias), None)
    recentes = [p for p in posts if p is not principal][:6]
    home = apresentacao() + (destaque(principal) if principal else capa(CONF["chamada"]))
    if recentes:
        home += (f'<section class="faixa bloco entrada"><h2 class="titulo-bloco">Últimas publicações</h2>'
                 f'<div class="manchetes">{"".join(manchete(p) for p in recentes[:2])}</div>'
                 f'{grade(recentes[2:], 3) if recentes[2:] else ""}'
                 f'<p class="mais"><a href="/noticias/">Todas as notícias</a><a href="/artigos/">Todos os artigos</a></p></section>')
        home += leitores(posts)
    home += (f'<section class="faixa bloco"><h2 class="titulo-bloco" id="temas">Temas</h2>'
             f'<div class="trilhas">{trilhas}</div></section>')
    grava("/", pagina(CONF["titulo"], CONF["descricao"], "/", home))

    def lista(titulo, desc, caminho, itens):
        grava(caminho, pagina(titulo, desc, caminho, capa(titulo, desc) + f'<section class="faixa bloco">{grade(itens)}</section>'))
        urls[caminho] = recente(itens)

    lista("Artigos", "Guias práticos sobre licitações, contratos, PPPs, concessões e leilões da B3.",
          "/artigos/", artigos)
    lista("Notícias", "Decretos, valores, normas e decisões que mudam a rotina das licitações, com a fonte oficial.",
          "/noticias/", noticias)
    for t, d, s in TEMAS:
        lista(t, d, f"/temas/{s}/", [p for p in posts if t in p["tags"]])
    for k, rot, h, d in PUBLICOS:
        lista(rot, d, h, [p for p in posts if serve(p, k)])

    for f in sorted((RAIZ / "conteudo" / "paginas").glob("*.md")):
        p = le_post(f); c = f"/{p['slug']}/"
        autor = perfil() if p["slug"] == "sobre" else ""
        grava(c, pagina(p["titulo"], p["resumo"], c,
              f'<article>{capa(p["titulo"], html.escape(p["resumo"]))}{autor}'
              f'<div class="faixa leitura leitura-simples">'
              f'<div class="texto">{p["corpo"]}</div></div></article>'))
        urls[c] = modificado(p)

    no_ar = {p["slug"]: (f"/{secao(p)}/{p['slug']}/", p["titulo"]) for p in posts}
    no_ar |= {f"tema-{s}": (f"/temas/{s}/", f"Tema {t}") for t, _, s in TEMAS}
    linhas = "".join(f'<li><a href="{no_ar[c][0]}">{html.escape(no_ar[c][1])}</a>: {html.escape(FOTOS[c]["alt"])}. '
                     f'Foto: {credito(c)}.</li>' for c in no_ar if c in FOTOS)
    desc = "Autoria, licença e origem das fotos usadas no blog. Todas foram recortadas; nenhuma retrata o local da matéria, salvo quando a descrição diz."
    grava("/creditos/", pagina("Créditos das fotos", desc, "/creditos/", capa("Créditos das fotos", desc)
          + f'<div class="faixa leitura leitura-simples"><div class="texto"><ul>{linhas}</ul></div></div>'))
    urls["/creditos/"] = ""

    base = CONF["url"].rstrip("/")
    (SAIDA / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{base}{u}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>\n" for u, d in urls.items()) + "</urlset>\n",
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
