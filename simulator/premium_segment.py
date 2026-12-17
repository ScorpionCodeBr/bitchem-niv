"""BitChem: dimensionamento do segmento com premio em volume real (06:43, 14/12).

Proximo passo deixado em 06:13: confrontar f x premio x (1-lambda) >=
0,99 p.p./ano com volume real. Fontes buscadas nesta rodada:
- protocolo de lending de referência (API do protocolo de lending de referência, 14/12/2026 01:59 UTC): stablecoins
  emprestadas US$ 6,75 bi, ofertadas US$ 10,33 bi (utilizacao 65,3%).
- Congelamentos (registro público de congelamentos, 14/12/2026): US$ 7,48 bi congelados
  agora em 23.052 enderecos; US$ 208,2 mi liquidos novos em 30 dias.
- Onyx (leitura de contratos, 1/1-9/12/2026): 4.891 enderecos USDT +
  493 USDC congelados em 2026; mediana de saldo dos que ainda tem
  USDT: 110.743.
- Visa/Allium via stablecoininsider (12 meses, ed. fev/2026):
  emprestimos protocolo de lending de referência USDT/rede de contratos de referência 141,4 mil, USDC/rede de contratos de referência 153,4 mil,
  USDC/outra L2 526,9 mil.
Pergunta: quantos tomadores com premio, de que tamanho, para fechar
f=0,5 pagando 2 p.p. a mais (ou f=1 a 1 p.p.) num livro NIV de
1%/5%/10% do livro estavel da protocolo de lending de referência? E o premio de 1-2 p.p. e
atuarialmente coerente com a incidencia observada de congelamento?
Marco zero: dados reais de hoje como termometro de mercado, nao
evidencia sobre a NIV (que nao tem tomadores). Fiat so termometro.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state/simulator_state/premium_segment_2026-12-14.json"

LENDING_STABLE_BORROWED = 6.75e9
FROZEN_NOW = 7.48e9
FROZEN_ADDRS_NOW = 23052
NEW_FROZEN_30D = 208.2e6
FROZEN_ADDRS_2026 = 4891 + 493
MEDIAN_FROZEN_BALANCE = 110743
LENDING_LOANS_12M = 141400 + 153400 + 526900


def main():
    fwd = json.loads((BASE / "state/simulator_state/nanocosm_forward.json").read_text())
    out = {"rodada_forward": fwd["rounds"], "btc_usd_termometro": fwd["last_btc_usd"],
           "fontes": "protocolo de lending de referência via API 14/12 01:59 UTC; registro público de congelamentos 14/12; "
                     "onyxprotocol 9/12; Visa/Allium 12m via stablecoininsider",
           "livros_niv_hipoteticos": {}, "atuarial": {}}
    for share in (0.01, 0.05, 0.10):
        book = LENDING_STABLE_BORROWED * share
        premium_volume = book * 0.5  # f=0,5 a 2 p.p.
        out["livros_niv_hipoteticos"][f"{share:.0%}_do_livro_lending"] = {
            "livro_usd": book,
            "volume_com_premio_f0.5_usd": premium_volume,
            "tomadores_no_tamanho_mediano_congelado": round(premium_volume / MEDIAN_FROZEN_BALANCE),
            "receita_subsidio_aa_usd": round(premium_volume * 0.02 * 0.85),
        }
    # Incidencia: congelados em 2026 sobre emprestimos protocolo de lending de referência 12m (populacoes
    # distintas: teto grosseiro, nao probabilidade de um tomador).
    incidence = FROZEN_ADDRS_2026 / LENDING_LOANS_12M
    out["atuarial"] = {
        "enderecos_congelados_2026": FROZEN_ADDRS_2026,
        "emprestimos_lending_12m": LENDING_LOANS_12M,
        "incidencia_bruta_por_emprestimo": round(incidence, 5),
        "premio_justo_se_perda_total_pp": round(incidence * 100, 3),
        "prob_implicita_premio_2pp": 0.02,
        "multiplo_sobre_incidencia_media": round(0.02 / incidence, 2),
        "estoque_congelado_sobre_livro_lending": round(FROZEN_NOW / LENDING_STABLE_BORROWED, 3),
        "fluxo_congelado_30d_sobre_livro_lending": round(NEW_FROZEN_30D / LENDING_STABLE_BORROWED, 4),
        "saldo_medio_congelado_usd": round(FROZEN_NOW / FROZEN_ADDRS_NOW),
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
