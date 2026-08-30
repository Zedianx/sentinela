"""Testes do módulo de geometria — a base de todas as decisões de zona."""
import numpy as np

from app.geometria import Retangulo


def test_expandir_respeita_bordas_do_frame():
    r = Retangulo(0.02, 0.02, 0.1, 0.1).expandir(0.05)
    assert r.x == 0.0 and r.y == 0.0  # não sai do frame
    assert abs((r.x + r.w) - 0.17) < 1e-9


def test_sobreposicao_detectada():
    a = Retangulo(0.1, 0.1, 0.2, 0.2)
    b = Retangulo(0.25, 0.25, 0.2, 0.2)  # canto encosta no canto de a
    assert a.sobrepoe(b)


def test_sem_sobreposicao_quando_apenas_encostam():
    a = Retangulo(0.1, 0.1, 0.2, 0.2)
    b = Retangulo(0.3, 0.1, 0.2, 0.2)  # borda exatamente colada → não sobrepõe
    assert not a.sobrepoe(b)


def test_pessoa_distante_nao_sobrepoe():
    zona = Retangulo(0.4, 0.4, 0.2, 0.2)
    pessoa = Retangulo(0.0, 0.0, 0.1, 0.9)  # parede oposta
    assert not zona.sobrepoe(pessoa)


def test_conversao_pixels_ida_e_volta():
    original = Retangulo(0.25, 0.25, 0.5, 0.5)
    x1, y1, x2, y2 = original.em_pixels(1000, 800)
    reconstruido = Retangulo.de_pixels(x1, y1, x2, y2, 1000, 800)
    assert abs(reconstruido.x - original.x) < 0.01
    assert abs(reconstruido.w - original.w) < 0.01


def test_de_pixels_com_numpy_devolve_float_nativo():
    """Caixas do YOLO chegam como numpy.float32 — se vazarem, viram BLOB no
    SQLite e quebram o yaml.safe_dump. de_pixels deve normalizar para float."""
    r = Retangulo.de_pixels(
        np.float32(100.0), np.float32(50.0), np.float32(300.0), np.float32(250.0),
        1000, 800,
    )
    for valor in (r.x, r.y, r.w, r.h):
        assert type(valor) is float


def test_iou_identico_e_disjunto():
    a = Retangulo(0.1, 0.1, 0.2, 0.2)
    assert abs(a.iou(a) - 1.0) < 1e-9
    b = Retangulo(0.5, 0.5, 0.2, 0.2)
    assert a.iou(b) == 0.0


def test_iou_meio_a_meio():
    a = Retangulo(0.0, 0.0, 0.2, 0.2)
    b = Retangulo(0.1, 0.0, 0.2, 0.2)  # metade sobreposta
    # interseção 0.1*0.2 = 0.02; união 0.04+0.04-0.02 = 0.06
    assert abs(a.iou(b) - (0.02 / 0.06)) < 1e-9


def test_centro_e_distancia_centros():
    a = Retangulo(0.0, 0.0, 0.2, 0.2)
    b = Retangulo(0.3, 0.4, 0.2, 0.2)
    assert a.centro() == (0.1, 0.1)
    assert abs(a.distancia_centros(b) - 0.5) < 1e-9  # triângulo 3-4-5


def test_distancia_bordas_zero_quando_sobrepoe():
    a = Retangulo(0.1, 0.1, 0.2, 0.2)
    b = Retangulo(0.2, 0.2, 0.2, 0.2)
    assert a.distancia_bordas(b) == 0.0


def test_distancia_bordas_horizontal_e_diagonal():
    a = Retangulo(0.0, 0.0, 0.2, 0.2)
    lado = Retangulo(0.5, 0.0, 0.2, 0.2)          # 0.3 de folga em x
    assert abs(a.distancia_bordas(lado) - 0.3) < 1e-9
    diag = Retangulo(0.5, 0.6, 0.2, 0.2)          # 0.3 em x, 0.4 em y
    assert abs(a.distancia_bordas(diag) - 0.5) < 1e-9
