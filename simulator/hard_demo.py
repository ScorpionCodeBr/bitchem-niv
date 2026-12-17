"""Demonstração de um comando do mecanismo NIV/VOL (burst hard, 2026-12-17).

Rode:  python3 hard_demo.py

Sem rede, sem estado prévio, sem dinheiro real, em segundos. Você vê, em
português claro: emissão contra BTC sobrecolateralizado, a tranche júnior
VOL absorvendo um choque declarado, resgate em BTC e conservação contábil
em cada passo. No fim, um veredito PASSOU/REPROVOU por critério.

CRITÉRIOS PRÉ-REGISTRADOS (fixados aqui, antes de qualquer resultado —
se um critério falhar, o script sai com código 1 e diz REPROVOU):

  C1  Emissão só com cobertura >= 400%: travar 4 BTC (índice-termômetro
      100) emite 100 NIV; tentar emitir 200 NIV contra os mesmos 4 BTC
      é recusado.
  C2  Choque declarado de -50% no índice do BTC: a perda inteira cai na
      VOL (300 -> 100 unidades internas) e o crédito sênior da NIV fica
      intacto (100), sem haircut.
  C3  Resgate de 25 NIV depois do choque paga em BTC (0,5 BTC ao índice
      50), queima as 25 NIV e não toca o valor da VOL restante.
  C4  Conservação em todo passo: valor do pool = crédito sênior + VOL,
      e BTC que entrou = BTC no pool + BTC resgatado. Nada nasce do nada.
  C5  Limite honesto: num choque de -80%, a VOL zera PRIMEIRO e só então
      a NIV sofre haircut (20%). A demo mostra onde o mecanismo quebra,
      não só onde funciona.
  C6  Conferência cruzada com o motor existente: o mesmo choque puro
      (-50%, sem ruído) rodado em vol_tranche.run_vol dá haircut sênior
      zero; o choque de -80% dá haircut de 20% com a VOL zerada.

O que isto NÃO prova: adoção, liquidez, preço de mercado da NIV ou da VOL
(nenhum preço de moeda é inventado aqui — o índice 100 -> 50 -> 20 é um
termômetro externo declarado, e a unidade interna é o ponto focal do
sistema), comportamento de fuga em crise, nem estabilidade no mundo real.
Isto prova só a aritmética do mecanismo sob as hipóteses declaradas.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

COBERTURA_MINIMA = 4.0  # 400%: para cada 1 de crédito sênior, 4 de pool


@dataclass
class Pool:
    """Livro-caixa mínimo e explícito do mecanismo.

    btc:          BTC travado no pool.
    indice:       termômetro externo (só mede; não é meta nem lastro).
    niv:          NIV em circulação = crédito sênior, em unidades internas.
    btc_resgatado: BTC que já saiu do pool em resgates (para conservação).
    btc_depositado: BTC que entrou (para conservação).
    """

    btc: float = 0.0
    indice: float = 100.0
    niv: float = 0.0
    btc_resgatado: float = 0.0
    btc_depositado: float = 0.0

    @property
    def valor_pool(self) -> float:
        return self.btc * self.indice

    @property
    def valor_vol(self) -> float:
        """Residual júnior: o que sobra do pool depois do crédito sênior."""
        return max(self.valor_pool - self.niv, 0.0)

    @property
    def haircut_senior(self) -> float:
        if self.niv <= 0:
            return 0.0
        return max(1.0 - self.valor_pool / self.niv, 0.0)

    @property
    def cobertura(self) -> float:
        return self.valor_pool / self.niv if self.niv > 0 else float("inf")

    def depositar_e_emitir(self, btc: float, niv: float) -> bool:
        """Emite NIV contra BTC novo. Recusa se a cobertura cair < 400%."""
        novo_pool = (self.btc + btc) * self.indice
        nova_niv = self.niv + niv
        if nova_niv > 0 and novo_pool / nova_niv < COBERTURA_MINIMA:
            return False
        self.btc += btc
        self.btc_depositado += btc
        self.niv += niv
        return True

    def choque(self, fracao: float) -> None:
        """Choque declarado no termômetro externo (ex.: -0.50 = -50%)."""
        self.indice *= 1.0 + fracao

    def resgatar(self, niv: float) -> float:
        """Queima NIV e paga o equivalente em BTC ao índice do momento.

        Se o pool não cobre o crédito sênior inteiro (haircut), o resgate
        paga só a fração coberta — ninguém recebe o que não existe.
        """
        if niv <= 0 or niv > self.niv:
            raise ValueError("resgate fora do saldo de NIV em circulação")
        devido = niv * (1.0 - self.haircut_senior)  # unidades internas
        pago_btc = min(devido / self.indice, self.btc)
        self.btc -= pago_btc
        self.btc_resgatado += pago_btc
        self.niv -= niv
        return pago_btc

    def conservacao_ok(self, tol: float = 1e-9) -> bool:
        btc_ok = abs(self.btc_depositado - (self.btc + self.btc_resgatado)) < tol
        # Pool = sênior pago + VOL, mesmo com haircut (sênior pago < crédito).
        senior_pago = min(self.valor_pool, self.niv)
        valor_ok = abs(self.valor_pool - (senior_pago + self.valor_vol)) < 1e-6
        return btc_ok and valor_ok


def run_demo() -> dict:
    """Executa o roteiro inteiro e devolve números + veredito por critério."""
    criterios: dict[str, bool] = {}
    passos: list[str] = []
    pool = Pool()

    # --- C1: emissão sobrecolateralizada + recusa -------------------------
    emitiu = pool.depositar_e_emitir(btc=4.0, niv=100.0)
    passos.append(
        f"Emissão: tomador trava 4 BTC (índice-termômetro 100, pool = 400 "
        f"unidades internas) e emite 100 NIV. Cobertura = "
        f"{pool.cobertura:.0%}. A VOL representa o residual júnior de "
        f"{pool.valor_vol:.0f} unidades."
    )
    recusou = not Pool().depositar_e_emitir(btc=4.0, niv=200.0)
    passos.append(
        "Tentativa recusada: emitir 200 NIV contra os mesmos 4 BTC daria "
        "cobertura de 200%, abaixo dos 400% exigidos — o sistema recusa."
    )
    criterios["C1"] = (
        emitiu and recusou and abs(pool.cobertura - 4.0) < 1e-9
        and abs(pool.valor_vol - 300.0) < 1e-9 and pool.conservacao_ok()
    )

    # --- C2: choque de -50%, VOL absorve tudo -----------------------------
    pool.choque(-0.50)
    passos.append(
        f"Choque declarado: o índice do BTC cai 50% (100 -> 50). O pool "
        f"passa a valer {pool.valor_pool:.0f} unidades. A VOL cai de 300 "
        f"para {pool.valor_vol:.0f} (absorveu a perda inteira de 200); o "
        f"crédito sênior da NIV segue {pool.niv:.0f}, haircut = "
        f"{pool.haircut_senior:.0%}."
    )
    criterios["C2"] = (
        abs(pool.valor_pool - 200.0) < 1e-9
        and abs(pool.valor_vol - 100.0) < 1e-9
        and pool.haircut_senior == 0.0
        and pool.conservacao_ok()
    )

    # --- C3: resgate em BTC depois do choque ------------------------------
    vol_antes = pool.valor_vol
    pago = pool.resgatar(25.0)
    passos.append(
        f"Resgate: um detentor queima 25 NIV e recebe {pago:.2f} BTC "
        f"(25 unidades ao índice 50). Restam {pool.niv:.0f} NIV, "
        f"{pool.btc:.2f} BTC no pool e a VOL continua valendo "
        f"{pool.valor_vol:.0f} unidades — resgatar não drena o colchão."
    )
    criterios["C3"] = (
        abs(pago - 0.5) < 1e-9 and abs(pool.niv - 75.0) < 1e-9
        and abs(pool.valor_vol - vol_antes) < 1e-9
        and pool.conservacao_ok()
    )

    # --- C4: conservação (já checada a cada passo; aqui o fechamento) -----
    criterios["C4"] = pool.conservacao_ok() and abs(
        pool.btc_depositado - (pool.btc + pool.btc_resgatado)
    ) < 1e-9
    passos.append(
        f"Conservação: entraram {pool.btc_depositado:.2f} BTC; há "
        f"{pool.btc:.2f} BTC no pool + {pool.btc_resgatado:.2f} BTC "
        f"resgatados. Valor do pool ({pool.valor_pool:.0f}) = sênior "
        f"({pool.niv:.0f}) + VOL ({pool.valor_vol:.0f})."
    )

    # --- C5: limite honesto, choque de -80% num pool novo -----------------
    extremo = Pool()
    extremo.depositar_e_emitir(btc=4.0, niv=100.0)
    extremo.choque(-0.80)
    passos.append(
        f"Limite honesto: num pool igual, um choque de -80% (índice 100 -> "
        f"20) deixa o pool em {extremo.valor_pool:.0f} unidades. A VOL zera "
        f"primeiro ({extremo.valor_vol:.0f}) e só então a NIV sofre haircut "
        f"de {extremo.haircut_senior:.0%}. Colchão de 75% absorve queda de "
        f"até 75%; além disso, quem perde é a NIV — dito na cara."
    )
    criterios["C5"] = (
        extremo.valor_vol == 0.0
        and abs(extremo.haircut_senior - 0.20) < 1e-9
        and extremo.conservacao_ok()
    )

    # --- C6: conferência cruzada com o motor existente --------------------
    from vol_tranche import VolParams, run_vol

    puro50 = run_vol(VolParams(thickness=0.75, regime="secondary",
                                flee_per_day=0.0, crash_size=-0.50,
                                crash_days=90, btc_vol=0.0, seed=3))
    puro80 = run_vol(VolParams(thickness=0.75, regime="secondary",
                                flee_per_day=0.0, crash_size=-0.80,
                                crash_days=90, btc_vol=0.0, seed=3))
    passos.append(
        f"Conferência cruzada com vol_tranche.py (mesmo choque puro, sem "
        f"ruído, sem fuga): -50% -> haircut sênior "
        f"{puro50['senior_haircut']:.0%}, NAV da VOL "
        f"{puro50['junior_nav_final']:.3f}; -80% -> haircut "
        f"{puro80['senior_haircut']:.0%}, VOL zerada = "
        f"{'sim' if puro80['junior_wiped'] else 'não'}. Bate com a conta acima."
    )
    criterios["C6"] = (
        puro50["senior_haircut"] == 0.0
        and abs(puro80["senior_haircut"] - 0.20) < 1e-9
        and puro80["junior_wiped"] is True
    )

    return {
        "passos": passos,
        "criterios": criterios,
        "passou": all(criterios.values()),
    }


def main() -> int:
    print("NIV/VOL — demonstração do mecanismo (sem rede, sem dinheiro real)")
    print("Fiat aqui é só termômetro: o índice mede, não é meta nem lastro.\n")
    resultado = run_demo()
    for i, passo in enumerate(resultado["passos"], 1):
        print(f"{i}. {passo}\n")
    print("Veredito por critério pré-registrado:")
    rotulos = {
        "C1": "emissão só com cobertura >= 400% (e recusa abaixo disso)",
        "C2": "choque de -50% absorvido inteiro pela VOL, NIV intacta",
        "C3": "resgate em BTC sem drenar a VOL",
        "C4": "conservação de BTC e de valor em todo passo",
        "C5": "limite honesto: -80% zera a VOL antes do haircut da NIV",
        "C6": "conferência cruzada com vol_tranche.py bate",
    }
    for chave in sorted(resultado["criterios"]):
        ok = resultado["criterios"][chave]
        print(f"  {chave} {'PASSOU' if ok else 'REPROVOU'} — {rotulos[chave]}")
    print()
    if resultado["passou"]:
        print("RESULTADO: PASSOU em todos os critérios.")
        print("Limite: isto prova a aritmética do mecanismo sob hipóteses "
              "declaradas; não prova adoção, liquidez nem preço de mercado.")
        return 0
    print("RESULTADO: REPROVOU — veja o critério acima. Não use isto como "
          "evidência de nada até corrigir.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
