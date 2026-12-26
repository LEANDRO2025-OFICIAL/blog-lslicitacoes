# Blog LS Licitações

Site estático de notícias e artigos sobre a Lei nº 14.133/2021. Nada aqui foi publicado.

## Como funciona

- Cada texto é um arquivo `.md` em `conteudo/artigos/` ou `conteudo/noticias/`.
- `python build.py` gera o site em `site/` (só Python padrão, sem instalar nada).
- `python build.py --serve` gera e abre a prévia em http://localhost:8000.
- Texto com `rascunho: sim` no cabeçalho não entra no site.
- O gerador já cria sitemap.xml, robots.txt, feed RSS, página 404, título e descrição por página, Open Graph e dados estruturados (Article/NewsArticle) para o Google.

Cabeçalho de um texto:

```
---
titulo: Título com a palavra que a pessoa digita no Google
seo_titulo: opcional, até 60 letras; troca só o título que aparece no Google
resumo: 1 ou 2 frases (vira a descrição no Google, até ~155 caracteres)
data: 2026-12-02
atualizado: 2026-12-10 (só quando o conteúdo mudar; vai para o topo do texto e para o mapa do site)
tags: Para órgãos públicos, Para fornecedores
publico: Órgãos públicos
leitura: 5
---
```

## Foto de cada texto

1. Ler o texto e escolher **uma palavra central**; procurar uma foto real que mostre essa palavra.
2. Só foto com licença livre para uso comercial (Pexels, CC0, CC BY). Sem marca em destaque, dinheiro, rosto identificável ou órgão que o texto não cita. **Nunca repetir foto.**
3. Salvar em `tema/fotos/` como `<nome-do-texto>.webp` (até 1280 px de largura) e `<nome-do-texto>-560.webp`.
4. Registrar em `conteudo/fotos.json`: palavra, alt (o que aparece na foto), autor, licença, endereço da página da foto, largura e altura.

Texto sem foto registrada sai com a gravura automática, então a publicação nunca trava por falta de imagem.

## Hospedagem recomendada (custo zero, menos manutenção)

1. **Repositório próprio e separado para o blog.** O repositório do canal é privado e guarda vídeos; o blog não deve morar nele. O GitHub Pages gratuito só publica repositório público. Um repositório só com o blog pode ser público sem expor nada.
2. **Cloudflare Pages ou GitHub Pages**, grátis, com HTTPS. A Cloudflare publica também a partir de repositório privado e traz estatística de visitas sem cookies (mais simples para a LGPD).
3. **Domínio**: o ideal é `blog.lslicitacoes.com.br` ou `lslicitacoes.com.br/blog`. Se o domínio ainda não existe, o registro no Registro.br custa cerca de R$ 40 por ano. Sem domínio próprio, o endereço fica `algo.pages.dev`, que funciona, mas passa menos autoridade.
4. Depois de publicar: cadastrar o site no Google Search Console e enviar o `sitemap.xml`.

Trocar o endereço final em `config.json` (`url`) antes de publicar.

## Fluxo de trabalho

Pauta → rascunho (Claude ou Codex) → conferência de cada citação de lei na fonte oficial → revisão do Leo → `python build.py` → envio ao repositório do blog → publicação automática.

## Estratégia de conteúdo

- **Duas trilhas**: "Para órgãos públicos" e "Para fornecedores". O Instagram @oficialleandrosantos fala com órgãos; @lslicitacoes com fornecedores. O blog atende os dois e cada texto aponta para o perfil certo.
- **Cada texto vira 3 peças**: carrossel, vídeo curto e post no blog. O vídeo e o carrossel levam ao texto completo (link na bio).
- **Notícias só com fonte oficial** (DOU, PNCP, Planalto, TCU). Nada de estimativa apresentada como valor oficial.
- **Ritmo realista**: 2 textos por semana. A revisão do Leo é o gargalo, igual nos vídeos.
- Categorias: Licitações, Contratos, PPPs e concessões, Leilões da B3. O público (órgãos ou fornecedores) aparece como selo em cada texto.
- Próximas pautas: Licitações (dispensa e somatório do art. 75, § 1º; recursos do art. 165). Contratos (reequilíbrio econômico-financeiro; aditivos e limites do art. 125). PPPs e concessões (o que é PPP pela Lei 11.079/2004; concessão comum x patrocinada x administrativa). Leilões da B3 (como funciona um leilão de concessão na B3; agenda dos próximos leilões, sempre com o edital oficial).

## Riscos e pontos fracos

- **SEO é lento.** Um blog novo leva de 3 a 6 meses para trazer visitas do Google. Ele constrói autoridade, mas não vai gerar seguidores no Instagram no primeiro mês. O que traz seguidor rápido continua sendo vídeo e carrossel.
- **Concorrência forte.** Conlicitação, Effecti, Zênite e o próprio TCU já ranqueiam nos temas genéricos. A vantagem do Leo está na prática do dia a dia e em temas de cauda longa (dúvidas bem específicas).
- **Valores mudam todo ano.** Textos com valores precisam de revisão em janeiro.
- **Autoria e conflito de interesse.** Se o Leo é servidor de um órgão que licita, vale conferir as regras do estatuto do município antes de assinar conteúdo voltado a fornecedores com a marca de uma empresa de consultoria.
- **Página Sobre** precisa de dados reais do Leo (cargo, formação, experiência). Sem isso o Google dá menos peso ao conteúdo.
