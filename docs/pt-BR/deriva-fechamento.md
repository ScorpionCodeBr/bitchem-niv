# Fatia 08 — fechamento da deriva (2026-12-17)

> **Nota de publicação (2026-12-17):** documento histórico em português,
> publicado com caminhos ajustados ao repositório e nomes de plataformas
> comerciais genericizados. Status vigente: **100% do desenho, do motor e
> das simulações/adversarial da v1.0 — não é um produto**: adoção = 0, não
> há como guardar dinheiro, e estabilidade/deriva/adoção na vida real não
> foram provadas; leituras de observação pós-v1.0 em 2026-12-23 e
> 2027-01-12. Contagens de testes, arquivos e rodadas no texto são as do
> momento de escrita. Referências a notas de rodada não publicadas estão
> marcadas como tal; o índice do que é público está em `../RESEARCH-LOG.md`.


Fiat só termômetro, nenhum preço de
moeda inventado. Ordem do autor do projeto de 2026-12-17 06:40 -03: terminar sem
esperar o mundo; "só pesquisa e código" — o que só tempo real provaria vira
limite pós-v1.0, nunca trava. Isto substitui a recomendação anterior
(manter aberta até 60 meses de medição / decisão filosófica) do material
material anterior da fatia 08 (nota de rodada não publicada), que fica como registro histórico.

## Desenho adotado e por quê

**Denominação rolante com reajuste trimestral a par (CRTP) + teto de
estoque subsidiado + prêmio explícito do excedente.**

Contrato longo denominado em NIV só existe registrado com reajuste a
cada 90 dias à taxa de mercado liquidada do sistema (tomador/sNIV — não
é índice de bens, não é cesta-alvo, não é fiat) e saída mútua a par em
cada reajuste, em coortes mensais escalonadas (máximo de 1/3 do estoque
registrado por mês). Saída é contra a contraparte, sem garantia do
sistema; não refinanciar cai na waterfall existente. Taxa
administrada/parada voida o registro e vale a saída a par.

Por que contorna sem medir μ: μ não é identificado por sinal interno
(C-DERIVA-1/3: premium e índice observam −μ + g_cesta). O CRTP não pede
oráculo nenhum: cada parte observa o próprio poder de compra realizado
no trimestre e decide ficar, renegociar pela taxa liquidada ou sair a
par. A ambiguidade de nível de μ (a = 1%/ano no cenário central
herdado) só fica travada no primeiro trimestre; depois a taxa já
incorpora a deriva média realizada e o resíduo é a divergência D/2
entre a cesta da parte e a média do mercado (D = 0,50%/ano no central
herdado da C-DERIVA-3), mais prêmio de variância (σ = 2%/ano, γ = 2) e
custo de reajuste declarado (0,005% do principal por reajuste).

