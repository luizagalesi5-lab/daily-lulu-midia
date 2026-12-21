# Daily da Lulu no YouTube (Shorts) — como o Claude escreve os itens

Cada post do Daily no Instagram vira também um Short no canal **Daily da Lulu** (YouTube, @daily.lulu.1), **no mesmo horário**.
São **2 Shorts por dia** (um por post). **Nada é gerado no Google Flow**: o robô usa só o que já foi feito para o Instagram.
O robô do GitHub monta/prepara o vídeo (`tools/short_decor.py`) e agenda pela API (`tools/youtube_decor.py`, chave `YT_DAILY_REFRESH_TOKEN`).
O Claude só acrescenta, no `AAAA-MM-DD/agenda.json`, um item `daily_youtube` para cada item `instagram`.

## Post de carrossel (fotos) → Short montado com as fotos

```json
{
 "chave": "yt-1",
 "canal": "daily_youtube",
 "dueAt": "<o mesmo dueAt do ig-1>",
 "titulo": "Conjuntos da Shopee pra usar o verão inteiro #shorts",
 "descricao": "Saia com cropped, pantalona, frente única ou tomara que caia.",
 "imagens": ["<as mesmas imagens do ig-1, na mesma ordem>"],
 "abertura": ["Conjuntos da Shopee", "pra usar o verão inteiro"],
 "itens": [{"nome": "Saia e cropped amarelo", "motivo": "Cor manteiga clareia o look no calor"}],
 "final": ["Qual você usaria? Comenta o número!", "Links na descrição"]
}
```

## Post de vídeo da modelo → o mesmo vídeo vira o Short

```json
{
 "chave": "yt-2",
 "canal": "daily_youtube",
 "dueAt": "<o mesmo dueAt do ig-2>",
 "titulo": "Vestidos longos da Shopee pras festas de fim de ano #shorts",
 "descricao": "Vinho, verde, off-white ou magenta: qual você usaria no Natal?",
 "video": "<o mesmo arquivo de vídeo do ig-2, ex.: video/post2-final.mp4>",
 "itens": [{"nome": "Vestido longo vinho"}, {"nome": "Vestido longo verde"}]
}
```
O robô troca o som do vídeo por uma música de domínio público (`musicas/`). Desde 23/12/2026 nenhuma arte leva código: o robô escreve link e código de cada peça na descrição.
`itens` aqui serve só para os nomes da lista de links na descrição (um por peça do post, na ordem do manifesto).

## Regras
- `chave`: `yt-N` com o mesmo N do `ig-N`; `dueAt` (e `imagens` ou `video`) copiados do `ig-N`.
- Carrossel: um item em `itens` por foto, mesma ordem. `nome` curto (até ~25 letras); `motivo` = por que a peça vale
  (até ~45 letras), tirado do que a foto e o anúncio mostram — nunca inventar preço, tecido ou medida.
- Variar abertura e final de um post para o outro (regra do YouTube contra conteúdo repetitivo).
- `titulo` até 70 letras terminando em `#shorts`; `descricao` 1–2 frases (o robô acrescenta os links de afiliada e o aviso).
- Sem emojis em `abertura`, `itens` e `final` (a fonte do vídeo não desenha emoji).
- Mostrar à Luiza os textos do Short junto com a legenda do Instagram, na mesma aprovação.
- Cota: Daily no máximo 2 Shorts por dia (Decor 1, Below The Headline aos domingos). Não aumentar sem conversar.
