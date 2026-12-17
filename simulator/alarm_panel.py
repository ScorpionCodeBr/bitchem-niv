"""BitChem/NIV — painel de operadores M=21 com o alarme opção A integrado.

Fatia 07 da régua v1.0 (frente A): até aqui, `alarm_option_a.py` era a
máquina de estados do corte (registro, stake travado, acusação com
caução, prova externa, corte coletivo, apelação) e `params_v1.py` /
SPEC-v1.md diziam o tamanho do painel — mas nada ligava os dois ao
uso que o painel existe para servir: reportar o preço R (BTC por NIV)
e expor a mediana dos reports. Este módulo é essa ligação, e só ela:

  - M (operadores), k (teto de grupo) e S' (stake travado) são lidos
    de `params_v1.get()`, sem recopiar constante de desenho. Na
    construção, eles são conferidos contra as constantes que
    `alarm_option_a.py` executa (PANEL_M, CAP_K, S_PRIME): se o
    parâmetro congelado e a máquina de estados divergirem um dia,
    o painel recusa nascer em vez de operar com dois desenhos.
  - Registra os M operadores com stake travado via `AlarmOptionA`
    (identidade persistente, conservação de fundos por assert a
    cada mutação — tudo herdado, nada reimplementado aqui).
  - Cada operador ativo reporta R; a mediana exposta é a mediana
    simples dos reports dos operadores ATIVOS. Operador expulso,
    que saiu ou sob acusação aberta/condenação pendente não conta
    (o estado vem de `AlarmOptionA`, não de uma lista paralela).
  - Acusação de grupo com prova externa roda ponta a ponta pela
    API existente: caução, adjudicação da prova e, havendo
    condenação, expiração da janela de apelação e finalização do
    corte. Sem prova verificada, ou com grupo dentro do teto k,
    nada é cortado — quem decide isso é `AlarmOptionA`, não o painel.

O que este módulo NÃO faz (limites honestos):
  - Não verifica prova externa nenhuma: `ExternalProof.verified` é
    o resultado da adjudicação externa, como já era. Detecção
    estatística de controle comum foi medida ineficaz e não é
    canal de corte (SPEC-v1.md, seção Operadores).
  - Não inventa quórum nem frescor de report: a SPEC não fechou
    número mínimo de reports nem validade temporal, então a
    mediana é sobre os reports presentes dos ativos, e report
    velho continua valendo até ser substituído. Fechar quórum/
    expiração é decisão de desenho pendente, não deste código.
  - Não escolhe substitutos: após um corte, o painel fica com
    menos de M ativos; registrar identidade nova (nunca a expulsa
    ou aposentada) é permitido até M ativos, mas quem seleciona
    o substituto não está especificado na v1.
  - A expiração da janela no caminho ponta a ponta avança o
    relógio lógico; é simulação de "janela passou sem apelação",
    não prova de que apelação real caiba no prazo. A apelação em
    si continua disponível na API de `AlarmOptionA` quando o
    chamador para na condenação pendente
    (`finalize_after_window=False`).

Reports de R são entrada declarada de quem opera/simula; nenhum
preço é inventado aqui. Fiat não aparece: R é BTC por NIV.
Stdlib puro, sem rede. Pesquisa, como todo o projeto.
"""
from decimal import Decimal

from alarm_option_a import (ACCUSER_BOND_C, APPEAL_WINDOW_TICKS, CAP_K,
                            PANEL_M, S_PRIME, AccusationState,
                            AlarmOptionA, ExternalProof, OperatorState)
from params_v1 import get


def _d(x):
    """Converte int/float/str/Decimal para Decimal sem ruído binário."""
    return x if isinstance(x, Decimal) else Decimal(str(x))