Alternativas rejeitadas com número: cláusula 50/50 indexada a índice
interno = 0,631%/ano dependendo de medir μ com erro de 0,25%/ano que a
C-DERIVA-3 não sustentou (erro central do índice: 1,050%/ano);
cesta-como-definição apaga D/2 por definição, mas troca a tese ("sem
cesta como alvo") por governança de cesta = política monetária sem
desenho, com o custo de computar/defender o índice.

## Critério pré-registrado (antes de rodar, no docstring do script)

Cenário central herdado: a = 1%/ano, σ = 2%/ano, γ = 2, D = 0,50%/ano,
T = 5 anos, τ = 90 dias. PASSOU se todos: (i) comp média ≤ spread
0,366%/ano e redução ≥ 60% vs 1,020%/ano; (ii) custo ao sistema em
f = 30,8% de Q ≤ resíduo a 100×P (0,109% de Q/ano) e teto subsidiado a
38×P ≥ 10% de Q; (iii) conservação exata no ledger (soma zero, fundo
nunca negativo, subsídio ≤ resíduo) em μ = −1%, 0, +1%/ano e com
excedente pagando prêmio; (iv) saída máxima/mês (f/3) ≤ share
emprestado mínimo da condição de adoção (27,11% de Q); (v) Monte Carlo
confere a fórmula em ≤ 0,05 p.p./ano.

Primeira execução reprovou no item (v) por bug no Monte Carlo (faltava
o log do equivalente certo: −19,673%/ano). Corrigida a fórmula, sem
tocar critério nem desenho, a segunda execução passou nos 5 itens.

## Números executados (`simulator/c_deriva_fechamento.py`, exit 0)

| Desenho | comp/ano | gap/ano |
|---|---|---|
| Sem desenho (C-DERIVA-1) | 1,020% | 2,040% |
| Cláusula 50/50 com índice (C-DERIVA-2) | 0,631% | 1,263% |
| Índice interno como âncora (C-DERIVA-3, erro) | 1,050% | — |
| **CRTP rolante T=5, τ=90d** | **0,328%** | **0,635%** |

- Redução da comp de 67,9% vs 1,020%/ano; Monte Carlo (200 mil,
  semente fixa, pior caso μ = −1% e subcompensação D/2): 0,329%/ano vs
  analítico 0,328%/ano.
- Sensibilidade da comp: T=1 ano 0,477%; T=3 0,352%; T=5 0,328%;
  T=10 0,309%/ano. τ=30d 0,343%; 90d 0,328%; 180d 0,354%; 365d
  0,425%/ano. D=0,10%/ano 0,138%; D=0,50% 0,328%; D=1,00% 0,565%;
  D=2,00% 1,040%/ano. Sem aprendizado da taxa: volta a 1,040%/ano
  (condição declarada).
- Limiares para comp ≤ spread no central: D ≤ 0,583%/ano; custo de
  reajuste ≤ 0,015%/reajuste; ≤ ~1,03 salto de regime de μ em 5 anos.

## Quem paga (conservação executada por assert)

- Sistema subsidia só até o resíduo livre: teto de estoque denominado
  subsidiado f_max = 13,1% de Q a 38×P (resíduo 0,043% de Q/ano) e
  33,3% de Q a 100×P (resíduo 0,109%). Estoque de referência de 30,8%
  de Q custa 0,101% de Q/ano, dentro do resíduo a 100×P.
- Acima do teto, quem denomina longo paga prêmio explícito de
  0,328%/ano sobre o excedente ao fundo de deriva (metade credor,
  metade devedor no ledger); o fundo paga a compensação até o saldo e
  nunca fica negativo. VOL/sNIV/tomador não pagam deriva.
- Ledger simulado por 5 anos: soma das contas ~1e-15 (zero) em
  μ = −1%, 0, +1%/ano com f = 30,8% a 100×P, e também com f = 60% de Q
  a 38×P (subsídio máximo 0,043% de Q/ano, prêmio cobrindo o
  excedente acima de 13,1% de Q). Fundo final zero nos cenários
  (entradas = pagamentos por construção do teto/prêmio).
- Corrida: saída máxima de 10,3% de Q/mês no estoque de referência,
  abaixo dos 27,11% de Q de share emprestado mínimo já exigidos pela
  condição de adoção (fatia 09).

## Limite pós-v1.0 declarado (não trava)

Isto não prova estabilidade de poder de compra por década, nem D real,
aprendizado real da taxa de mercado, custo real de reajuste, saltos de
regime de μ ou demanda por denominação longa — só uso real mede, e os
limiares acima dizem exatamente o que os dados reais teriam de atingir.
Acima dos limiares, teto/prêmio se ajusta e o sistema segue sem pagar
além do resíduo: o custo da deriva vira preço explícito de quem
denomina, nunca ameaça ao ledger nem espera de 60 meses. A fatia 08
fecha como regra executável + condição quantificada + limite declarado,
no mesmo padrão das fatias 09/10.

## Arquivos alterados

- Novo: `simulator/c_deriva_fechamento.py` (executado, exit 0).
- `SPEC-v1.md`: adendo de 2026-12-17 (fechamento da
  fatia 08), superando buraco nº 3, item 3 da emenda v1.1 e limite A12
  por changelog, sem reescrita silenciosa.
- `simulator/params_v1.py`: parâmetros `deriva_*` (τ=90d, comp
  0,328%/ano, tetos 13,1%/33,3% de Q, D máximo 0,583%/ano) com origem
  e cenário declarado; buraco da deriva atualizado para limite pós-v1.0.
- Este arquivo de evidência.
- Regressão: `python3 run_tests.py` = 58/58 testes passando (a suíte
  cresceu de 51 para 58 por frentes paralelas; nenhum teste quebrado
  por esta frente). Núcleo do simulador não foi tocado.

## Adendo adversarial (2026-12-17, verificação independente)

O ledger acima prova o **teto de subsídio e a conservação das contas
modeladas**, não quem paga a compensação inteira: se a taxa reajustada
já compensou o credor, quem paga é o devedor via taxa maior — e esse
fluxo não está no ledger; se não compensou, a perda de poder de compra
não está modelada. Comp é prêmio de ambiguidade ex-ante; pagá-la em
caixa todo ano, qualquer que seja μ, sobrecompensa o credor (sonda:
μ=−1%/ano, f=30,8% a 100×P, 5 anos → credor +9,15, sistema −10,80,
Q=2.142). Aprendizado de 50% da taxa → comp 0,684%/ano; 2 saltos de
regime → 0,403%/ano, acima do spread. A fatia fecha como **regra
condicional quantificada com hipótese nomeada**, não mecanismo
demonstrado; modelar o fluxo do devedor é pauta pós-v1.0.
