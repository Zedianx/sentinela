"""Testes da memória de pessoas por aparência.

Nenhuma imagem real: as "pessoas" são retângulos de cor sólida em três
faixas (cabeça, camisa, calça), que é exatamente o que o descritor mede.
"""
import numpy as np
import pytest

from app.geometria import Retangulo
from app.identidades import PessoaRastreada
from app.pessoas import MemoriaPessoas, assinatura_de, semelhanca

LARG, ALT = 320, 480


def cena(pessoas=()):
    """Quadro cinza com pessoas pintadas. Cada pessoa: (caixa, camisa, calca)."""
    frame = np.full((ALT, LARG, 3), 90, dtype=np.uint8)
    for caixa, camisa, calca in pessoas:
        x1, y1, x2, y2 = caixa.em_pixels(LARG, ALT)
        alt = y2 - y1
        frame[y1:y1 + int(alt * 0.30), x1:x2] = (60, 60, 70)          # cabeça
        frame[y1 + int(alt * 0.30):y1 + int(alt * 0.65), x1:x2] = camisa
        frame[y1 + int(alt * 0.65):y2, x1:x2] = calca
    return frame


VERMELHA = (40, 40, 200)
AZUL = (200, 60, 40)
CALCA = (50, 50, 60)

CAIXA_ESQ = Retangulo(0.10, 0.15, 0.22, 0.70)
CAIXA_DIR = Retangulo(0.65, 0.15, 0.22, 0.70)
# entrando pela esquerda: 25% do corpo ainda fora do quadro
CAIXA_ENTRANDO = Retangulo(-0.055, 0.15, 0.22, 0.70)


class ArmazenamentoFake:
    def __init__(self):
        self.pessoas: dict[int, dict] = {}
        self.distintas: set[tuple[int, int]] = set()
        self._prox = 1

    def salvar_pessoa_conhecida(self, assinatura, agora, thumb_jpg=None):
        uid = self._prox
        self._prox += 1
        self.pessoas[uid] = {
            "id": uid, "criado_em": agora, "visto_em": agora,
            "visitas": 1, "assinatura": assinatura, "thumb": None,
        }
        return uid

    def listar_pessoas_conhecidas(self):
        return list(self.pessoas.values())

    def buscar_pessoa_conhecida(self, uid):
        return self.pessoas.get(int(uid))

    def tocar_pessoa_conhecida(self, uid, assinatura, agora, nova_visita=True):
        r = self.pessoas[int(uid)]
        r["visto_em"] = agora
        r["assinatura"] = assinatura
        r["visitas"] += 1 if nova_visita else 0

    def registrar_distintas(self, uid_a, uid_b, agora):
        self.distintas.add((min(uid_a, uid_b), max(uid_a, uid_b)))

    def sao_distintas(self, uid_a, uid_b):
        return (min(uid_a, uid_b), max(uid_a, uid_b)) in self.distintas


@pytest.fixture()
def memoria():
    return MemoriaPessoas(
        ArmazenamentoFake(), intervalo_amostra_s=0.0, amostras_minimas=1
    )


def ver(memoria, frame, pessoas, agora):
    """Um tick de observação. `pessoas` é [(id, caixa), ...]."""
    return memoria.observar(
        frame, [PessoaRastreada(id=i, caixa=c) for i, c in pessoas], agora
    )


# ------------------------------------------------------------- o descritor
def test_mesma_roupa_tem_assinatura_parecida():
    a = assinatura_de(cena([(CAIXA_ESQ, VERMELHA, CALCA)]), CAIXA_ESQ)
    b = assinatura_de(cena([(CAIXA_DIR, VERMELHA, CALCA)]), CAIXA_DIR)
    assert semelhanca(a, b) > 0.9


def test_roupas_diferentes_se_distinguem():
    a = assinatura_de(cena([(CAIXA_ESQ, VERMELHA, CALCA)]), CAIXA_ESQ)
    b = assinatura_de(cena([(CAIXA_ESQ, AZUL, CALCA)]), CAIXA_ESQ)
    assert semelhanca(a, b) < 0.7


