# YouTube para Spotify

Cria uma playlist no teu Spotify a partir de:

- uma playlist do **YouTube** ou do **YouTube Music**, pública ou não listada
- um **arquivo de texto**, com uma música por linha

Ele procura cada música, mostra o que achou e só cria a playlist depois do teu "s". O que não tiver um par confiável vai para `nao-encontradas.txt`, em vez de entrar a música errada.

## Antes da primeira vez

Precisa de Python 3.11 ou mais novo e de uma conta **Premium** no Spotify, que é exigência do Spotify para usar a API.

1. Entre em [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard), aceite os termos, se aparecerem, e clique em **Create app**.
2. Dê um nome e uma descrição. Em **Redirect URI**, coloque `http://127.0.0.1:8888/callback`, clique em **Add** e salve.
3. Copie o **Client ID**. A chave secreta (*client secret*) não é usada, então não cole ela em lugar nenhum.
4. Baixe este projeto e instale o que ele usa:

```
pip install -r requirements.txt
```

## Usar

```
python playlist.py "https://music.youtube.com/playlist?list=..." --nome "Minha playlist"
python playlist.py musicas-exemplo.txt --nome "Teste"
```

Na primeira vez ele pede o Client ID e abre o navegador para o login. Depois lembra dos dois.

| Opção | O que faz |
|---|---|
| `--nome "..."` | nome da playlist nova |
| `--publica` | mostra a playlist no teu perfil. Sem isso, ela fica fora dele |
| `--sim` | cria sem perguntar antes |

## Bom saber

- Vídeo de fã, com o título bagunçado, é o que mais fica de fora. Playlist do YouTube Music costuma casar melhor.
- Remix, ao vivo e acústico não são trocados pela versão original. Se o Spotify não tiver aquela versão, ela vai para a lista das não encontradas.
- A playlist nasce fora do teu perfil, mas quem tiver o link consegue abrir. O Spotify não deixa um programa criar playlist privada de verdade. Para fechar, abra ela, clique nos três pontos e em **Tornar privada**.
- O login fica em `.cache` e o Client ID em `client_id.txt`, só no teu computador. O Git ignora os dois.
- O caminho é só de ida: do YouTube para o Spotify.
- Playlist muito grande pode esbarrar no limite do Spotify. O programa avisa e para, dizendo o que já foi feito.

Testes, sem internet e sem conta: `python -m unittest testes`

Licença [MIT](LICENSE). Projeto independente, sem ligação com o Spotify ou o YouTube.
