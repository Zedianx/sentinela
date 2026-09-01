"""Testes da memória de pessoas por aparência.

Nenhuma imagem real entra aqui. As "pessoas" são retângulos de cor sólida em
três faixas. Tem a da cabeça e a da camisa e a da calça. É exatamente o que
o descritor mede.
"""
import numpy as np
import pytest

from app.geometria import Retangulo
from app.identidades import PessoaRastreada
from app.pessoas import MemoriaPessoas, assinatura_de, semelhanca

LARG, ALT = 320, 480


def cena(pessoas=()):
    """Quadro cinza com pessoas pintadas. Cada pessoa é `(caixa, camisa, calca)`."""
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
# entrando pela esquerda com 25% do corpo ainda fora do quadro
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

    def fundir_pessoas(self, vencedor, absorvido):
        if vencedor == absorvido or self.sao_distintas(vencedor, absorvido):
            return False
        v, a = self.pessoas[vencedor], self.pessoas.pop(absorvido)
        v["visitas"] += a["visitas"]
        v["criado_em"] = min(v["criado_em"], a["criado_em"])
        v["visto_em"] = max(v["visto_em"], a["visto_em"])
        for par in [d for d in self.distintas if absorvido in d]:
            outro = par[0] if par[1] == absorvido else par[1]
            self.distintas.discard(par)
            if outro != vencedor:
                self.distintas.add((min(vencedor, outro), max(vencedor, outro)))
        return True


@pytest.fixture()
def memoria():
    return MemoriaPessoas(
        ArmazenamentoFake(), intervalo_amostra_s=0.0, amostras_minimas=1
    )


def ver(memoria, frame, pessoas, agora):
    """Um tick de observação. `pessoas` é `[(id, caixa), ...]`."""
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
    """No fundo do quadro a pessoa vira três borrões de cor de parede. Eles
    casariam com qualquer um e é melhor não dizer nada."""
    minuscula = Retangulo(0.5, 0.5, 0.02, 0.03)
    assert assinatura_de(cena([(minuscula, VERMELHA, CALCA)]), minuscula) is None


def test_caixa_cortada_na_borda_nao_gera_assinatura():
    """`assinatura_de` grampeia a caixa contra a borda em silêncio. Alguém
    entrando pela esquerda com 75% do corpo visível produzia um histograma de
    75% do corpo. Ele saía ponderado com os pesos de 100% e o tronco da pessoa
    caía na faixa que devia medir as pernas.

    No log de produção isso apareceu como notas de 0,42 a 0,53. Ficavam logo
    abaixo do limiar de 0,55 e cada uma abriu uma identidade nova. E tem pior.
    A decisão de identidade acontece UMA vez por trilha em amostras>=2. Isso
    dá ~0,5 s depois de entrar em cena e é exatamente o instante em que a
    pessoa ainda está cortada."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    assert assinatura_de(frame, CAIXA_ENTRANDO) is None


def test_caixa_inteira_no_quadro_gera_assinatura():
    """É o contraponto. A recusa não pode ser tão zelosa que ninguém passe."""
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
    """O sistema não sabia contar este caso. A pessoa saiu e voltou depois.
    A trilha é outra e a pessoa é a mesma."""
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
    """Esta é a trava mais importante do módulo. Cor de roupa é sinal fraco e
    duas pessoas de preto correlacionam acima de 0,9. Quem apareceu junto no
    mesmo quadro são duas pessoas com certeza."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA), (CAIXA_DIR, VERMELHA, CALCA)])
    mapa = ver(memoria, frame, [(1, CAIXA_ESQ), (2, CAIXA_DIR)], 0.0)
    assert mapa[1] != mapa[2]
    assert len(memoria.armazenamento.pessoas) == 2


def test_roupa_de_ontem_nao_identifica_ninguem_hoje(memoria):
    """O descritor mede roupa e não pessoa. Passada a validade ele vira ruído."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    a = ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)
    b = ver(memoria, frame, [(2, CAIXA_ESQ)], 48 * 3600.0)
    assert a[1] != b[2]


def test_sem_quadro_nao_inventa_identidade(memoria):
    """Com a câmera caída não há imagem. Sem imagem não há aparência e sem
    aparência não há identidade. Não pode sair um uid do nada."""
    assert ver(memoria, None, [(1, CAIXA_ESQ)], 0.0) == {}


def test_contagem_de_visitas_aparece_na_descricao(memoria):
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    uid = ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)[1]
    assert "1ª vez" in memoria.descrever(uid, 0.0)
    ver(memoria, frame, [(2, CAIXA_ESQ)], 60.0)
    assert "2ª visita" in memoria.descrever(uid, 60.0)


def test_pessoa_desconhecida_e_dita_como_desconhecida(memoria):
    """Sem identidade o painel precisa dizer isso e nunca chutar um número."""
    assert memoria.descrever(None, 0.0) == "Pessoa não identificada"


def test_candidatos_empatados_e_nunca_juntos_sao_fundidos(memoria):
    """O laço medido no log de produção foi esse. #12 nasceu do empate #8/#9
    e #16 do empate #12/#11. #17 veio de #16/#11 e #18 de #16/#17. #20 veio
    de #19/#8. SEIS identidades em 44 segundos e cada uma virou o confusor da
    seguinte. A galeria se envenenava sozinha.

    Quando dois candidatos empatam ACIMA do limiar e nunca foram vistos
    juntos eles não são duas pessoas indistinguíveis. São duas entradas da
    mesma pessoa e uma falha anterior separou as duas. A gente funde as duas
    em vez de criar uma terceira."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    galeria = memoria.armazenamento
    a = ver(memoria, frame, [(1, CAIXA_ESQ)], 0.0)[1]
    galeria.salvar_pessoa_conhecida(galeria.pessoas[a]["assinatura"], 1.0)
    assert len(galeria.pessoas) == 2, "duas entradas praticamente idênticas"

    volta = ver(memoria, frame, [(99, CAIXA_ESQ)], 60.0)

    assert len(galeria.pessoas) == 1, "devia ter fundido, não criado uma terceira"
    assert volta[99] == a, "o menor uid vence"
    assert galeria.pessoas[a]["visitas"] >= 2, "as visitas somam"


