"""Regression checks for the imported 0.0.816 shared DraftDuel strategy."""

import unittest

from tasks.DraftDuel.strategy import lineup
from tasks.DraftDuel.strategy import shared_policy_0816 as policy


class SharedPolicy0816Tests(unittest.TestCase):
    def test_all_shared_cards_and_aliases_are_loaded(self):
        self.assertEqual(len(policy.CARDS), 238)
        self.assertEqual(policy.tier('歌留多'), 'T0')
        self.assertEqual(policy.preferred_soul('歌留多'), '海月火玉')
        self.assertEqual(policy.card('莹草').tier, 'T1')
        self.assertEqual(policy.card('晨辉惠比寿').tier, 'T1')
        self.assertIn('神酿星熊童子', lineup.CATALOG)

    def test_shared_tier_beats_retired_catalogue_tier_for_pick(self):
        pick = lineup.choose_pick(['歌留多', '凤凰火'])
        self.assertEqual(pick.name, '歌留多')
        self.assertIn('0.0.816 分享包：T0', pick.reasons[0])

    def test_summon_and_fire_realm_are_hard_conflicts(self):
        self.assertEqual(policy.hard_conflict(('千姬', '猫川')), '召唤物占格冲突')
        self.assertEqual(policy.hard_conflict(('辉夜姬', '因幡辉夜姬')), '双火幻境互顶')

    def test_joint_planner_avoids_shared_summon_conflict(self):
        own = ['千姬', '歌留多', '不见岳', '鬼童丸', '神无月']
        mate = ['猫川', '化鲸', '流光追月神', '山风', '聆海金鱼姬']
        left, right = lineup.plan_duel_lineup(own, mate)
        self.assertFalse({'千姬', '猫川'} <= set((*left, *right)))
        self.assertIsNone(policy.hard_conflict((*left, *right)))

    def test_joint_offer_uses_actual_shared_pool(self):
        own_pick, mate_pick = lineup.choose_joint_pick(
            ['千姬', '歌留多', '凤凰火'], ['猫川', '化鲸', '妖狐'],
            own=('不见岳',), mate=('流光追月神',),
        )
        self.assertNotEqual({own_pick.name, mate_pick.name}, {'千姬', '猫川'})
        self.assertTrue(set((own_pick.name, mate_pick.name)) <=
                        {'千姬', '歌留多', '凤凰火', '猫川', '化鲸', '妖狐'})


if __name__ == '__main__':
    unittest.main()
