# Leitura forward NIV 10d — PASSOU COM RESSALVA

leitura real de observação pós-v1.0. Vencimento 2026-12-23T09:10:00+00:00; rodada pontuada 278 em 2026-12-24T11:53:28.246659+00:00 (atraso 26.72h).

- Índice NIV 0.9939 (-0.61% desde a gênese); BTC -0.02% (termômetro). Componente: PASSOU.
- Bad debt acumulado 0.0; componente: PASSOU (não medidos neste motor: resíduo de conservação (sem ledger de resgate); haircut sênior (sem cofre no nanocosmo); rodadas anteriores ao history (2026-12-17)).
- Absorção VOL: PASSOU {"mensuravel": true, "desde_rodada": 198, "desde_ts_utc": "2026-12-17T09:40:56.009473+00:00", "delta_vol_pct": 14.3976, "delta_niv_no_trecho_pct": 0.7754, "nota": "absorção só desde o início declarado da série; desde a gênese é não mensurável", "razao": 18.569}.
- Trechos de desenho: {"desenho_antigo_genese_ate_rodada": {"rodada": 198, "ts_utc": "2026-12-17T09:40:56.009473+00:00", "delta_niv_pct": -1.3785, "delta_btc_pct": -6.7214}, "desenho_novo_da_rodada_ate_vencimento": {"rodada_inicial": 198, "delta_niv_pct": 0.7754, "delta_btc_pct": 7.1833}, "nota": "o total gênese->vencimento mistura dois desenhos, declarado; nenhum trecho sozinho tem o horizonte inteiro"}
- Ressalvas: ['atraso: primeira rodada 26.7h após o vencimento', 'contexto: caminho calmo de BTC (|Δ| < 5%) não testa a cascata de liquidação']

REPROVOU reabre o desenho (sem reescrever a régua); PASSOU prova só este caminho único com clientes fictícios — não prova adoção, liquidez nem estabilidade de década. NIV não é produto, adoção 0.
