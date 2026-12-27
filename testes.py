"""Testes sem internet e sem conta: python -m unittest testes"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests
import spotipy

import playlist as p


def faixa(nome, artista, segundos=200, uri="spotify:track:1"):
    return {"name": nome, "artists": [{"name": artista}], "duration_ms": segundos * 1000, "uri": uri}


def pedida(artista, nome, segundos=None, certo=True):
    return {"artista": artista, "nome": nome, "certo": certo, "segundos": segundos}


def resposta(status, corpo, cabecalhos=None):
    r = requests.Response()
    r.status_code, r._content, r.url = status, json.dumps(corpo).encode(), "https://api.spotify.com/v1/x"
    r.headers.update(cabecalhos or {})
    return r


class Textos(unittest.TestCase):
    def test_tira_enfeites_do_titulo(self):
        for sujo, limpo in [("Miley Cyrus - Flowers (Official Video)", "Miley Cyrus - Flowers"),
                            ("Matuê - Conexões de Máfia feat. Rich The Kid [Clipe Oficial]", "Matuê - Conexões de Máfia"),
                            ("Doja Cat - Demons (Lyrics) | Legendado", "Doja Cat - Demons"),
                            ("[DnB] - Feint - We Won't Be Alone [Monstercat Release]", "Feint - We Won't Be Alone"),
                            ("Bus Driver - Imaginary Places HQ", "Bus Driver - Imaginary Places"),
                            ("Hallelujah (Live)", "Hallelujah (Live)"),
                            ("Leftovers", "Leftovers")]:
            self.assertEqual(p.limpar(sujo), limpo)

    def test_separa_artista_e_musica(self):
        self.assertEqual(p.separar("The Beatles – Now And Then"), ("The Beatles", "Now And Then", True))
        self.assertEqual(p.separar("Seven", "Jung Kook - Topic"), ("Jung Kook", "Seven", True))
        self.assertEqual(p.separar("Vampire", "OliviaRodrigoVEVO"), ("OliviaRodrigo", "Vampire", True))
        self.assertEqual(p.separar("Anti-Hero", "Taylor Swift"), ("Taylor Swift", "Anti-Hero", False))

    def test_le_a_lista_em_texto(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta, "m.txt")
            arquivo.write_text("# comentário\n\nLéo Santana - Zona de Perigo\nCupid\n", encoding="utf-8-sig")
            self.assertEqual(p.ler_texto(arquivo), [pedida("Léo Santana", "Zona de Perigo"), pedida("", "Cupid")])


class Escolha(unittest.TestCase):
    def buscar(self, musica, *faixas):
        sp = mock.Mock()
        sp.search.return_value = {"tracks": {"items": list(faixas)}}
        self.sp = sp
        return p.procurar(sp, musica)

    def test_prefere_a_musica_certa_ao_primeiro_resultado(self):
        certa = faixa("Flowers", "Miley Cyrus")
        self.assertIs(self.buscar(pedida("Miley Cyrus", "Flowers"), faixa("Flowers (Karaoke)", "Sing King"), certa), certa)
        self.assertLessEqual(self.sp.search.call_args.kwargs["limit"], 10)  # máximo que o Spotify aceita

    def test_aceita_ordem_trocada_e_versao_remasterizada(self):
        self.assertTrue(self.buscar(pedida("Yesterday", "The Beatles"), faixa("Yesterday - Remastered 2009", "The Beatles")))

    def test_video_de_canal_de_fa(self):
        # o canal não é o artista: tenta de novo só com o nome, que precisa ser quase igual
        certa = faixa("Uso", "SID")
        sp = mock.Mock()
        sp.search.side_effect = [{"tracks": {"items": []}}, {"tracks": {"items": [certa]}}]
        self.assertIs(p.procurar(sp, pedida("TGE93", "Uso", certo=False)), certa)
        self.assertEqual([c.kwargs["q"] for c in sp.search.call_args_list], ["TGE93 Uso", "Uso"])
        self.assertIsNone(self.buscar(pedida("animelab", "Demon Slayer", certo=False), faixa("Demons", "Doja Cat")))

    def test_nao_troca_o_remix_pela_original(self):
        remix = pedida("Sylvan Esso", "Hey Mami (Big Wild Remix)")
        original, certa = faixa("Hey Mami", "Sylvan Esso"), faixa("Hey Mami - Big Wild Remix", "Sylvan Esso")
        self.assertLess(p.nota(remix, original), p.MINIMO)
        self.assertGreater(p.nota(remix, certa), 0.9)
        self.assertLess(p.nota(pedida("Sylvan Esso", "Hey Mami"), certa), p.nota(pedida("Sylvan Esso", "Hey Mami"), original))
        self.assertGreater(p.nota(pedida("Oasis", "Wonderwall (Ao Vivo)"), faixa("Wonderwall - Live", "Oasis")), p.MINIMO)
        self.assertGreater(p.nota(pedida("Lemaitre", "Closer (UK Version)"), faixa("Closer", "Lemaitre")), p.MINIMO)

    def test_recusa_musica_diferente(self):
        self.assertIsNone(self.buscar(pedida("Veigh", "Novo Balanço"), faixa("Evidências", "Chitãozinho & Xororó")))
        self.assertIsNone(self.buscar(pedida("Veigh", "Novo Balanço")))


class Spotify(unittest.TestCase):
    def cliente(self, *respostas):
        self.sessao = mock.Mock(spec=requests.Session)
        self.sessao.request.side_effect = respostas
        return spotipy.Spotify(auth="falso", requests_session=self.sessao)

    def pedidos(self):
        return [(c.args[0], c.args[1].split("/v1/")[1], json.loads(c.kwargs["data"])) for c in self.sessao.request.call_args_list]

    def test_cria_fora_do_perfil_e_envia_de_100_em_100(self):
        nova = {"id": "abc", "external_urls": {"spotify": "https://open.spotify.com/playlist/abc"}}
        sp = self.cliente(resposta(201, nova), resposta(201, {}), resposta(201, {}))
        uris = [f"spotify:track:{i}" for i in range(130)]
        self.assertTrue(p.criar(sp, "Teste", uris, publica=False).endswith("/abc"))
        criar, um, dois = self.pedidos()
        self.assertEqual(criar[:2], ("POST", "me/playlists"))
        self.assertEqual((criar[2]["name"], criar[2]["public"]), ("Teste", False))
        self.assertEqual(um, ("POST", "playlists/abc/items", {"uris": uris[:100]}))
        self.assertEqual(dois, ("POST", "playlists/abc/items", {"uris": uris[100:]}))

    def test_espera_quando_o_spotify_pede_calma(self):
        vazio = {"tracks": {"items": []}}
        sp = self.cliente(resposta(429, {"error": {"message": "x"}}, {"Retry-After": "2"}), resposta(200, vazio))
        with mock.patch.object(p.time, "sleep") as dormir:
            self.assertIsNone(p.procurar(sp, pedida("A", "B")))
        dormir.assert_called_once_with(3)

    def test_avisa_se_parou_no_meio(self):
        nova = {"id": "abc", "external_urls": {"spotify": "x"}}
        sp = self.cliente(resposta(201, nova), resposta(201, {}), resposta(403, {"error": {"message": "x"}}))
        with self.assertRaisesRegex(p.Parou, "Premium.*só 100 das 130"):
            p.criar(sp, "Teste", [f"spotify:track:{i}" for i in range(130)], publica=False)

    def test_nao_dorme_horas_se_a_cota_acabou(self):
        sp = self.cliente(resposta(429, {"error": {"message": "x"}}, {"Retry-After": "36000"}))
        with mock.patch.object(p.time, "sleep") as dormir, self.assertRaises(p.Parou):
            p.procurar(sp, pedida("A", "B"))
        dormir.assert_not_called()


if __name__ == "__main__":
    unittest.main()