def test_pessoa_minuscula_nao_gera_assinatura():
    """No fundo do quadro a pessoa vira três borrões de cor de parede, que
    casariam com qualquer um. Melhor não dizer nada."""
    minuscula = Retangulo(0.5, 0.5, 0.02, 0.03)
    assert assinatura_de(cena([(minuscula, VERMELHA, CALCA)]), minuscula) is None


def test_caixa_cortada_na_borda_nao_gera_assinatura():
    """`assinatura_de` grampeia a caixa contra a borda em silêncio. Alguém
    entrando pela esquerda com 75% do corpo visível produzia um histograma
    de 75% do corpo, ponderado com os pesos de 100% — o tronco da pessoa
    caía na faixa que devia medir as pernas.

    No log de produção isso apareceu como notas de 0,42 a 0,53, logo abaixo
    do limiar de 0,55, e cada uma abriu uma identidade nova. Pior: a decisão
    de identidade acontece UMA vez por trilha, em amostras>=2 — ou seja
    ~0,5 s depois de entrar em cena, exatamente o instante em que a pessoa
    ainda está cortada."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    assert assinatura_de(frame, CAIXA_ENTRANDO) is None


def test_caixa_inteira_no_quadro_gera_assinatura():
    """O contraponto: a recusa não pode ser tão zelosa que ninguém passe."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    assert assinatura_de(frame, CAIXA_ESQ) is not None


def test_caixa_encostada_na_borda_sem_ultrapassar_e_aceita():
    """Alguém parado colado na parede toca a borda sem estar cortado. Recusar
    esse caso deixaria de identificar quem fica no canto do quadro."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    colada = Retangulo(0.0, 0.15, 0.22, 0.70)
    assert assinatura_de(frame, colada) is not None


def test_assinatura_ausente_nunca_casa():
    assert semelhanca(None, None) == 0.0
    assert semelhanca(assinatura_de(cena([(CAIXA_ESQ, AZUL, CALCA)]), CAIXA_ESQ), None) == 0.0


# ------------------------------------------------------------- a identidade
def test_pessoa_nova_entra_na_galeria(memoria):
    mapa = ver(memoria, cena([(CAIXA_ESQ, VERMELHA, CALCA)]), [(1, CAIXA_ESQ)], 0.0)
    assert mapa[1] == 1
    assert len(memoria.armazenamento.pessoas) == 1


def test_mesma_pessoa_volta_com_o_mesmo_uid(memoria):
    """O caso que o sistema não sabia contar: saiu e voltou depois. A trilha
    é outra, a pessoa é a mesma."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    primeiro = ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)
    volta = ver(memoria, frame, [(77, CAIXA_ESQ)], 60.0)   # trilha nova
    assert volta[77] == primeiro[1]
    assert len(memoria.armazenamento.pessoas) == 1


def test_pessoa_de_outra_roupa_e_outra_pessoa(memoria):
    a = ver(memoria, cena([(CAIXA_ESQ, VERMELHA, CALCA)]), [(1, CAIXA_ESQ)], 0.0)
    b = ver(memoria, cena([(CAIXA_ESQ, AZUL, CALCA)]), [(2, CAIXA_ESQ)], 60.0)
    assert a[1] != b[2]


def test_duas_pessoas_juntas_nunca_viram_a_mesma(memoria):
    """A trava mais importante do módulo: cor de roupa é sinal fraco e duas
    pessoas de preto correlacionam acima de 0,9. Quem apareceu junto no
    mesmo quadro são, com certeza, duas pessoas."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA), (CAIXA_DIR, VERMELHA, CALCA)])
    mapa = ver(memoria, frame, [(1, CAIXA_ESQ), (2, CAIXA_DIR)], 0.0)
    assert mapa[1] != mapa[2]
    assert len(memoria.armazenamento.pessoas) == 2


def test_roupa_de_ontem_nao_identifica_ninguem_hoje(memoria):
    """O descritor mede roupa, não pessoa. Passada a validade ele é ruído."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    a = ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)
    b = ver(memoria, frame, [(2, CAIXA_ESQ)], 48 * 3600.0)
    assert a[1] != b[2]


