"""BitChem/NIV: maquina de estados executavel do alarme "opcao A".

Decisao do autor do projeto de 2026-12-15, sintese em alarm_synthesis.py
(2026-12-16 21:43) e dimensionamento em alarm_external_proof.py /
alarm_deductible.py / alarm_appeal.py. Ate aqui o desenho existia como
~80 scripts analiticos que calculam condicoes; este modulo e o sistema
rodando: registro de operadores com identidade persistente, stake
travado, acusacao com caucao, prova externa de controle comum, corte
coletivo, apelacao e distribuicao -- com conservacao de fundos
verificada por assert apos cada mutacao.

Parametros herdados (nenhum numero novo de desenho):
  S  = 5,12   stake base (q_ext=0,1, caso vinculante k=11, 23:13)
  X  = S      franquia ("deductible") por conjunto provado (00:13)
  S' = 5,59   stake travado por identidade (= S + X/11, arredondado)
  k  = 7      teto de identidades sob controle comum (de M=21)
  C ~= S      caucao do acusador (adjudicacao 23:43); aqui C = S
  b  = 0,25   fracao do pool cortado paga ao delator/acusador
  apelacao    2/3 de N=45, SOMENTE se houver jurado externo financiado;
              sem isso a prova autoautenticavel sustenta o corte
              (alarm_synthesis.py). Apelacao e so da defesa (acusado
              apela de condenacao), forma que alarm_appeal.py mostrou
              necessaria para nao virar segunda chance do atacante.

Regras de sistema implementadas:
  - Identidade persistente: um id registra uma unica vez na vida do
    sistema. Sair devolve o stake, mas o id fica aposentado para
    sempre (sem "whitewash" reentrando com identidade limpa); id
    expulso por corte tambem nunca volta.
  - Corte SOMENTE por prova externa de controle comum verificada e
    grupo acima do teto (n > k). Sem prova, ou prova nao verificada,
    nao corta nada -- deteccao comportamental tem q~0 (22:43) e nao
    e canal de corte neste desenho.
  - Corte coletivo: pool = max(0, n*S' - X), dividido igualmente
    entre os membros provados. A franquia X e por conjunto de
    controle comum provado, AGREGADA entre acusacoes (union-find):
    partir o grupo em acusacoes separadas nao multiplica a franquia
    (ataque de particao anotado em alarm_deductible.py).
  - Caucao do acusador: se a acusacao nao resulta em corte (sem
    prova, prova falsa ou grupo dentro do teto), a caucao compensa
    os acusados em partes iguais -- e o que faz a falsa acusacao
    custar ao acusador, nao ao honesto. (Destino da caucao nao estava
    fechado nas rodadas; esta e a escolha de implementacao declarada.)
  - Condenacao fica pendente durante a janela de apelacao com os
    stakes em escrow; so finaliza (recompensa b ao delator, resto a
    reserva, sobra da franquia de volta aos membros, expulsoes)
    apos a janela ou apos apelacao mantida. Apelacao revertida
    restaura stakes e identidades e entrega a caucao aos acusados.
  - q_ext e variavel de cenario DECLARADA (probabilidade de a prova
    externa emergir e se sustentar), nunca fato medido. O modulo a
    registra na prova e oferece a checagem de dissuasao
    q_ext * pool >= ganho de quebrar o teto, com os ganhos medidos
    em 2026-12-15 22:13 (alarm_cap_frontier, via alarm_external_proof).

Dinheiro em Decimal; conservacao exata:
  soma(carteiras) + soma(stakes travados) + escrow + reserva
  == total depositado - total sacado, apos cada operacao.

Stdlib puro, sem rede. Pesquisa, como todo o projeto.
"""
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from params_v1 import get as _param_get

