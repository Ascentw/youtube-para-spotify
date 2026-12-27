"""Cria uma playlist no Spotify a partir do YouTube, do YouTube Music ou de uma lista em texto.

    python playlist.py "https://music.youtube.com/playlist?list=..." --nome "Minha playlist"
    python playlist.py musicas.txt --nome "Minha playlist"
"""
import argparse
import logging
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RETORNO = "http://127.0.0.1:8888/callback"
MINIMO = 0.6  # nota de 0 a 1: abaixo disso a música vai para a lista das não encontradas

ENFEITE = r"official|oficial|v[ií]deo|clipe|[áa]udio|lyrics?|letra|legendado|visuali[sz]er|release|\bhd\b|\bhq\b|\b4k\b|\bmv\b"


# ---------- textos ----------

def limpar(titulo):
    """Tira "(Official Video)", "[Letra]", "feat. Fulano" e parecidos."""
    titulo = re.sub(rf"[(\[][^)\]]*(?:{ENFEITE})[^)\]]*[)\]]", " ", titulo, flags=re.I)
    titulo = re.sub(r"[(\[]?\b(?:ft|feat|featuring)\b\.?[^)\]]*[)\]]?", " ", titulo, flags=re.I)
    titulo = titulo.split(" | ")[0]
    titulo = re.sub(r"^\s*\[[^\]]*\]\s*[-–—]?\s*(?=\S)", "", titulo)  # "[DnB] - Artista - Música"
    titulo = re.sub(r"\s+(?:hq|hd|4k)\s*$", "", titulo, flags=re.I)
    return re.sub(r"\s+", " ", titulo).strip(" -–—")


def separar(titulo, canal=""):
    """"Artista - Música" vira as duas partes. Sem o traço, o artista é o canal.

    O terceiro valor diz se o artista é confiável: canal de fã não é o artista."""
    partes = re.split(r"\s+[-–—]\s+", limpar(titulo), maxsplit=1)
    if len(partes) == 2:
        return partes[0], partes[1], True
    artista, oficial = re.subn(r"\s+-\s+(?:Topic|Tema|Tópico)$|\s*VEVO$", "", canal or "", flags=re.I)
    return artista.strip(), partes[0], bool(oficial) or not canal


def simples(texto):
    """Minúsculas, sem acento e sem pontuação, para comparar."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", texto))


def parecido(a, b):
    return SequenceMatcher(None, simples(a), simples(b)).ratio()


# ---------- de onde vêm as músicas ----------

def ler_youtube(url):
    import yt_dlp

    opcoes = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        dados = ydl.extract_info(url, download=False)
    musicas = []
    for item in dados.get("entries") or []:
        if not item or item.get("title") in (None, "[Private video]", "[Deleted video]"):
            continue
        artista, nome, certo = separar(item["title"], item.get("channel") or item.get("uploader"))
        musicas.append({"artista": artista, "nome": nome, "certo": certo, "segundos": item.get("duration")})
    return musicas


def ler_texto(arquivo):
    """Uma música por linha, de preferência "Artista - Música". Linha com # é ignorada."""
    musicas = []
    for linha in Path(arquivo).read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#"):
            artista, nome, certo = separar(linha)
            musicas.append({"artista": artista, "nome": nome, "certo": certo, "segundos": None})
    return musicas


# ---------- Spotify ----------

def entrar(publica):
    """Login pelo navegador. Usa só o Client ID: este programa não pede nem guarda a chave secreta."""
    import spotipy
    logging.getLogger("spotipy").setLevel(logging.CRITICAL)  # os erros já são tratados aqui
    from spotipy.cache_handler import CacheFileHandler
    from spotipy.oauth2 import SpotifyPKCE

    guardado = PASTA / "client_id.txt"
    client_id = guardado.read_text(encoding="utf-8").strip() if guardado.exists() else ""
    if not client_id:
        client_id = input("Cole o Client ID do teu app no Spotify (veja o README): ").strip()
        if not re.fullmatch(r"[0-9a-zA-Z]{32}", client_id):
            sys.exit("Isso não parece um Client ID. Ele tem 32 letras e números.")
        guardado.write_text(client_id, encoding="utf-8")
    permissao = "playlist-modify-public" if publica else "playlist-modify-private"
    login = SpotifyPKCE(client_id=client_id, redirect_uri=RETORNO, scope=permissao,
                        cache_handler=CacheFileHandler(cache_path=str(PASTA / ".cache")))
    # o 429 fica de fora da repetição automática, que pode dormir por horas sem avisar
    return spotipy.Spotify(auth_manager=login, status_forcelist=(500, 502, 503, 504))


class Parou(Exception):
    """O Spotify não deixou continuar. O texto explica o motivo."""


def pedir(funcao, *args, **kwargs):
    """Chama o Spotify e, se ele pedir calma, espera um pouco e tenta de novo."""
    from spotipy.exceptions import SpotifyException

    for _ in range(4):
        try:
            return funcao(*args, **kwargs)
        except SpotifyException as erro:
            if erro.http_status == 403:
                raise Parou("O Spotify recusou o pedido. Confere se a conta é Premium e se o app do painel é dela.")
            if erro.http_status != 429:
                raise Parou(f"O Spotify respondeu com o erro {erro.http_status}: {erro.msg}")
            espera = int((erro.headers or {}).get("Retry-After", 5))
            if espera > 60:
                raise Parou(f"O Spotify pediu uma pausa de {espera // 60} minutos.")
            time.sleep(espera + 1)
    raise Parou("O Spotify continua pedindo uma pausa. Tenta de novo mais tarde.")


