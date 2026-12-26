"""Verificações do tema com a biblioteca padrão. Execute python3 -m unittest."""

import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build


class Tema(unittest.TestCase):
    def test_indice(self):
        corpo, indice = build.markdown(
            "## **Critérios**\n### Preço\n### Preço\n#### Detalhe\n## Conteúdo"
        )
        self.assertEqual(indice, [
            (2, "criterios", "Critérios"),
            (3, "preco", "Preço"),
            (3, "preco-2", "Preço"),
            (2, "conteudo-2", "Conteúdo"),
        ])
        for _, ident, _ in indice:
            self.assertEqual(corpo.count(f'id="{ident}"'), 1)

    def test_imagem(self):
        corpo, _ = build.markdown("![Capa do carrossel](/img/posts/x/01.jpg)")
        self.assertIn('<figure class="imagem"><img src="/img/posts/x/01.jpg" alt="Capa do carrossel" loading="lazy"', corpo)
        self.assertIn("<figcaption>Capa do carrossel</figcaption>", corpo)
        self.assertNotIn("<p>", corpo)

    def test_estimativa_sem_metadado(self):
        with TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "exemplo.md"
            arquivo.write_text("---\ntitulo: Teste\n---\n" + "texto " * 201, encoding="utf-8")
            self.assertEqual(build.le_post(arquivo)["leitura"], 2)

    def test_gravura(self):
        import gravura
        for tema in gravura.FAMILIAS:
            a = gravura.desenha("texto-a", tema)
            self.assertEqual(a, gravura.desenha("texto-a", tema))
            self.assertNotEqual(a, gravura.desenha("texto-b", tema))
            self.assertLess(len(a), 20000)

    def test_fotos(self):
        fontes = [f["fonte"] for f in build.FOTOS.values()]
        self.assertEqual(len(fontes), len(set(fontes)), "foto repetida")
        for chave, f in build.FOTOS.items():
            with self.subTest(chave=chave):
                self.assertTrue(f["alt"] and f["autor"] and f["palavra"])
                self.assertIn(f["licenca"], build.LICENCAS)
                for final in ("", "-560"):
                    self.assertTrue((build.RAIZ / f"tema/fotos/{chave}{final}.webp").is_file())
        self.assertIn("/gravuras/texto-sem-foto.svg", build.imagem("texto-sem-foto"))

    def test_verificacao_google(self):
        with patch.dict(build.CONF, {"google_verificacao": ""}):
            self.assertNotIn("google-site-verification", build.pagina("T", "D", "/", ""))
        with patch.dict(build.CONF, {"google_verificacao": "abc_123"}):
            self.assertIn('<meta name="google-site-verification" content="abc_123">', build.pagina("T", "D", "/", ""))

    def test_site(self):
        with TemporaryDirectory() as pasta:
            site = Path(pasta) / "site"
            with patch.object(build, "SAIDA", site):
                build.main()
            mapa = (site / "sitemap.xml").read_text(encoding="utf-8")
            for pasta in ("artigos", "noticias"):
                for fonte in (build.RAIZ / "conteudo" / pasta).glob("*.md"):
                    p = build.le_post(fonte)
                    if p.get("rascunho") == "sim": continue
                    with self.subTest(texto=fonte.stem):
                        self.assertIn(f"/{pasta}/{fonte.stem}/</loc><lastmod>{build.modificado(p)}</lastmod>", mapa)
                        doc = (site / pasta / fonte.stem / "index.html").read_text(encoding="utf-8")
                        if p.get("seo_titulo"):
                            self.assertLessEqual(len(p["seo_titulo"]), 70)
                            self.assertIn(f"<title>{build.html.escape(p['seo_titulo'])}</title>", doc)
                        self.assertEqual('itemprop="image" href="' + build.CONF["url"] + "/fotos/" in doc, fonte.stem in build.FOTOS)
            home = (site / "index.html").read_text(encoding="utf-8")
            artigos = (site / "artigos/index.html").read_text(encoding="utf-8")
            primeiro = re.search(r'<h2><a href="([^"]+)"', artigos)
            if primeiro:
                self.assertIn(f'<h1><a href="{primeiro[1]}">', home)
            for arquivo in site.rglob("*.html"):
                with self.subTest(arquivo=arquivo.relative_to(site)):
                    doc = arquivo.read_text(encoding="utf-8")
                    self.assertNotRegex(doc, r'(?i)<style\b|\s(?:style|onclick)=')
                    scripts = re.findall(r"<script.*?</script>", doc, re.S | re.I)
                    self.assertEqual(scripts, [f'<script src="{build.BASE}/leitura.js" defer></script>'])
                    ids = re.findall(r' id="([^"]+)"', doc)
                    self.assertEqual(len(ids), len(set(ids)))
                    for destino in re.findall(r'href="#([^"]+)"', doc):
                        self.assertIn(destino, ids)
                    if arquivo == site / "index.html":
                        self.assertIn('class="apresentacao"', doc)
                        self.assertIn(build.FRASE_TOPO, doc)
                        self.assertNotIn("\u2014", build.FRASE_TOPO)
                    if 'class="post"' in doc or arquivo.parent.name == "sobre":
                        self.assertIn(build.APRESENTACAO, doc)
                        for largura in (400, 800):
                            foto = f"img/fundador-{largura}.webp"
                            self.assertTrue((site / foto).is_file())
                            self.assertIn(f"{build.BASE}/{foto} {largura}w", doc)
