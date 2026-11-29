import os
import re

os.environ.setdefault("RESEND_API_KEY", "teste")
os.environ.setdefault("MAIL_FROM", "a@b.pt")
os.environ.setdefault("MAIL_FROM_ORC", "a@b.pt")
os.environ.setdefault("MAIL_FROM_CONT", "a@b.pt")
os.environ.setdefault("OWNER_EMAIL", "dono@b.pt")

import pytest
import resend

from app import create_app
from app import seguranca


@pytest.fixture()
def client(monkeypatch):
    enviados = []
    monkeypatch.setattr(resend.Emails, "send", lambda payload: enviados.append(payload) or {"id": "x"})
    seguranca._historico.clear()
    from app import form
    form._historico_ips.clear()
    app = create_app()
    app.config["TESTING"] = True
    c = app.test_client()
    c.enviados = enviados
    return c


def test_paginas_principais(client):
    assert client.get("/").status_code == 200
    assert client.get("/orcamento").status_code == 200


def test_404_personalizado(client):
    r = client.get("/nao-existe")
    assert r.status_code == 404 and b"404" in r.data


def test_cabecalhos_de_seguranca(client):
    h = client.get("/").headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors" in h["Content-Security-Policy"]


def test_seo_basico(client):
    html = client.get("/").data.decode()
    assert 'rel="canonical"' in html and 'property="og:image"' in html
    assert "application/ld+json" in html
    assert 'lang="pt-PT"' in html
    assert b"noindex" in client.get("/nao-existe").data


def test_robots_e_sitemap(client):
    assert b"Sitemap:" in client.get("/robots.txt").data
    assert b"<urlset" in client.get("/sitemap.xml").data


def test_three_so_na_home(client):
    assert b"three.r128" in client.get("/").data
    assert b"three.r128" not in client.get("/orcamento").data


def test_static_com_versao_fica_em_cache(client):
    html = client.get("/").data.decode()
    url = re.search(r'(/static/css/style\.css\?v=[0-9a-f]{10})', html).group(1)
    assert "immutable" in client.get(url).headers["Cache-Control"]


def test_honeypot_orcamento_ja_nao_da_500(client):
    r = client.post("/orcamento", data={"contacto_extra": "bot"})
    assert r.status_code == 200


def _csrf(client):
    html = client.get("/orcamento").data.decode()
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_orcamento_sem_csrf_e_rejeitado(client):
    client.get("/orcamento")
    r = client.post("/orcamento", data={"nome": "Ana", "email": "a@b.pt", "consentimento": "1", "descricao": "quero um site"})
    assert r.status_code == 400


def test_orcamento_valido_envia_emails(client):
    token = _csrf(client)
    r = client.post("/orcamento", data={
        "csrf": token, "nome": "Ana", "email": "ana@exemplo.pt", "consentimento": "1",
        "pagina": "1.1", "extras": ["3.1"], "descricao": "Preciso de uma landing page",
    })
    assert r.status_code == 200, r.data[:300]
    assert len(client.enviados) >= 1


def test_contacto_validacoes(client):
    h = {"Origin": "http://localhost", "X-Requested-With": "fetch"}
    assert client.post("/enviar-contacto", data={"nome": "A", "email": "invalido", "mensagem": "olá", "consentimento": "1"}, headers=h).status_code == 400
    assert client.post("/enviar-contacto", data={"nome": "A"}, headers=h).status_code == 400
    r = client.post("/enviar-contacto", data={"nome": "A", "email": "a@b.pt", "mensagem": "olá", "consentimento": "1"},
                    headers={"Origin": "https://site-mau.com", "X-Requested-With": "fetch"})
    assert r.status_code == 403


def test_contacto_ok_e_limite(client):
    h = {"Origin": "http://localhost", "X-Requested-With": "fetch"}
    dados = {"nome": "Ana\nBcc: x", "email": "ana@exemplo.pt", "mensagem": "Olá", "consentimento": "1"}
    for _ in range(5):
        r = client.post("/enviar-contacto", data=dados, headers=h)
        assert r.status_code == 200 and r.get_json()["success"]
    assert client.post("/enviar-contacto", data=dados, headers=h).status_code == 429
    assert "\n" not in client.enviados[0]["subject"]


def test_contacto_honeypot(client):
    r = client.post("/enviar-contacto", data={"website": "spam", "nome": "x", "email": "x@y.pt", "mensagem": "m"}, headers={"X-Requested-With": "fetch"})
    assert r.status_code == 200 and client.enviados == []


def test_contacto_exige_consentimento(client):
    h = {"Origin": "http://localhost", "X-Requested-With": "fetch"}
    r = client.post("/enviar-contacto", data={"nome": "Ana", "email": "ana@exemplo.pt", "mensagem": "Olá"}, headers=h)
    assert r.status_code == 400 and "autorizar" in r.get_json()["error"]
    assert client.enviados == []


def test_formulario_contacto_tem_checkbox(client):
    assert b'name="consentimento"' in client.get("/").data


def test_contacto_sem_js_mostra_popup_em_vez_de_json(client):
    """Formulário enviado de forma normal (sem fetch): redireciona e mostra o popup no servidor."""
    dados = {"nome": "Ana", "email": "ana@exemplo.pt", "mensagem": "Olá", "consentimento": "1"}
    r = client.post("/enviar-contacto", data=dados, headers={"Origin": "http://localhost"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/#contacto")
    pagina = client.get("/").data.decode()
    assert "Mensagem enviada!" in pagina and "data-popup-servidor" in pagina
    assert "data-popup-servidor" not in client.get("/").data.decode()  # só aparece uma vez


def test_contacto_sem_js_erro_mostra_popup(client):
    r = client.post("/enviar-contacto", data={"nome": "Ana", "email": "mau", "mensagem": "x", "consentimento": "1"},
                    headers={"Origin": "http://localhost"}, follow_redirects=True)
    assert r.status_code == 200 and b"email v\xc3\xa1lido" in r.data


def test_versao_estatica_depende_do_conteudo(client):
    from app.seguranca import _versao_do_ficheiro
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"a")
    v1 = _versao_do_ficheiro(f.name)
    open(f.name, "wb").write(b"b")
    assert v1 != _versao_do_ficheiro(f.name)


def test_preload_das_fontes_coincide_com_o_css(client):
    """O href do preload tem de ser o mesmo url() do @font-face (sem ?v=)."""
    html = client.get("/").data.decode()
    css = open("static/css/style.css", encoding="utf-8").read()
    for href in re.findall(r'<link rel="preload" href="([^"]+\.woff2)"', html):
        assert "?" not in href
        assert href.rsplit("/", 1)[-1] in css


def test_paginas_legais(client):
    for caminho, titulo in [("/privacidade", "Política de Privacidade"), ("/termos", "Termos de Serviço")]:
        r = client.get(caminho)
        assert r.status_code == 200 and titulo.encode() in r.data
        assert b'rel="canonical"' in r.data and b"noindex" not in r.data
    assert b"/privacidade" in client.get("/").data and b"/termos" in client.get("/").data  # rodape
    assert b"/privacidade" in client.get("/orcamento").data  # link no checkbox
    sm = client.get("/sitemap.xml").data
    assert b"/privacidade" in sm and b"/termos" in sm


def test_paginas_legais_mostram_nif_so_se_definido(client):
    assert b"NIF:" not in client.get("/privacidade").data
    client.application.config["LEGAL_NIF"] = "123456789"
    assert b"123456789" in client.get("/termos").data