def versoes(texto):
    """Remix, ao vivo, acústico...: versões que não podem ser trocadas pela original."""
    texto = simples(texto).replace("ao vivo", "live").replace("acustico", "acoustic")
    return set(re.findall(r"\b(remix|live|acoustic|cover|instrumental|karaoke|sped up|slowed|nightcore)\b", texto))


def nota(musica, faixa):
    """O quanto a faixa do Spotify parece a música pedida, de 0 a 1."""
    titulo = re.split(r"\s+-\s+", limpar(faixa["name"]))[0]
    artistas = [a["name"] for a in faixa["artists"]]
    do_nome = max(parecido(musica["nome"], titulo), parecido(musica["nome"], limpar(faixa["name"])))
    outra_versao = 0.3 if versoes(musica["nome"]) != versoes(faixa["name"]) else 0
    so_nome = do_nome - 0.2  # sem artista confiável, o nome precisa ser quase igual
    if not musica["artista"]:
        return so_nome - outra_versao

    def do_artista(texto):
        inteiro = f" {simples(texto)} "
        return max(1.0 if f" {simples(a)} " in inteiro else parecido(texto, a) for a in artistas)

    certo = 0.6 * do_nome + 0.4 * do_artista(musica["artista"])
    # alguns vídeos trazem "Música - Artista"
    trocado = 0.6 * parecido(musica["artista"], titulo) + 0.4 * do_artista(musica["nome"])
    total = max(certo, trocado) if musica["certo"] else max(certo, trocado, so_nome)
    if musica["segundos"] and abs(musica["segundos"] - faixa["duration_ms"] / 1000) > 45:
        total -= 0.1
    return total - outra_versao


def procurar(sp, musica):
    buscas = [f'{musica["artista"]} {musica["nome"]}'.strip()]
    if not musica["certo"]:
        buscas.append(musica["nome"])  # segunda chance, sem o nome do canal
    for busca in buscas:
        achadas = pedir(sp.search, q=busca[:200], type="track", limit=5)["tracks"]["items"]
        melhor = max(achadas, key=lambda faixa: nota(musica, faixa), default=None)
        if melhor and nota(musica, melhor) >= MINIMO:
            return melhor
    return None


def criar(sp, nome, uris, publica):
    playlist = pedir(sp.current_user_playlist_create, nome, public=publica)
    for i in range(0, len(uris), 100):  # o Spotify aceita 100 por vez
        try:
            pedir(sp._post, f'playlists/{playlist["id"]}/items', payload={"uris": uris[i:i + 100]})
        except Parou as erro:
            raise Parou(f"{erro} A playlist foi criada, mas entraram só {i} das {len(uris)} músicas.")
    return playlist["external_urls"]["spotify"]


# ---------- programa ----------

def main():
    p = argparse.ArgumentParser(description="Cria uma playlist no Spotify a partir do YouTube ou de um texto.")
    p.add_argument("origem", help="link da playlist do YouTube ou do YouTube Music, ou um arquivo .txt")
    p.add_argument("--nome", default="Minha playlist", help="nome da playlist nova")
    p.add_argument("--publica", action="store_true", help="mostra a playlist no teu perfil")
    p.add_argument("--sim", action="store_true", help="cria sem perguntar antes")
    op = p.parse_args()

    musicas = ler_youtube(op.origem) if op.origem.startswith("http") else ler_texto(op.origem)
    if not musicas:
        sys.exit("Não achei nenhuma música. A playlist do YouTube precisa ser pública ou não listada.")
    print(f"{len(musicas)} músicas na origem. Procurando no Spotify...\n")

    sp = entrar(op.publica)
    uris, faltaram = [], []
    for musica in musicas:
        pedida = " - ".join(x for x in (musica["artista"], musica["nome"]) if x)
        faixa = procurar(sp, musica)
        if not faixa:
            faltaram.append(pedida)
            print(f"  ?  {pedida}")
        elif faixa["uri"] not in uris:
            uris.append(faixa["uri"])
            print(f'  ok {pedida}  ->  {faixa["artists"][0]["name"]} - {faixa["name"]}')

    if faltaram:
        Path("nao-encontradas.txt").write_text("\n".join(faltaram) + "\n", encoding="utf-8")
        print(f"\n{len(faltaram)} sem par confiável. A lista está em nao-encontradas.txt")
    if not uris:
        sys.exit("\nNenhuma música encontrada. Nada foi criado.")
    if not op.sim and input(f'\nCriar "{op.nome}" com {len(uris)} músicas? [s/N] ').strip().lower() not in ("s", "sim"):
        sys.exit("Nada foi criado.")
    print("\nPronto:", criar(sp, op.nome, uris, op.publica))
    if not op.publica:  # o Spotify ignora o pedido de playlist privada feito por programa
        print("Ela está fora do teu perfil, mas abre para quem tem o link. "
              "Para fechar: abre a playlist, três pontos, Tornar privada.")


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except Parou as erro:
        sys.exit(f"\n{erro}")
    except KeyboardInterrupt:
        sys.exit("\nCancelado.")
