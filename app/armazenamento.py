"""Armazenamento de tudo que o sistema precisa lembrar.

Fica num SQLite local de arquivo único e sem configuração nenhuma. As
fotos moram em disco e o banco guarda só o nome do arquivo. Um JPEG
dentro do banco faria o arquivo inchar e a consulta ficar lenta.

Várias partes do sistema gravam ao mesmo tempo. A thread de análise e o
painel batem aqui juntos e cada escrita passa por um lock deste objeto.

São sete tabelas e cada uma responde uma pergunta.

- `eventos` guarda o que o guardião emitiu com hora e foto.
- `aproximacoes` guarda quem chegou perto e por quanto tempo.
- `estados_objeto` guarda a linha do tempo que alimenta o painel.
- `furtos` guarda o dossiê inteiro com as fotos e os suspeitos.
- `objetos_conhecidos` guarda o nome que o usuário deu ao objeto.
- `pessoas_conhecidas` é a galeria de roupas da MemoriaPessoas.
- `pessoas_distintas` diz quem nunca pode ser fundido com quem.

O expurgo apaga histórico velho e poupa furto e memória de objeto. Um é
evidência e o outro é conhecimento. Nenhum dos dois é histórico.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import struct
import threading
import time
from pathlib import Path
from uuid import uuid4

from .guardiao import Evento

log = logging.getLogger(__name__)


def _como_float(valor) -> float:
    """Repara valores numéricos que tenham sido gravados como BLOB.

    Versões antigas deixavam um numpy.float32 vazar para o INSERT. O SQLite
    guardava os 4 bytes crus em vez do número.
    """
    if isinstance(valor, (bytes, bytearray)) and len(valor) == 4:
        return struct.unpack("<f", valor)[0]
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


class Armazenamento:
    """O banco e a pasta de fotos por trás de todo o histórico.

    Um SQLite de arquivo único e todo o DDL vive no `__init__`. Toda
    escrita passa pelo `_lock` deste objeto. A thread de análise e as do
    painel gravam juntas.

    Tabela nova entra ali mesmo com `CREATE TABLE IF NOT EXISTS` e nada
    mais. Coluna nova em tabela que já existe vai pelo `_migrar_coluna`.
    Essa é a única migração daqui e não há número de versão de esquema.
    """

    def __init__(self, caminho_db: Path, pasta_snapshots: Path) -> None:
        """Abre o banco e garante tabela e índice antes de qualquer escrita.

        Roda a cada arranque de propósito. Todo comando aqui é idempotente e
        o banco de quem já usava o sistema continua abrindo do mesmo jeito.
        """
        self.pasta_snapshots = pasta_snapshots
        self.pasta_snapshots.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(caminho_db, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS eventos (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                ts        REAL NOT NULL,
                tipo      TEXT NOT NULL,
                mensagem  TEXT NOT NULL,
                snapshot  TEXT
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS aproximacoes (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                pessoa_id    INTEGER NOT NULL,
                ts_entrada   REAL NOT NULL,
                ts_saida     REAL,
                zona_maxima  TEXT NOT NULL,
                dist_minima  REAL NOT NULL,
                snapshot     TEXT
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS estados_objeto (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                estado     TEXT NOT NULL,
                rotulo     TEXT,
                ts_inicio  REAL NOT NULL,
                ts_fim     REAL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS furtos (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                ts          REAL NOT NULL,
                rotulo      TEXT,
                foto_antes  TEXT,
                foto_momento TEXT,
                suspeitos   TEXT,
                dispensado  INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS objetos_conhecidos (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                nome       TEXT NOT NULL,
                criado_em  REAL NOT NULL,
                visto_em   REAL NOT NULL,
                ncc        BLOB NOT NULL,
                hist       BLOB NOT NULL,
                thumb      TEXT
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pessoas_conhecidas (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                criado_em   REAL NOT NULL,
                visto_em    REAL NOT NULL,
                visitas     INTEGER NOT NULL DEFAULT 1,
                assinatura  BLOB NOT NULL,
                thumb       TEXT
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pessoas_distintas (
                uid_a    INTEGER NOT NULL,
                uid_b    INTEGER NOT NULL,
                visto_em REAL NOT NULL,
                PRIMARY KEY (uid_a, uid_b)
            )
            """
        )
        # Coluna aditiva. Banco criado antes da memória de pessoas segue
        # abrindo e só fica com pessoa_uid nulo nos registros antigos.
        self._migrar_coluna("aproximacoes", "pessoa_uid", "INTEGER")
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_aprox_ts ON aproximacoes(ts_entrada)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_estados_ts ON estados_objeto(ts_inicio)"
        )
        # o UPDATE de "fechar o estado vigente" roda a cada transição. Sem o
        # índice parcial ele varre a tabela inteira segurando o lock do banco.
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_estados_abertos "
            "ON estados_objeto(ts_fim) WHERE ts_fim IS NULL"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_estados_tipo "
            "ON estados_objeto(estado, ts_inicio)"
        )
        self._conn.commit()

    def _migrar_coluna(self, tabela: str, coluna: str, tipo: str) -> None:
        """Acrescenta uma coluna se ela ainda não existir.

        A migração é aditiva e idempotente. O banco de quem já usava o
        sistema continua abrindo e nada é apagado. Um `ALTER TABLE` direto
        estouraria na segunda execução.
        """
        existentes = {
            linha[1]
            for linha in self._conn.execute(f"PRAGMA table_info({tabela})").fetchall()
        }
        if coluna not in existentes:
            self._conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
            log.info("Banco migrado: %s.%s adicionada", tabela, coluna)

    def gravar_snapshot(self, foto_jpg: bytes, etiqueta: str, ts: float) -> str:
        """Grava um JPEG na pasta de snapshots e devolve o nome do arquivo.

        O sufixo aleatório evita colisão. Dois suspeitos registrados no mesmo
        tick tinham o mesmo timestamp e o segundo sobrescrevia a foto do
        primeiro. A evidência do furto se perdia ali.
        """
        nome = f"{int(ts * 1000)}_{etiqueta}_{uuid4().hex[:6]}.jpg"
        (self.pasta_snapshots / nome).write_bytes(foto_jpg)
        return nome

    def salvar(self, evento: Evento, foto_jpg: bytes | None = None) -> None:
        """Grava um evento do guardião junto com a foto do instante."""
        nome_arquivo: str | None = None
        if foto_jpg:
            nome_arquivo = self.gravar_snapshot(foto_jpg, evento.tipo, evento.timestamp)
        with self._lock:
            self._conn.execute(
                "INSERT INTO eventos (ts, tipo, mensagem, snapshot) VALUES (?, ?, ?, ?)",
                (evento.timestamp, evento.tipo, evento.mensagem, nome_arquivo),
            )
            self._conn.commit()

    # ------------------------------------------------------- aproximações
    def salvar_aproximacao(
        self,
        pessoa_id: int,
        ts_entrada: float,
        ts_saida: float,
        zona_maxima: str,
        dist_minima: float,
        foto_jpg: bytes | None = None,
        pessoa_uid: int | None = None,
    ) -> None:
        """Grava uma aproximação já encerrada e a foto do suspeito.

        Vêm dois números de pessoa e eles não querem dizer a mesma coisa.
        O `pessoa_id` é a trilha daquela cena e morre com ela. O
        `pessoa_uid` é a identidade durável e é o que o dossiê cita.
        """
        nome_arquivo: str | None = None
        if foto_jpg:
            nome_arquivo = self.gravar_snapshot(foto_jpg, "aproximacao", ts_entrada)
        with self._lock:
            self._conn.execute(
                "INSERT INTO aproximacoes "
                "(pessoa_id, pessoa_uid, ts_entrada, ts_saida, zona_maxima, "
                " dist_minima, snapshot) VALUES (?, ?, ?, ?, ?, ?, ?)",
                # float() nativo porque numpy.float32 aqui viraria BLOB no SQLite.
                (int(pessoa_id),
                 int(pessoa_uid) if pessoa_uid is not None else None,
                 float(ts_entrada), float(ts_saida),
                 zona_maxima, float(dist_minima), nome_arquivo),
            )
            self._conn.commit()

    def listar_aproximacoes(self, limite: int = 50) -> list[dict]:
        """As aproximações mais recentes já prontas para o painel.

        A hora e a duração saem formatadas daqui. O painel só desenha e
        nenhuma conta de tempo fica espalhada pelo front.
        """
        with self._lock:
            linhas = self._conn.execute(
                "SELECT id, pessoa_id, ts_entrada, ts_saida, zona_maxima, "
                "dist_minima, snapshot, pessoa_uid FROM aproximacoes "
                "ORDER BY ts_entrada DESC LIMIT ?",
                (limite,),
            ).fetchall()
        return [
            {
                "id": i,
                "pessoa_id": pid,
                # é o que identifica a PESSOA. O pessoa_id é só a trilha
                # daquele momento e não sobrevive a um restart.
                "pessoa_uid": uid,
                "ts_entrada": entrada,
                "ts_saida": saida,
                "hora_entrada": time.strftime("%H:%M:%S", time.localtime(entrada)),
                "hora_saida": (
                    time.strftime("%H:%M:%S", time.localtime(saida)) if saida else None
                ),
                "duracao_s": round(saida - entrada, 1) if saida else None,
                "zona_maxima": zona,
                "dist_minima": round(_como_float(dist), 3),
                "snapshot": snap,
            }
            for i, pid, entrada, saida, zona, dist, snap, uid in linhas
        ]

    # ---------------------------------------------------- estados do objeto
    def registrar_estado(self, estado: str, rotulo: str | None, agora: float) -> None:
        """Fecha o estado vigente e abre o novo com ts_fim NULL.

        Só existe uma linha aberta por vez. Ela sustenta o "seguro há" do
        painel e o fechamento da transição seguinte.
        """
        with self._lock:
            self._conn.execute(
                "UPDATE estados_objeto SET ts_fim = ? WHERE ts_fim IS NULL", (agora,)
            )
            self._conn.execute(
                "INSERT INTO estados_objeto (estado, rotulo, ts_inicio) VALUES (?, ?, ?)",
                (estado, rotulo, agora),
            )
            self._conn.commit()

    def resumo(self, desde_ts: float, agora: float) -> dict:
        """Agregados da janela `[desde_ts, agora]` para o painel.

        Cada trecho de estado é recortado na janela antes de somar. Um
        estado que começou antes dela não pode contar por inteiro aqui.
        """
        with self._lock:
            ultima_violacao = self._conn.execute(
                "SELECT MAX(ts_fim) FROM estados_objeto WHERE estado = 'VIOLADO'"
            ).fetchone()[0]
            primeiro_estado = self._conn.execute(
                "SELECT MIN(ts_inicio) FROM estados_objeto"
            ).fetchone()[0]
            saidas = self._conn.execute(
                "SELECT COUNT(*) FROM estados_objeto "
                "WHERE estado = 'VIOLADO' AND ts_inicio >= ?",
                (desde_ts,),
            ).fetchone()[0]
            retornos = self._conn.execute(
                "SELECT COUNT(*) FROM estados_objeto "
                "WHERE estado = 'VIOLADO' AND ts_inicio >= ? AND ts_fim IS NOT NULL",
                (desde_ts,),
            ).fetchone()[0]
            movimentos = self._conn.execute(
                "SELECT COUNT(*) FROM estados_objeto "
                "WHERE estado = 'MOVENDO' AND ts_inicio >= ?",
                (desde_ts,),
            ).fetchone()[0]
            estados = self._conn.execute(
                "SELECT estado, ts_inicio, ts_fim FROM estados_objeto "
                "WHERE COALESCE(ts_fim, ?) > ?",
                (agora, desde_ts),
            ).fetchall()
            n_aprox, duracao_media = self._conn.execute(
                "SELECT COUNT(*), AVG(COALESCE(ts_saida, ts_entrada) - ts_entrada) "
                "FROM aproximacoes WHERE ts_entrada >= ?",
                (desde_ts,),
            ).fetchone()

        total = inseguro = 0.0
        for estado, inicio, fim in estados:
            ini = max(inicio, desde_ts)
            fim = min(fim if fim is not None else agora, agora)
            if fim <= ini:
                continue
            total += fim - ini
            if estado in ("VIOLADO", "PROCURANDO"):
                inseguro += fim - ini

        seguro_desde = ultima_violacao if ultima_violacao is not None else primeiro_estado
        return {
            "seguro_desde": seguro_desde,
            "tempo_seguro_pct": round(100.0 * (1.0 - inseguro / total), 1) if total else 100.0,
            "saidas": saidas,
            "retornos": retornos,
            "movimentos": movimentos,
            "aproximacoes": n_aprox,
            "duracao_media_aprox_s": round(duracao_media, 1) if duracao_media else 0.0,
        }

    # -------------------------------------------------------------- furtos
    def salvar_furto(
        self,
        ts: float,
        rotulo: str,
        foto_antes: bytes | None,
        foto_momento: bytes | None,
        suspeitos: list[dict],
    ) -> int:
        """Registra o dossiê de um furto e devolve o id dele.

        As duas fotos viram arquivo em disco e a lista de suspeitos vira
        JSON. O dossiê continua legível mesmo com a galeria já expurgada.
        """
        nomes = [
            self.gravar_snapshot(foto, f"furto_{etiqueta}", ts) if foto else None
            for etiqueta, foto in (("antes", foto_antes), ("momento", foto_momento))
        ]
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO furtos (ts, rotulo, foto_antes, foto_momento, suspeitos) "
                "VALUES (?, ?, ?, ?, ?)",
                (float(ts), rotulo, nomes[0], nomes[1], json.dumps(suspeitos)),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def furto_em_aberto(self) -> dict | None:
        """O furto mais recente ainda não dispensado pelo usuário."""
        with self._lock:
            linha = self._conn.execute(
                "SELECT id, ts, rotulo, foto_antes, foto_momento, suspeitos FROM furtos "
                "WHERE dispensado = 0 ORDER BY ts DESC LIMIT 1"
            ).fetchone()
        if linha is None:
            return None
        i, ts, rotulo, antes, momento, suspeitos = linha
        return {
            "id": i,
            "ts": ts,
            "hora": time.strftime("%H:%M:%S", time.localtime(ts)),
            "data": time.strftime("%d/%m/%Y", time.localtime(ts)),
            "rotulo": rotulo,
            "foto_antes": antes,
            "foto_momento": momento,
            "suspeitos": json.loads(suspeitos or "[]"),
        }

    def dispensar_furtos(self) -> None:
        """Marca todo furto em aberto como já visto pelo usuário."""
        with self._lock:
            self._conn.execute("UPDATE furtos SET dispensado = 1 WHERE dispensado = 0")
            self._conn.commit()

    # ------------------------------- quem nunca pode ser a mesma pessoa
    # A galeria funde duas entradas quando conclui que são a mesma pessoa
    # separada por uma falha anterior. Essa conclusão só é segura com um
    # registro DURÁVEL de quem apareceu junto com quem. Duas pessoas
    # visíveis no mesmo quadro são duas pessoas por mais parecida que seja
    # a roupa. Duas de preto correlacionam acima de 0,9. Em memória esse
    # registro morria no restart e a fusão passaria a poder acusar a pessoa
    # errada. Esse é o erro mais caro que este sistema comete.

    @staticmethod
    def _par(a: int, b: int) -> tuple[int, int]:
        """Ordena o par para a chave primária deduplicar sozinha."""
        return (int(min(a, b)), int(max(a, b)))

    def registrar_distintas(self, uid_a: int, uid_b: int, agora: float) -> None:
        """Marca que estes dois uids nunca podem ser fundidos."""
        if uid_a == uid_b:
            return
        a, b = self._par(uid_a, uid_b)
        with self._lock:
            self._conn.execute(
                "INSERT INTO pessoas_distintas (uid_a, uid_b, visto_em) "
                "VALUES (?, ?, ?) ON CONFLICT(uid_a, uid_b) "
                "DO UPDATE SET visto_em = excluded.visto_em",
                (a, b, float(agora)),
            )
            self._conn.commit()

    def sao_distintas(self, uid_a: int, uid_b: int) -> bool:
        """True se estes dois uids já apareceram juntos em cena."""
        a, b = self._par(uid_a, uid_b)
        with self._lock:
            linha = self._conn.execute(
                "SELECT 1 FROM pessoas_distintas WHERE uid_a = ? AND uid_b = ?",
                (a, b),
            ).fetchone()
        return linha is not None

    def contar_distintas(self) -> int:
        """Quantos pares de pessoas distintas o banco já conhece."""
        with self._lock:
            return int(
                self._conn.execute("SELECT COUNT(*) FROM pessoas_distintas").fetchone()[0]
            )

    def fundir_pessoas(self, vencedor: int, absorvido: int) -> bool:
        """Junta duas entradas da galeria que são a mesma pessoa.

        Existe porque a política de ambiguidade envenenava a galeria. Quando
        dois candidatos empatavam o sistema abria uma identidade NOVA. Ela
        virava o confusor da decisão seguinte. Seis identidades nasceram
        assim em 44 s e cada uma era filha do empate anterior.

        Devolve False e não toca em nada se o par já foi visto junto em
        cena. É a última linha de defesa. Mesmo que a política chame errado
        o banco não funde duas pessoas reais.
        """
        vencedor, absorvido = int(vencedor), int(absorvido)
        if vencedor == absorvido:
            return False
        if self.sao_distintas(vencedor, absorvido):
            log.warning(
                "Fusão recusada: #%d e #%d já apareceram juntos em cena",
                vencedor, absorvido,
            )
            return False

        with self._lock:
            linhas = self._conn.execute(
                "SELECT id, criado_em, visto_em, visitas FROM pessoas_conhecidas "
                "WHERE id IN (?, ?)", (vencedor, absorvido),
            ).fetchall()
            if len(linhas) != 2:
                return False
            por_id = {linha[0]: linha for linha in linhas}
            _, criado_v, visto_v, visitas_v = por_id[vencedor]
            _, criado_a, visto_a, visitas_a = por_id[absorvido]

            self._conn.execute(
                "UPDATE pessoas_conhecidas SET visitas = ?, criado_em = ?, "
                "visto_em = ? WHERE id = ?",
                (int(visitas_v) + int(visitas_a), min(criado_v, criado_a),
                 max(visto_v, visto_a), vencedor),
            )
            # Herda os pares do absorvido. Se #7 nunca podia ser #3 e #5
            # absorveu #7, então #5 não pode ser #3. Sem isto a fusão abriria
            # caminho para o erro caro pela porta dos fundos.
            herdados = self._conn.execute(
                "SELECT uid_a, uid_b, visto_em FROM pessoas_distintas "
                "WHERE uid_a = ? OR uid_b = ?", (absorvido, absorvido),
            ).fetchall()
            for ua, ub, quando in herdados:
                outro = ub if ua == absorvido else ua
                if outro == vencedor:
                    continue
                a, b = self._par(vencedor, outro)
                self._conn.execute(
                    "INSERT INTO pessoas_distintas (uid_a, uid_b, visto_em) "
                    "VALUES (?, ?, ?) ON CONFLICT(uid_a, uid_b) DO NOTHING",
                    (a, b, quando),
                )
            self._conn.execute(
                "DELETE FROM pessoas_distintas WHERE uid_a = ? OR uid_b = ?",
                (absorvido, absorvido),
            )
            # O dossiê usa `pessoa_uid` para dizer "a mesma pessoa de antes".
            # Deixar registro órfão faria o painel mostrar "não
            # identificada" para quem está identificado.
            self._conn.execute(
                "UPDATE aproximacoes SET pessoa_uid = ? WHERE pessoa_uid = ?",
                (vencedor, absorvido),
            )
            self._conn.execute(
                "DELETE FROM pessoas_conhecidas WHERE id = ?", (absorvido,)
            )
            self._conn.commit()

        log.info(
            "Identidades fundidas: #%d absorveu #%d (%d visitas no total)",
            vencedor, absorvido, int(visitas_v) + int(visitas_a),
        )
        return True

    # ------------------------------------ pessoas reconhecidas pela aparência
    def salvar_pessoa_conhecida(
        self, assinatura: bytes, agora: float, thumb_jpg: bytes | None = None
    ) -> int:
        """Abre uma pessoa nova na galeria e devolve o uid dela."""
        nome_thumb = (
            self.gravar_snapshot(thumb_jpg, "pessoa", agora) if thumb_jpg else None
        )
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO pessoas_conhecidas "
                "(criado_em, visto_em, visitas, assinatura, thumb) "
                "VALUES (?, ?, 1, ?, ?)",
                (float(agora), float(agora), assinatura, nome_thumb),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def listar_pessoas_conhecidas(self) -> list[dict]:
        """A galeria inteira da vista há menos tempo para a mais antiga."""
        with self._lock:
            linhas = self._conn.execute(
                "SELECT id, criado_em, visto_em, visitas, assinatura, thumb "
                "FROM pessoas_conhecidas ORDER BY visto_em DESC"
            ).fetchall()
        return [
            {
                "id": i, "criado_em": criado, "visto_em": visto,
                "visitas": visitas, "assinatura": assinatura, "thumb": thumb,
            }
            for i, criado, visto, visitas, assinatura, thumb in linhas
        ]

    def buscar_pessoa_conhecida(self, uid: int) -> dict | None:
        """Uma pessoa da galeria pelo uid. None se ela não existe mais."""
        with self._lock:
            linha = self._conn.execute(
                "SELECT id, criado_em, visto_em, visitas, assinatura, thumb "
                "FROM pessoas_conhecidas WHERE id = ?", (int(uid),)
            ).fetchone()
        if linha is None:
            return None
        i, criado, visto, visitas, assinatura, thumb = linha
        return {
            "id": i, "criado_em": criado, "visto_em": visto,
            "visitas": visitas, "assinatura": assinatura, "thumb": thumb,
        }

    def tocar_pessoa_conhecida(
        self, uid: int, assinatura: bytes, agora: float, nova_visita: bool = True
    ) -> None:
        """Atualiza a aparência e conta a visita.

        A assinatura é reescrita porque a luz muda ao longo do dia. O
        contador de visitas é o que o painel mostra como "4ª visita".
        """
        with self._lock:
            self._conn.execute(
                "UPDATE pessoas_conhecidas SET visto_em = ?, assinatura = ?, "
                "visitas = visitas + ? WHERE id = ?",
                (float(agora), assinatura, 1 if nova_visita else 0, int(uid)),
            )
            self._conn.commit()

    # -------------------------------------------- objetos que o usuário nomeou
    def salvar_objeto_conhecido(
        self, nome: str, ncc: bytes, hist: bytes, thumb_jpg: bytes | None, agora: float
    ) -> int:
        """Guarda o nome e a assinatura visual de um objeto novo.

        Vão as duas metades da assinatura. O `ncc` compara a forma e o
        `hist` compara a cor. Uma sozinha confunde objeto de mesmo formato.
        """
        nome_thumb = (
            self.gravar_snapshot(thumb_jpg, "objeto", agora) if thumb_jpg else None
        )
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO objetos_conhecidos (nome, criado_em, visto_em, ncc, hist, thumb) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (nome.strip(), float(agora), float(agora), ncc, hist, nome_thumb),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def listar_objetos_conhecidos(self) -> list[dict]:
        """Todo objeto memorizado do mais recente para o mais velho."""
        with self._lock:
            linhas = self._conn.execute(
                "SELECT id, nome, criado_em, visto_em, ncc, hist, thumb "
                "FROM objetos_conhecidos ORDER BY visto_em DESC"
            ).fetchall()
        return [
            {
                "id": i,
                "nome": nome,
                "criado_em": criado,
                "visto_em": visto,
                "ncc": ncc,
                "hist": hist,
                "thumb": thumb,
            }
            for i, nome, criado, visto, ncc, hist, thumb in linhas
        ]

    def tocar_objeto_conhecido(self, id_objeto: int, agora: float) -> None:
        """Marca que este objeto foi reconhecido agora."""
        with self._lock:
            self._conn.execute(
                "UPDATE objetos_conhecidos SET visto_em = ? WHERE id = ?",
                (float(agora), int(id_objeto)),
            )
            self._conn.commit()

    def esquecer_objeto(self, id_objeto: int) -> None:
        """Apaga um objeto memorizado junto com a miniatura dele."""
        with self._lock:
            linha = self._conn.execute(
                "SELECT thumb FROM objetos_conhecidos WHERE id = ?", (int(id_objeto),)
            ).fetchone()
            self._conn.execute(
                "DELETE FROM objetos_conhecidos WHERE id = ?", (int(id_objeto),)
            )
            self._conn.commit()
        if linha and linha[0]:  # a miniatura vai junto e não fica órfã no disco.
            try:
                (self.pasta_snapshots / linha[0]).unlink(missing_ok=True)
            except OSError as exc:
                log.warning("Não consegui apagar a miniatura %s: %s", linha[0], exc)

    # ------------------------------------------------------------- expurgo
    def expurgar(self, dias: float = 7.0, agora: float | None = None) -> dict:
        """Remove histórico com mais de `dias` e os snapshots que ficaram órfãos.

        Sem isto o disco cresce 2–4 MB/min em cena movimentada e acaba
        enchendo. Disco cheio derruba a análise. O furto e a memória de
        objetos ficam. Um é evidência e o outro é conhecimento.
        """
        agora = time.time() if agora is None else agora
        corte = agora - dias * 86400.0
        with self._lock:
            contagem = {
                "eventos": self._conn.execute(
                    "DELETE FROM eventos WHERE ts < ?", (corte,)
                ).rowcount,
                "aproximacoes": self._conn.execute(
                    "DELETE FROM aproximacoes WHERE ts_entrada < ?", (corte,)
                ).rowcount,
                # o estado VIGENTE (ts_fim NULL) fica mesmo que seja antigo.
                # É ele que sustenta o "seguro há" e a próxima transição.
                "estados_objeto": self._conn.execute(
                    "DELETE FROM estados_objeto WHERE ts_inicio < ? AND ts_fim IS NOT NULL",
                    (corte,),
                ).rowcount,
                # Descritor de roupa envelhece rápido. A pessoa troca de
                # camisa e a assinatura de ontem não identifica mais
                # ninguém. Ela só ocupa espaço e aumenta a chance de casar
                # por acaso. Guardar isso para sempre também seria vigiar
                # mais do que o sistema precisa para cumprir o que promete.
                "pessoas_conhecidas": self._conn.execute(
                    "DELETE FROM pessoas_conhecidas WHERE visto_em < ?", (corte,)
                ).rowcount,
                # Um par de "nunca são a mesma pessoa" que sobrevivesse à
                # galeria impediria para sempre uma fusão legítima entre
                # uids reciclados.
                "pessoas_distintas": self._conn.execute(
                    "DELETE FROM pessoas_distintas WHERE visto_em < ?", (corte,)
                ).rowcount,
            }
            self._conn.commit()
            referenciados = self._snapshots_referenciados()

        removidos = 0
        for arquivo in self.pasta_snapshots.glob("*.jpg"):
            if arquivo.name in referenciados:
                continue
            try:
                if arquivo.stat().st_mtime < corte:
                    arquivo.unlink()
                    removidos += 1
            except OSError:
                pass
        if removidos or any(contagem.values()):
            log.info("Expurgo (%s dias): %s, %d snapshots", dias, contagem, removidos)
        return {**contagem, "snapshots": removidos}

    def _snapshots_referenciados(self) -> set[str]:
        """Arquivos que ainda têm dono em alguma tabela.

        Chamar sempre sob o lock. Os suspeitos do dossiê moram dentro de
        um JSON e por isso entram numa varredura separada.
        """
        nomes: set[str] = set()
        for sql in (
            "SELECT snapshot FROM eventos WHERE snapshot IS NOT NULL",
            "SELECT snapshot FROM aproximacoes WHERE snapshot IS NOT NULL",
            "SELECT thumb FROM objetos_conhecidos WHERE thumb IS NOT NULL",
            "SELECT thumb FROM pessoas_conhecidas WHERE thumb IS NOT NULL",
            "SELECT foto_antes FROM furtos WHERE foto_antes IS NOT NULL",
            "SELECT foto_momento FROM furtos WHERE foto_momento IS NOT NULL",
        ):
            nomes.update(linha[0] for linha in self._conn.execute(sql).fetchall())
        for (suspeitos,) in self._conn.execute("SELECT suspeitos FROM furtos").fetchall():
            for s in json.loads(suspeitos or "[]"):
                if s.get("snapshot"):
                    nomes.add(s["snapshot"])
        return nomes

    # ------------------------------------------------------------- limpeza
    def limpar_historico(self) -> dict:
        """Apaga evento, aproximação, estado e furto com os snapshots deles.

        As miniaturas dos objetos memorizados ficam. Elas são a memória do
        usuário e não são histórico. Apagá-las deixaria o painel com imagem
        quebrada.
        """
        with self._lock:
            contagem = {
                tabela: self._conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
                for tabela in ("eventos", "aproximacoes", "estados_objeto", "furtos")
            }
            for tabela in ("eventos", "aproximacoes", "estados_objeto", "furtos"):
                self._conn.execute(f"DELETE FROM {tabela}")
            self._conn.commit()
            preservar = {
                linha[0]
                for linha in self._conn.execute(
                    "SELECT thumb FROM objetos_conhecidos WHERE thumb IS NOT NULL"
                ).fetchall()
            }
        removidos = 0
        for arquivo in self.pasta_snapshots.glob("*.jpg"):
            if arquivo.name in preservar:
                continue
            try:
                arquivo.unlink()
                removidos += 1
            except OSError as exc:
                log.warning("Não consegui apagar %s: %s", arquivo.name, exc)
        log.info("Histórico limpo: %s, %d snapshots", contagem, removidos)
        return {**contagem, "snapshots": removidos}

    def listar(self, limite: int = 50) -> list[dict]:
        with self._lock:
            linhas = self._conn.execute(
                "SELECT id, ts, tipo, mensagem, snapshot FROM eventos "
                "ORDER BY ts DESC LIMIT ?",
                (limite,),
            ).fetchall()
        return [
            {
                "id": i,
                "ts": ts,
                "hora": time.strftime("%H:%M:%S", time.localtime(ts)),
                "tipo": tipo,
                "mensagem": msg,
                "snapshot": snap,
            }
            for i, ts, tipo, msg, snap in linhas
        ]