def test_candidatos_empatados_que_ja_estiveram_juntos_nao_sao_fundidos(memoria):
    """Este é o erro caro e o motivo de a coexistência ser persistida antes
    disto. Duas pessoas de roupa parecida correlacionam acima de 0,9. Se elas
    apareceram no mesmo quadro são duas. Fundi-las produziria um dossiê
    acusando a pessoa errada."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA), (CAIXA_DIR, VERMELHA, CALCA)])
    mapa = ver(memoria, frame, [(1, CAIXA_ESQ), (2, CAIXA_DIR)], 0.0)
    a, b = sorted(mapa.values())
    assert memoria.armazenamento.sao_distintas(a, b)
    antes = len(memoria.armazenamento.pessoas)

    ver(memoria, frame, [(50, CAIXA_ESQ)], 60.0)

    assert len(memoria.armazenamento.pessoas) >= antes, "nunca funde quem coexistiu"
    assert mapa[1] != mapa[2]


def test_fusao_exige_os_DOIS_candidatos_acima_do_limiar():
    """Fundir um candidato aprovado com um reprovado juntaria uma certeza a
    uma dúvida e produziria uma certeza falsa. A entrada absorvida sumiria do
    banco levando junto as visitas dela.

    O caso é estreito de propósito. As notas medidas (0,810 e 0,741) empatam
    dentro da margem de 0,08 e só a primeira passa do limiar de 0,78. Sem
    essa exigência o sistema fundiria as duas."""
    galeria = ArmazenamentoFake()
    m = MemoriaPessoas(galeria, intervalo_amostra_s=0.0, amostras_minimas=1,
                       limiar=0.78)
    galeria.salvar_pessoa_conhecida(
        assinatura_de(cena([(CAIXA_ESQ, (60, 60, 220), CALCA)]), CAIXA_ESQ).tobytes(),
        0.0)                                                    # casa a 0,810
    galeria.salvar_pessoa_conhecida(
        assinatura_de(cena([(CAIXA_ESQ, (25, 25, 170), CALCA)]), CAIXA_ESQ).tobytes(),
        0.0)                                                    # casa a 0,741

    ver(m, cena([(CAIXA_ESQ, VERMELHA, CALCA)]), [(1, CAIXA_ESQ)], 60.0)

    assert len(galeria.pessoas) == 3, (
        "fundiu um candidato aprovado com um reprovado; devia ter aberto "
        "identidade nova"
    )


def test_limiar_deixa_a_mesma_pessoa_ser_reconhecida():
    """Medido nesta câmera a mesma pessoa fica entre 0,60 e 0,70. Pessoas
    diferentes ficam entre 0,05 e 0,44. O limiar tem que cair no vão e a 0,70
    um reencontro real foi rejeitado por 0,698."""
    m = MemoriaPessoas(ArmazenamentoFake())
    assert 0.45 < m.limiar < 0.60


def test_identidade_nao_e_decidida_na_primeira_amostra():
    """Quem acabou de entrar no quadro aparece cortado, borrado ou de costas.
    Decidir ali inventa uma pessoa falsa na galeria ou casa com a errada. E a
    assinatura errada fica gravada como se fosse a pessoa."""
    m = MemoriaPessoas(ArmazenamentoFake(), intervalo_amostra_s=0.0)
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA)])
    assert ver(m, frame, [(1, CAIXA_ESQ)], 0.0) == {}      # ainda não decide
    assert m.armazenamento.pessoas == {}
    assert ver(m, frame, [(1, CAIXA_ESQ)], 0.2)[1] == 1    # 2ª amostra decide


def test_observar_persiste_quem_apareceu_junto(memoria):
    """`_coexistiram` morre no restart. A fusão da galeria precisa do fato
    DURÁVEL. Sem ele o sistema reiniciado poderia fundir duas pessoas reais
    numa só e produzir um dossiê acusando a pessoa errada."""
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


def test_par_de_pessoas_e_gravado_uma_vez_so(memoria):
    """Gravar o mesmo par a cada tick custa 4,9 ms de commit no SQLite. Dá
    49 ms por segundo a 10 fps e cresce com o quadrado do número de pessoas.
    O fato é imutável. Se as duas apareceram juntas uma vez apareceram juntas."""
    frame = cena([(CAIXA_ESQ, VERMELHA, CALCA), (CAIXA_DIR, AZUL, CALCA)])
    gravacoes = []
    galeria = memoria.armazenamento
    original = galeria.registrar_distintas
    galeria.registrar_distintas = lambda a, b, agora: (
        gravacoes.append((a, b)), original(a, b, agora))[1]

    for t in (0.0, 0.1, 0.2, 0.3, 0.4):
        ver(memoria, frame, [(1, CAIXA_ESQ), (2, CAIXA_DIR)], t)

    assert len(gravacoes) == 1, f"gravou {len(gravacoes)} vezes o mesmo par"