class AlarmPanel:
    """Painel de M operadores: reports de R, mediana e corte opção A."""

    def __init__(self, alarm=None):
        # Parâmetros do desenho vêm de params_v1 (fonte congelada);
        # as constantes de alarm_option_a são conferidas, não copiadas.
        self.m = int(get("operadores_m"))
        self.k = int(get("teto_grupo_k"))
        self.stake = _d(get("stake_operador_s_linha"))
        if self.m != PANEL_M or self.k != CAP_K or self.stake != S_PRIME:
            raise ValueError(
                "params_v1 diverge de alarm_option_a: "
                f"M={self.m} vs {PANEL_M}, k={self.k} vs {CAP_K}, "
                f"S'={self.stake} vs {S_PRIME} — painel não nasce "
                "com dois desenhos")
        self.alarm = alarm if alarm is not None else AlarmOptionA()
        self.reports = {}  # op_id -> último R reportado (Decimal)

    # ---------- registro ----------
    def fund_account(self, account, amount):
        """Deposita saldo livre (stake do operador, caução do acusador)."""
        return self.alarm.deposit(account, _d(amount))

    def register_operator(self, op_id, funding=None):
        """Registra um operador travando S'. Se `funding` for dado,
        deposita antes (o chamador declara de onde vem o dinheiro;
        o painel não cria saldo). Painel comporta no máximo M
        operadores ativos/sob acusação ao mesmo tempo."""
        if len(self._seated_ids()) >= self.m:
            raise ValueError(f"painel cheio: M={self.m} lugares ocupados")
        if funding is not None:
            self.fund_account(op_id, funding)
        return self.alarm.register_operator(op_id)

    def register_panel(self, operator_ids, funding_each=None):
        """Registra o painel cheio: exatamente M identidades distintas."""
        operator_ids = list(operator_ids)
        if len(operator_ids) != self.m:
            raise ValueError(
                f"painel exige M={self.m} operadores, "
                f"vieram {len(operator_ids)}")
        if len(set(operator_ids)) != len(operator_ids):
            raise ValueError("identidades do painel devem ser distintas")
        if self._seated_ids():
            raise ValueError("painel já tem operadores; use "
                             "register_operator para reposição")
        for op_id in operator_ids:
            self.register_operator(op_id, funding=funding_each)
        self.alarm.assert_conservation()
        return self.active_ids()

    def exit_operator(self, op_id):
        """Operador sai, recupera o stake e o id aposenta (herdado).
        O report dele deixa de contar na mediana pelo estado."""
        return self.alarm.exit_operator(op_id)

    # ---------- estado / mediana ----------
    def _seated_ids(self):
        """Quem ocupa lugar no painel: ativo ou sob acusação."""
        return [op_id for op_id, op in self.alarm.operators.items()
                if op.state in (OperatorState.ACTIVE,
                                OperatorState.ACCUSED)]

    def active_ids(self):
        return [op_id for op_id, op in self.alarm.operators.items()
                if op.state is OperatorState.ACTIVE]

    def active_count(self):
        return len(self.active_ids())

    def operator_state(self, op_id):
        return self.alarm.operators[op_id].state

    def report_price(self, op_id, r):
        """Registra o report de R (BTC por NIV) de um operador ativo.
        R é entrada declarada; aqui só se exige R > 0."""
        r = _d(r)
        if r <= 0:
            raise ValueError("R reportado deve ser positivo")
        if op_id not in self.alarm.operators:
            raise KeyError(f"operador desconhecido: {op_id!r}")
        if self.operator_state(op_id) is not OperatorState.ACTIVE:
            raise ValueError(
                f"operador {op_id!r} não está ativo; report recusado")
        self.reports[op_id] = r
        return r

    def active_reports(self):
        """Reports que contam: só os de operadores ativos agora.
        Expulso, aposentado e acusado ficam de fora mesmo que o
        report antigo continue guardado em self.reports."""
        return {op_id: self.reports[op_id]
                for op_id in self.active_ids()
                if op_id in self.reports}

    def median_r(self):
        """Mediana simples dos reports dos operadores ativos.
        Com número par de reports, média dos dois centrais."""
        valores = sorted(self.active_reports().values())
        if not valores:
            raise ValueError("nenhum report de operador ativo; "
                             "mediana indefinida")
        meio = len(valores) // 2
        if len(valores) % 2:
            return valores[meio]
        return (valores[meio - 1] + valores[meio]) / 2

    # ---------- acusação / corte ponta a ponta ----------
    def accuse_and_slash(self, accuser, group, proof,
                         finalize_after_window=True):
        """Acusa o grupo e adjudica a prova externa pela API opção A.

        - Prova ausente/não verificada (falsa acusação): nada corta,
          caução compensa os acusados, todos voltam a ativos.
        - Grupo <= k mesmo com prova verificada: controle comum
          dentro do teto não é violação; nada corta.
        - Grupo > k com prova verificada: condenação com stakes em
          escrow; com `finalize_after_window=True` (padrão), o
          relógio lógico avança a janela de apelação sem apelação
          e o corte finaliza (expulsões, recompensa, reserva).
          Com False, para na condenação pendente para o chamador
          exercer a apelação via self.alarm.appeal().

        O acusador precisa ter saldo para a caução C antes (use
        fund_account); o painel não financia ninguém.
        Devolve a Accusation com o estado final do caminho."""
        acc = self.alarm.accuse(accuser, list(group))
        self.alarm.submit_proof(acc.acc_id, proof)
        if (finalize_after_window
                and acc.state is AccusationState.CONVICTED_PENDING_APPEAL):
            self.alarm.tick(self.alarm.appeal_window_ticks)
            self.alarm.finalize(acc.acc_id)
        self.alarm.assert_conservation()
        return acc

    def assert_conservation(self):
        return self.alarm.assert_conservation()


def _demo():
    """Demonstração declarada: 11 sob controle comum reportando R
    dobrado contra 10 honestos no R da gênese. Com 11 de 21, a
    mediana é do grupo; após o corte com prova externa, restam os
    10 honestos e a mediana volta a ser a deles."""
    panel = AlarmPanel()
    r_genese_sats = _d(get("genesis_sats_por_niv"))  # reports em sats/NIV
    grupo = [f"op{i}" for i in range(11)]
    honestos = [f"op{i}" for i in range(11, panel.m)]
    panel.register_panel(grupo + honestos, funding_each=panel.stake)
    for op_id in honestos:
        panel.report_price(op_id, r_genese_sats)
    for op_id in grupo:
        panel.report_price(op_id, 2 * r_genese_sats)  # cenário declarado
    print(f"painel cheio: {panel.active_count()} ativos "
          f"(M={panel.m}, k={panel.k}, S'={panel.stake})")
    print(f"mediana antes do corte: {panel.median_r()} sats/NIV "
          f"(11 de 21 reportando o dobro: mediana capturada)")
    panel.fund_account("delator", ACCUSER_BOND_C)
    acc = panel.accuse_and_slash(
        "delator", grupo, ExternalProof("prova-externa-demo", True))
    print(f"corte: estado={acc.state.value} pool={acc.slash_pool} "
          f"reserva={panel.alarm.reserve}")
    print(f"ativos depois: {panel.active_count()} "
          f"(os {len(honestos)} honestos)")
    print(f"mediana depois do corte: {panel.median_r()} sats/NIV "
          f"(só reports dos honestos)")
    print(f"janela de apelação simulada: {APPEAL_WINDOW_TICKS} ticks")
    print("conservação:", panel.assert_conservation())


if __name__ == "__main__":
    _demo()
