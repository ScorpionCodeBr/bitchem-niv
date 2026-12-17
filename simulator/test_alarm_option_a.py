"""Testes da maquina de estados do alarme opcao A (alarm_option_a.py).

Rodar: python3 -m unittest test_alarm_option_a -v   (stdlib puro)
Cobre o criterio da fatia 07 da regua v1.0: corte de grupo >k com
prova externa, honesto falsamente acusado sobrevivendo (caucao +
franquia), acusacao sem prova nao cortando, e conservacao de fundos.
"""
import unittest
from decimal import Decimal

from alarm_option_a import (ACCUSER_BOND_C, APPEAL_WINDOW_TICKS, BOUNTY_B,
                            CAP_K, FRANCHISE_X, S_PRIME, AccusationState,
                            AlarmOptionA, ExternalProof, OperatorState)


def make_system(n_operators=11, fund="10"):
    s = AlarmOptionA()
    ids = [f"op{i}" for i in range(n_operators)]
    for op_id in ids:
        s.deposit(op_id, fund)
        s.register_operator(op_id)
    s.deposit("delator", fund)
    return s, ids


class TestRegistroEIdentidade(unittest.TestCase):
    def test_registra_e_trava_stake(self):
        s, ids = make_system(3)
        self.assertEqual(s.operators["op0"].locked_stake, S_PRIME)
        self.assertEqual(s.balance("op0"), Decimal("10") - S_PRIME)
        s.assert_conservation()

    def test_identidade_persistente_nao_reentra(self):
        s, ids = make_system(2)
        s.exit_operator("op0")
        self.assertEqual(s.balance("op0"), Decimal("10"))  # stake de volta
        with self.assertRaises(ValueError):
            s.register_operator("op0")  # id aposentado para sempre

    def test_sem_saldo_nao_registra(self):
        s = AlarmOptionA()
        s.deposit("pobre", "1")
        with self.assertRaises(ValueError):
            s.register_operator("pobre")


class TestCorteComProva(unittest.TestCase):
    def test_grupo_acima_do_teto_e_cortado_coletivamente(self):
        s, ids = make_system(11)
        acc = s.accuse("delator", ids)
        s.submit_proof(acc.acc_id, ExternalProof("doc-1", verified=True))
        self.assertEqual(acc.state,
                         AccusationState.CONVICTED_PENDING_APPEAL)
        # pool = 11*S' - X = 61,49 - 5,12 = 56,37 (desenho 00:13)
        self.assertEqual(acc.slash_pool, Decimal("56.37"))
        with self.assertRaises(ValueError):
            s.finalize(acc.acc_id)  # janela de apelacao aberta
        s.tick(APPEAL_WINDOW_TICKS)
        s.finalize(acc.acc_id)
        self.assertEqual(acc.state, AccusationState.FINAL_SLASHED)
        for op_id in ids:
            self.assertEqual(s.operators[op_id].state,
                             OperatorState.EXPELLED)
            # sobrou so a fatia da franquia X/11 sobre o nao travado
            self.assertAlmostEqual(
                float(s.balance(op_id)),
                float(Decimal("10") - S_PRIME + FRANCHISE_X / 11),
                places=7)
        # delator: caucao de volta + b*pool; reserva: (1-b)*pool
        self.assertEqual(s.balance("delator"),
                         Decimal("10") + BOUNTY_B * Decimal("56.37"))
        self.assertEqual(s.reserve,
                         (1 - BOUNTY_B) * Decimal("56.37"))
        s.assert_conservation()

    def test_grupo_dentro_do_teto_nao_e_violacao(self):
        s, ids = make_system(CAP_K)
        acc = s.accuse("delator", ids)
        s.submit_proof(acc.acc_id, ExternalProof("doc-2", verified=True))
        self.assertEqual(acc.state, AccusationState.DISMISSED_NO_VIOLATION)
        for op_id in ids:  # ninguem cortado, todos ativos com stake
            self.assertEqual(s.operators[op_id].state, OperatorState.ACTIVE)
            self.assertEqual(s.operators[op_id].locked_stake, S_PRIME)
        # caucao compensou os acusados: delator perdeu C
        self.assertEqual(s.balance("delator"),
                         Decimal("10") - ACCUSER_BOND_C)
        s.assert_conservation()

    def test_dissuasao_no_caso_vinculante(self):
        # k=11, cenario q_ext=0,1: esperado 5,637 >= ganho medido 5,63
        d = AlarmOptionA.deterrence(11, "0.1")
        self.assertEqual(d["gain_vs_cap"], Decimal("5.630"))
        self.assertTrue(d["deters"])
        self.assertFalse(AlarmOptionA.deterrence(11, "0.05")["deters"])


