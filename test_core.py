from types import SimpleNamespace

from core import construir_prompt, debe_alertar, evaluar, generar_informe, limite


def test_limite_diurno_nocturno():
    assert limite("residencial", 10) == 60
    assert limite("residencial", 23) == 50
    assert limite("comercial", 12) == 70


def test_evaluar_estados():
    assert evaluar(65, "residencial", 10)["estado"] == "EXCEDE"
    assert evaluar(57, "residencial", 10)["estado"] == "ALERTA"
    assert evaluar(45, "residencial", 10)["estado"] == "NORMAL"


def _l(db):
    return {"db": db, "ts": "2026-12-05T08:00:00", "nodo": "JM-01", "ubicacion": "X",
            **evaluar(db, "residencial", 10)}


def test_bot_alerta_tres_consecutivas():
    assert debe_alertar([_l(70), _l(71), _l(72)])
    assert not debe_alertar([_l(70), _l(50), _l(72)])


def test_prompt_contiene_datos():
    p = construir_prompt([_l(70), _l(72)], "residencial")
    assert "maximo_db" in p and "72" in p


def test_ia_con_cliente_simulado():
    fake = SimpleNamespace(responses=SimpleNamespace(
        create=lambda **kw: SimpleNamespace(output_text="PRE-INFORME OK")))
    assert generar_informe([_l(70)], "residencial", client=fake) == "PRE-INFORME OK"
