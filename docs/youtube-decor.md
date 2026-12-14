# Decor da Lulu no YouTube (Shorts) — como o Claude escreve o item

Cada post do Decor no Instagram vira também um Short no canal **Decor da Lulu** (YouTube), **no mesmo horário**.
O robô do GitHub monta o vídeo (`tools/short_decor.py`) e agenda pela API (`tools/youtube_decor.py`).
O Claude só precisa acrescentar, no `decor/AAAA-MM-DD/agenda.json`, um item `decor_youtube` para cada item `decor_instagram`.

## Modelo do item

```json
{
 "chave": "yt-1",
 "canal": "decor_youtube",
 "dueAt": "<o mesmo dueAt do ig-1>",
 "titulo": "6 achadinhos da Shopee pra casa com cara de loja de decor #shorts",
 "descricao": "Abajur de madeira, espelho orgânico, difusor de coração e mais 3 achadinhos da Shopee.",
 "imagens": ["<as mesmas imagens do ig-1, na mesma ordem>"],
 "abertura": ["6 achadinhos da Shopee", "pra casa ficar com cara de loja de decor"],
 "itens": [
  {"nome": "Abajur de madeira", "motivo": "Luz quentinha = clima de hotel à noite"}
 ],
 "final": ["Qual você levaria? Comenta o número!", "Código na foto e link na descrição"]
}
```

## Regras
- `chave`: `yt-N`, com o mesmo N do `ig-N`. `dueAt` e `imagens` copiados do `ig-N`.
- `itens`: um por imagem, na mesma ordem. `nome` curto (até ~25 letras). `motivo` = **por que vale a pena**, uma frase curta
  (até ~45 letras), tirada do que a foto e o anúncio mostram. Nunca inventar preço, medida ou material que não esteja no anúncio.
- **Variar** de um post para o outro (regra do YouTube contra conteúdo repetitivo): alternar o tipo de abertura
  (pergunta, "por menos de R$ X" só se o preço for real, "erro que todo mundo comete", antes/depois) e o texto do final.
- `titulo`: até 70 letras, termina com `#shorts`. `descricao`: 1–2 frases; o robô acrescenta sozinho o aviso dos códigos e de afiliada.
- **Links na descrição (Luiza, 14/12/2026):** o robô põe na descrição a lista "1. Nome: link" com o link de afiliada de cada produto
  (Sub ID `youtube`, gerado pelo robô da Shopee no `links.json`; se faltar, usa o do Instagram). O link não vira clique no Short
  (regra do YouTube), mas fica para copiar. Por isso o 2º texto do `final` sempre avisa: código na foto **e link na descrição**.
- Sem emojis nos textos do vídeo (`abertura`, `itens`, `final`): a fonte do vídeo não desenha emoji.
- Mostrar à Luiza os textos do Short junto com a legenda do Instagram, na mesma aprovação ("pronto").

## O que o robô faz
- Monta `saida/yt-N.mp4` (1080x1920, ~25 s, 3,5 s por produto, colagem na abertura e no final).
- Agenda como privado + publicação no horário do `dueAt` e grava o link em `agendado.json` (`yt-N`).
- Máximo de 3 envios do Decor por rodada (a cota da API é dividida com o Below The Headline).
- Se der erro, grava `{"erro": ...}` em `agendado.json` e não atrapalha o Buffer.
- Música: o robô sorteia (sempre a mesma por post) uma faixa de `musicas/` — gravações do Musopen em domínio público (ver `musicas/CREDITOS.md`).