# --- Parametros herdados do desenho (ver docstring) ---
# Fatia 19 (2026-12-17): S', k, M e b vem de params_v1.py (arquivo
# unico), convertidos via Decimal(str(...))/int para nao introduzir
# ruido binario de float; valores identicos aos literais anteriores
# (5.59, 7, 21, 0.25). Auditoria de fechamento 2026-12-17: S=5,12 e
# N=45 tambem entraram em params_v1.py (stake_base_s,
# apelacao_jurados_n) e sao lidos de la; X=S e C=S seguem derivados
# de S_BASE pelas razoes franquia_x_sobre_s/caucao_c_sobre_s=1.0.
S_BASE = Decimal(str(_param_get("stake_base_s")))  # stake base S
S_PRIME = Decimal(str(_param_get("stake_operador_s_linha")))  # S'
FRANCHISE_X = S_BASE            # franquia X = S por conjunto provado
CAP_K = int(_param_get("teto_grupo_k"))        # teto de grupo comum
PANEL_M = int(_param_get("operadores_m"))      # painel (contexto)
ACCUSER_BOND_C = S_BASE         # caucao do acusador C ~ S
BOUNTY_B = Decimal(str(_param_get("recompensa_delator_b")))  # delator
APPEAL_JURY_N = int(_param_get("apelacao_jurados_n"))  # jurados externos
# Janela de apelacao em ticks logicos: parametro de implementacao
# (as rodadas nao fecharam duracao); nao e numero de desenho.
APPEAL_WINDOW_TICKS = 30

# Ganho liquido por membro por horizonte, medido 2026-12-15 22:13
# (alarm_cap_frontier, reproduzido em alarm_external_proof.NET).
NET_PER_MEMBER = {6: Decimal("-0.124"), 7: Decimal("-0.105"),
                  8: Decimal("-0.029"), 9: Decimal("0.123"),
                  10: Decimal("0.199"), 11: Decimal("0.445")}


def _split(amount, n):
    """Divide em n partes com soma EXATA (ultima parte leva o resto
    de arredondamento) -- conservacao nao pode depender de poeira."""
    share = (amount / n).quantize(Decimal("0.00000001"))
    parts = [share] * (n - 1)
    parts.append(amount - share * (n - 1))
    return parts


def _d(x):
    """Converte int/float/str/Decimal para Decimal sem ruido binario."""
    return x if isinstance(x, Decimal) else Decimal(str(x))


class OperatorState(Enum):
    ACTIVE = "active"
    ACCUSED = "accused"        # sob acusacao aberta / escrow pendente
    EXPELLED = "expelled"      # cortado; id morto para sempre
    EXITED = "exited"          # saiu; id aposentado para sempre


class AccusationState(Enum):
    OPEN = "open"                          # caucao postada, sem prova
    DISMISSED_NO_PROOF = "dismissed_no_proof"
    DISMISSED_NO_VIOLATION = "dismissed_no_violation"  # grupo <= k
    CONVICTED_PENDING_APPEAL = "convicted_pending_appeal"
    REVERSED_ON_APPEAL = "reversed_on_appeal"
    FINAL_SLASHED = "final_slashed"


@dataclass
class ExternalProof:
    """Prova externa de controle comum (documental/autoautenticavel).

    `verified` e o resultado da adjudicacao externa -- este modulo nao
    finge verificar documento nenhum; ele executa as consequencias.
    `q_ext` e cenario declarado, nunca medido.
    """
    evidence_ref: str
    verified: bool
    q_ext: Decimal = Decimal("0.1")

    def __post_init__(self):
        self.q_ext = _d(self.q_ext)
        if not (Decimal(0) < self.q_ext <= Decimal(1)):
            raise ValueError("q_ext deve estar em (0, 1]")


@dataclass
class Operator:
    op_id: str
    state: OperatorState = OperatorState.ACTIVE
    locked_stake: Decimal = Decimal(0)


@dataclass
class Accusation:
    acc_id: int
    accuser: str
    group: tuple
    bond: Decimal
    state: AccusationState = AccusationState.OPEN
    proof: ExternalProof = None
    slash_pool: Decimal = Decimal(0)      # max(0, n*S' - X_restante)
    franchise_used: Decimal = Decimal(0)
    escrow_stakes: Decimal = Decimal(0)   # stakes retidos pos-condenacao
    convicted_at_tick: int = None
    appeal_bond: Decimal = Decimal(0)