def test_sem_quadro_nao_inventa_identidade(memoria):
    """Câmera caída: sem imagem não há aparência, e sem aparência não há
    identidade — não pode sair um uid do nada."""
    assert ver(memoria, None, [(1, CAIXA_ESQ)], 0.0) == {}


def test_contagem_de_visitas_aparece_na_descricao(memoria):
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    uid = ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)[1]
    assert "1ª vez" in memoria.descrever(uid, 0.0)
    ver(memoria, frame, [(2, CAIXA_ESQ)], 60.0)
    assert "2ª visita" in memoria.descrever(uid, 60.0)


def test_pessoa_desconhecida_e_dita_como_desconhecida(memoria):
    """Sem identidade, o painel precisa dizer isso — nunca chutar um número."""
    assert memoria.descrever(None, 0.0) == "Pessoa não identificada"


def test_candidatos_empatados_nao_viram_chute(memoria):
    """Atribuir o furto à pessoa errada ('Pessoa #3 · 5ª visita' sendo um
    estranho) é pior que abrir uma identidade nova. Na dúvida, identidade
    nova — a mesma regra que o rastreador de objetos usa."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)
    # duas entradas praticamente idênticas na galeria: ninguém pode dizer qual
    galeria = memoria.armazenamento
    galeria.salvar_pessoa_conhecida(galeria.pessoas[1]["assinatura"], 0.0)
    antes = len(galeria.pessoas)

    volta = ver(memoria, frame, [(99, CAIXA_ESQ)], 60.0)
    assert len(galeria.pessoas) == antes + 1        # abriu uma nova
    assert volta[99] not in (1, 2)                  # não chutou nenhuma das duas


def test_limiar_deixa_a_mesma_pessoa_ser_reconhecida():
    """Medido nesta câmera: mesma pessoa fica entre 0,60 e 0,70, pessoas
    diferentes entre 0,05 e 0,44. O limiar tem que cair no vão, e a 0,70 um
    reencontro real foi rejeitado por 0,698."""
    m = MemoriaPessoas(ArmazenamentoFake())
    assert 0.45 < m.limiar < 0.60


def test_identidade_nao_e_decidida_na_primeira_amostra():
    """Quem acabou de entrar no quadro aparece cortado, borrado ou de costas.
    Decidir ali ou inventa uma pessoa falsa na galeria ou casa com a errada
    — e a assinatura errada fica gravada como se fosse a pessoa."""
    m = MemoriaPessoas(ArmazenamentoFake(), intervalo_amostra_s=0.0)
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    assert ver(m, frame, [(1, CAIXA_ESQ)], 0.0) == {}      # ainda não decide
    assert m.armazenamento.pessoas == {}
    assert ver(m, frame, [(1, CAIXA_ESQ)], 0.2)[1] == 1    # 2ª amostra decide


def test_observar_persiste_quem_apareceu_junto(memoria):
    """`_coexistiram` morre no restart. A fusão da galeria precisa do fato
    DURÁVEL: sem ele, depois de reiniciar o sistema poderia fundir duas
    pessoas reais numa só e produzir um dossiê acusando a pessoa errada."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA), (CAIXA_DIR, AZUL, CALCA)])
    mapa = ver(memoria, frame, [(1, CAIXA_ESQ), (2, CAIXA_DIR)], 0.0)
    a, b = sorted(mapa.values())
    assert memoria.armazenamento.sao_distintas(a, b) is True


def test_pessoa_sozinha_nao_gera_par(memoria):
    """Um par exige duas pessoas. Gravar algo com uma só encheria a tabela
    de lixo e travaria fusões legítimas."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)
    assert memoria.armazenamento.distintas == set()