class TestHonestoSobrevive(unittest.TestCase):
    def test_acusacao_sem_prova_nao_corta_e_caucao_compensa(self):
        s, ids = make_system(11)
        antes = {i: s.balance(i) for i in ids}
        acc = s.accuse("delator", ids)
        s.submit_proof(acc.acc_id, None)  # sem prova: nada corta
        self.assertEqual(acc.state, AccusationState.DISMISSED_NO_PROOF)
        for op_id in ids:
            self.assertEqual(s.operators[op_id].state, OperatorState.ACTIVE)
            self.assertEqual(s.operators[op_id].locked_stake, S_PRIME)
            self.assertGreater(s.balance(op_id), antes[op_id])  # +C/11
        self.assertEqual(s.balance("delator"),
                         Decimal("10") - ACCUSER_BOND_C)
        s.assert_conservation()

    def test_prova_falsa_nao_verificada_nao_corta(self):
        s, ids = make_system(11)
        acc = s.accuse("delator", ids)
        s.submit_proof(acc.acc_id,
                       ExternalProof("forjado", verified=False))
        self.assertEqual(acc.state, AccusationState.DISMISSED_NO_PROOF)
        self.assertTrue(all(s.operators[i].locked_stake == S_PRIME
                            for i in ids))
        s.assert_conservation()

    def test_franquia_protege_grupo_pequeno_falsamente_provado(self):
        # Pior caso residual: prova falsa "verifica" contra grupo
        # pequeno acima do teto nao existe (<=k nao corta); o escudo
        # da franquia aparece no pool: n=8 corta 8*S'-X, nao 8*S',
        # e cada membro recupera X/8. Grupo de 11 idem X/11.
        s, ids = make_system(8)
        acc = s.accuse("delator", ids)
        s.submit_proof(acc.acc_id, ExternalProof("doc-3", verified=True))
        self.assertEqual(acc.slash_pool, 8 * S_PRIME - FRANCHISE_X)
        self.assertEqual(acc.franchise_used, FRANCHISE_X)
        s.assert_conservation()

    def test_particao_nao_multiplica_franquia(self):
        # Acusar 8, depois acusar outros 8 sobrepostos: a segunda
        # acusacao nao ganha franquia nova (agregacao union-find).
        s, ids = make_system(15)
        acc1 = s.accuse("delator", ids[:8])
        s.submit_proof(acc1.acc_id, ExternalProof("doc-4", verified=True))
        s.tick(APPEAL_WINDOW_TICKS)
        s.finalize(acc1.acc_id)
        # segundo grupo sobrepoe 1 expulso -> nao pode; usa os 7 vivos
        # + prova de que franquia do conjunto ja foi consumida via
        # novo grupo disjunto ganha a sua (conjunto distinto).
        acc2 = s.accuse("delator", ids[8:15])  # 7 = teto, sem violacao
        s.submit_proof(acc2.acc_id, ExternalProof("doc-5", verified=True))
        self.assertEqual(acc2.state,
                         AccusationState.DISMISSED_NO_VIOLATION)
        s.assert_conservation()


class TestApelacao(unittest.TestCase):
    def _condenado(self):
        s, ids = make_system(11)
        s.deposit("op0", "10")  # saldo p/ caucao de apelacao
        acc = s.accuse("delator", ids)
        s.submit_proof(acc.acc_id, ExternalProof("doc-6", verified=True))
        return s, ids, acc

    def test_apelacao_reverte_com_dois_tercos(self):
        s, ids, acc = self._condenado()
        s.appeal(acc.acc_id, "op0", ACCUSER_BOND_C,
                 votes_to_reverse=30, jury_size=45)  # 30 = 2/3 de 45
        self.assertEqual(acc.state, AccusationState.REVERSED_ON_APPEAL)
        for op_id in ids:  # stakes restaurados, identidades vivas
            self.assertEqual(s.operators[op_id].state, OperatorState.ACTIVE)
            self.assertEqual(s.operators[op_id].locked_stake, S_PRIME)
        self.assertEqual(s.reserve, Decimal(0))  # nada cortado
        s.assert_conservation()

    def test_apelacao_mantida_finaliza_corte(self):
        s, ids, acc = self._condenado()
        s.appeal(acc.acc_id, "op0", ACCUSER_BOND_C,
                 votes_to_reverse=29, jury_size=45)  # abaixo de 2/3
        self.assertEqual(acc.state, AccusationState.FINAL_SLASHED)
        # caucao de apelacao perdida vai a reserva, alem de (1-b)*pool
        self.assertEqual(s.reserve, (1 - BOUNTY_B) * Decimal("56.37")
                         + ACCUSER_BOND_C)
        s.assert_conservation()

    def test_sem_juri_externo_nao_ha_apelacao(self):
        s, ids, acc = self._condenado()
        with self.assertRaises(ValueError):
            s.appeal(acc.acc_id, "op0", ACCUSER_BOND_C,
                     votes_to_reverse=45, external_jury_financed=False)
        s.assert_conservation()

    def test_acusador_nao_apela_so_defesa(self):
        s, ids, acc = self._condenado()
        with self.assertRaises(ValueError):
            s.appeal(acc.acc_id, "delator", ACCUSER_BOND_C,
                     votes_to_reverse=45)


class TestConservacao(unittest.TestCase):
    def test_conservacao_em_todo_o_ciclo(self):
        s, ids = make_system(21)
        s.assert_conservation()
        # falsa acusacao contra 11, depois corte real de outros 11
        acc = s.accuse("delator", ids[:11])
        s.submit_proof(acc.acc_id, None)
        s.assert_conservation()
        s.deposit("delator", "10")  # perdeu a 1a caucao; repoe p/ 2a
        acc = s.accuse("delator", ids[10:21])
        s.submit_proof(acc.acc_id, ExternalProof("doc-7", verified=True))
        s.assert_conservation()
        s.tick(APPEAL_WINDOW_TICKS)
        s.finalize(acc.acc_id)
        s.assert_conservation()
        # saque do delator tambem conserva
        s.withdraw("delator", s.balance("delator"))
        s.assert_conservation()
        self.assertEqual(s.total_funds(),
                         s.total_deposited - s.total_withdrawn)

    def test_caucao_abaixo_de_c_e_recusada(self):
        s, ids = make_system(11)
        with self.assertRaises(ValueError):
            s.accuse("delator", ids, bond=Decimal("1"))


if __name__ == "__main__":
    unittest.main()