class AlarmOptionA:
    """Registro de operadores + corte por prova externa (opcao A)."""

    def __init__(self, appeal_window_ticks=APPEAL_WINDOW_TICKS):
        self.wallets = {}            # conta -> Decimal (livre)
        self.operators = {}          # op_id -> Operator (persistente)
        self.accusations = {}        # acc_id -> Accusation
        self.reserve = Decimal(0)    # destino do pool cortado (1-b)
        self.escrow = Decimal(0)     # caucoes + stakes pendentes
        self.total_deposited = Decimal(0)
        self.total_withdrawn = Decimal(0)
        self.clock = 0
        self.appeal_window_ticks = appeal_window_ticks
        self._next_acc_id = 1
        # Union-find dos conjuntos de controle comum ja provados, para
        # a franquia X ser agregada e nao multiplicavel por particao.
        self._parent = {}
        self._franchise_left = {}    # raiz do conjunto -> X restante

    # ---------- conservacao ----------
    def total_funds(self):
        locked = sum((op.locked_stake for op in self.operators.values()),
                     Decimal(0))
        return (sum(self.wallets.values(), Decimal(0)) + locked
                + self.escrow + self.reserve)

    def assert_conservation(self):
        expected = self.total_deposited - self.total_withdrawn
        actual = self.total_funds()
        assert actual == expected, (
            f"conservacao violada: fundos={actual} esperado={expected}")
        assert all(v >= 0 for v in self.wallets.values()), "carteira negativa"
        assert self.escrow >= 0 and self.reserve >= 0
        return True

    # ---------- contas ----------
    def deposit(self, account, amount):
        amount = _d(amount)
        assert amount > 0
        self.wallets[account] = self.wallets.get(account, Decimal(0)) + amount
        self.total_deposited += amount
        self.assert_conservation()
        return self.wallets[account]

    def withdraw(self, account, amount):
        amount = _d(amount)
        assert Decimal(0) < amount <= self.wallets.get(account, Decimal(0))
        self.wallets[account] -= amount
        self.total_withdrawn += amount
        self.assert_conservation()
        return self.wallets[account]

    def balance(self, account):
        return self.wallets.get(account, Decimal(0))

    # ---------- operadores ----------
    def register_operator(self, op_id):
        """Trava S' da carteira do id. Identidade persistente: um id,
        um registro na vida -- nem expulso nem aposentado reentra."""
        if op_id in self.operators:
            raise ValueError(f"identidade {op_id!r} ja existiu; persistente")
        if self.balance(op_id) < S_PRIME:
            raise ValueError(f"saldo insuficiente para travar S'={S_PRIME}")
        self.wallets[op_id] -= S_PRIME
        self.operators[op_id] = Operator(op_id, locked_stake=S_PRIME)
        self.assert_conservation()
        return self.operators[op_id]

    def exit_operator(self, op_id):
        """Sai e recupera o stake; o id fica aposentado para sempre."""
        op = self._operator(op_id)
        if op.state is not OperatorState.ACTIVE:
            raise ValueError(f"operador {op_id!r} nao esta ativo")
        self.wallets[op_id] += op.locked_stake
        op.locked_stake = Decimal(0)
        op.state = OperatorState.EXITED
        self.assert_conservation()
        return op

    def _operator(self, op_id):
        if op_id not in self.operators:
            raise KeyError(f"operador desconhecido: {op_id!r}")
        return self.operators[op_id]

    # ---------- acusacao ----------
    def accuse(self, accuser, group, bond=ACCUSER_BOND_C):
        """Posta caucao C e abre acusacao contra o grupo. Nada e
        cortado aqui: sem prova externa verificada, nada corta."""
        bond = _d(bond)
        group = tuple(group)
        if len(group) < 2 or len(set(group)) != len(group):
            raise ValueError("grupo precisa de >=2 identidades distintas")
        if bond < ACCUSER_BOND_C:
            raise ValueError(f"caucao abaixo de C={ACCUSER_BOND_C}")
        for op_id in group:
            if self._operator(op_id).state is not OperatorState.ACTIVE:
                raise ValueError(f"operador {op_id!r} nao esta ativo")
        if self.balance(accuser) < bond:
            raise ValueError("acusador sem saldo para a caucao")
        self.wallets[accuser] -= bond
        self.escrow += bond
        for op_id in group:
            self.operators[op_id].state = OperatorState.ACCUSED
        acc = Accusation(self._next_acc_id, accuser, group, bond)
        self.accusations[acc.acc_id] = acc
        self._next_acc_id += 1
        self.assert_conservation()
        return acc

    def submit_proof(self, acc_id, proof):
        """Adjudica: prova ausente/nao verificada -> arquiva e a caucao
        compensa os acusados. Prova verificada com grupo <= k -> sem
        violacao (controle comum dentro do teto e permitido). Prova
        verificada com grupo > k -> condenacao pendente de apelacao,
        stakes em escrow, pool = max(0, n*S' - X_restante)."""
        acc = self._accusation(acc_id)
        if acc.state is not AccusationState.OPEN:
            raise ValueError("acusacao nao esta aberta")
        acc.proof = proof
        if proof is None or not proof.verified:
            acc.state = AccusationState.DISMISSED_NO_PROOF
            self._release_bond_to_accused(acc)
            self._reactivate(acc.group)
        elif len(acc.group) <= CAP_K:
            acc.state = AccusationState.DISMISSED_NO_VIOLATION
            self._release_bond_to_accused(acc)
            self._reactivate(acc.group)
        else:
            root = self._union_group(acc.group)
            franchise = min(self._franchise_left[root],
                            len(acc.group) * S_PRIME)
            acc.franchise_used = franchise
            self._franchise_left[root] -= franchise
            acc.slash_pool = len(acc.group) * S_PRIME - franchise
            for op_id in acc.group:
                op = self.operators[op_id]
                acc.escrow_stakes += op.locked_stake
                self.escrow += op.locked_stake
                op.locked_stake = Decimal(0)
            acc.convicted_at_tick = self.clock
            acc.state = AccusationState.CONVICTED_PENDING_APPEAL
        self.assert_conservation()
        return acc

    # ---------- apelacao ----------
    def appeal(self, acc_id, appellant, appeal_bond,
               votes_to_reverse, jury_size=APPEAL_JURY_N,
               external_jury_financed=True):
        """Apelacao so da defesa, 2/3 do juri externo para reverter.
        Sem jurado externo financiado nao ha apelacao: a prova
        autoautenticavel sustenta o corte (sintese 16/12)."""
        acc = self._accusation(acc_id)
        if acc.state is not AccusationState.CONVICTED_PENDING_APPEAL:
            raise ValueError("so se apela de condenacao pendente")
        if appellant not in acc.group:
            raise ValueError("apelacao e so da defesa (acusado)")
        if not external_jury_financed:
            raise ValueError("sem jurado externo financiado nao ha "
                             "apelacao; prova autoautenticavel sustenta")
        appeal_bond = _d(appeal_bond)
        if appeal_bond <= 0 or appeal_bond > ACCUSER_BOND_C:
            raise ValueError("caucao de apelacao A deve estar em (0, C]")
        if not (0 <= votes_to_reverse <= jury_size):
            raise ValueError("votos fora do tamanho do juri")
        if self.balance(appellant) < appeal_bond:
            raise ValueError("apelante sem saldo para a caucao A")
        self.wallets[appellant] -= appeal_bond
        self.escrow += appeal_bond
        acc.appeal_bond = appeal_bond
        needed = -(-2 * jury_size // 3)  # ceil(2/3 * N)
        if votes_to_reverse >= needed:
            # Reverte: stakes de volta travados, identidades ativas,
            # caucao do acusador compensa os acusados, A devolvida.
            for op_id, part in zip(acc.group,
                                   _split(acc.escrow_stakes,
                                          len(acc.group)), strict=True):
                op = self.operators[op_id]
                op.locked_stake = part
                op.state = OperatorState.ACTIVE
            self.escrow -= acc.escrow_stakes
            acc.escrow_stakes = Decimal(0)
            self._release_bond_to_accused(acc)
            self.escrow -= appeal_bond
            self.wallets[appellant] += appeal_bond
            acc.state = AccusationState.REVERSED_ON_APPEAL
        else:
            # Mantida: caucao A vai a reserva e o corte finaliza.
            self.escrow -= appeal_bond
            self.reserve += appeal_bond
            self._finalize_slash(acc)
        self.assert_conservation()
        return acc

    def finalize(self, acc_id):
        """Finaliza o corte apos a janela de apelacao expirar."""
        acc = self._accusation(acc_id)
        if acc.state is not AccusationState.CONVICTED_PENDING_APPEAL:
            raise ValueError("nada pendente para finalizar")
        if self.clock - acc.convicted_at_tick < self.appeal_window_ticks:
            raise ValueError("janela de apelacao ainda aberta")
        self._finalize_slash(acc)
        self.assert_conservation()
        return acc

    def _finalize_slash(self, acc):
        n = len(acc.group)
        bounty = BOUNTY_B * acc.slash_pool
        # Pool cortado: b ao delator, (1-b) a reserva.
        self.wallets[acc.accuser] = self.balance(acc.accuser) + bounty
        self.reserve += acc.slash_pool - bounty
        # Sobra da franquia volta a cada membro; identidade expulsa.
        for op_id, part in zip(acc.group,
                               _split(acc.escrow_stakes - acc.slash_pool,
                                      n), strict=True):
            self.wallets[op_id] += part
            self.operators[op_id].state = OperatorState.EXPELLED
        # Caucao do acusador devolvida (acusacao provada).
        self.wallets[acc.accuser] += acc.bond
        self.escrow -= acc.escrow_stakes + acc.bond
        acc.escrow_stakes = Decimal(0)
        acc.state = AccusationState.FINAL_SLASHED

    # ---------- utilidades internas ----------
    def _accusation(self, acc_id):
        if acc_id not in self.accusations:
            raise KeyError(f"acusacao desconhecida: {acc_id!r}")
        return self.accusations[acc_id]

    def _release_bond_to_accused(self, acc):
        for op_id, part in zip(acc.group,
                               _split(acc.bond, len(acc.group)), strict=True):
            self.wallets[op_id] += part
        self.escrow -= acc.bond

    def _reactivate(self, group):
        for op_id in group:
            self.operators[op_id].state = OperatorState.ACTIVE

    def _find(self, x):
        self._parent.setdefault(x, x)
        root = x
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[x] != root:
            self._parent[x], x = root, self._parent[x]
        return root

    def _union_group(self, group):
        """Une o grupo provado num conjunto; a franquia X nasce uma
        vez por conjunto e o restante e agregado entre acusacoes."""
        roots = {self._find(op_id) for op_id in group}
        root = self._find(group[0])
        proven = [r for r in roots if r in self._franchise_left]
        if proven:
            # Ja houve conjunto provado sobreposto: so resta o que
            # sobrou dele(s). Membro novo nao renova a franquia --
            # senao partir o grupo em acusacoes multiplicaria X.
            left = min(FRANCHISE_X,
                       sum((self._franchise_left[r] for r in proven),
                           Decimal(0)))
        else:
            left = FRANCHISE_X
        for r in roots:
            self._parent[r] = root
            self._franchise_left.pop(r, None)
        for op_id in group:
            self._parent[op_id] = root
        self._franchise_left[root] = left
        return root

    def tick(self, n=1):
        self.clock += n
        return self.clock

    # ---------- dissuasao (cenario declarado) ----------
    @staticmethod
    def slash_pool_for(n, franchise_left=FRANCHISE_X):
        return max(Decimal(0), n * S_PRIME - _d(franchise_left))

    @staticmethod
    def deterrence(k, q_ext):
        """q_ext (cenario) * pool cortado vs ganho medido de quebrar
        o teto com k identidades. Dissuade se esperado >= ganho."""
        if k not in NET_PER_MEMBER or k <= CAP_K:
            raise ValueError("k fora da grade medida ou dentro do teto")
        gain = (k * NET_PER_MEMBER[k]
                - CAP_K * NET_PER_MEMBER[CAP_K])
        expected = _d(q_ext) * AlarmOptionA.slash_pool_for(k)
        return {"k": k, "gain_vs_cap": gain, "expected_slash": expected,
                "deters": expected >= gain}


def _demo():
    sys_ = AlarmOptionA()
    group = [f"op{i}" for i in range(11)]
    for op_id in group:
        sys_.deposit(op_id, "10")
        sys_.register_operator(op_id)
    sys_.deposit("delator", "10")
    acc = sys_.accuse("delator", group)
    sys_.submit_proof(acc.acc_id, ExternalProof("doc-externo-1", True))
    print(f"grupo k=11 provado: pool cortado={acc.slash_pool} "
          f"(11*{S_PRIME} - X={FRANCHISE_X})")
    sys_.tick(APPEAL_WINDOW_TICKS)
    sys_.finalize(acc.acc_id)
    print(f"delator: carteira={sys_.balance('delator')} "
          f"(10 - C + C + b*pool)")
    print(f"reserva={sys_.reserve}  membro expulso carteira="
          f"{sys_.balance('op0')} (10 - S' + franquia/11)")
    print("dissuasao k=11 q_ext=0,1:", AlarmOptionA.deterrence(11, "0.1"))
    print("conservacao:", sys_.assert_conservation())


if __name__ == "__main__":
    _demo()
