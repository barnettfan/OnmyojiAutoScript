from module.logger import logger
from tasks.Component.GeneralBattle.config_general_battle import GeneralBattleConfig
from tasks.Component.GeneralBattle.general_battle import BattleAction, BattleContext, GeneralBattle
from tasks.SixRealms.common import SixRealmsCommon
from tasks.SixRealms.page import handle_sr_confirm_tip
import tasks.SixRealms.authentic_temple.page as pages


class BaseAuthenticTemple(GeneralBattle, SixRealmsCommon):
    """净佛刹的通用战斗处理。"""

    def before_run(self):
        """接入六道通用的战斗、结算和奖励识别规则。"""
        pages.page_battle = self.navigator.resolve_page(pages.page_battle)
        pages.page_battle.recognizer = pages.any_of(self.I_BOSS_SKIP, pages.page_battle.recognizer)
        pages.page_battle_result = self.navigator.resolve_page(pages.page_battle_result)
        pages.page_battle_result.recognizer = pages.any_of(
            self.I_BOSS_BATTLE_AGAIN,
            self.I_BOSS_BATTLE_GIVEUP,
            self.I_AT_SELECT_4,
            self.I_UI_CONFIRM_SAMLL,
            pages.page_battle_result.recognizer,
        )
        pages.page_reward = self.navigator.resolve_page(pages.page_reward)
        pages.page_reward.recognizer = pages.any_of(
            self.I_COIN,
            self.I_SR_DOUBLE_REWARD_USE,
            self.I_BOSS_GET_EXP,
            self.I_AT_BOSS_SHARE,
            self.I_BOSS_SHUTU,
            self.I_MS_SKILL_UNLOCK,
            pages.page_reward.recognizer,
        )

    def _handle_result(self, context: BattleContext, config: GeneralBattleConfig) -> BattleAction:
        """处理战败确认，并在结算时无条件选择万相之赐。"""
        context.reward_no_battle_ts = None
        if self.appear(self.I_BOSS_BATTLE_GIVEUP):
            context.is_win = False
            self.click(self.I_BOSS_BATTLE_GIVEUP, interval=0.8)
            return BattleAction.CONTINUE
        if self.appear(self.I_UI_CONFIRM_SAMLL):
            self.click(self.I_UI_CONFIRM_SAMLL, interval=0.8)
            return BattleAction.CONTINUE
        if self.appear_then_click(self.I_AT_SELECT_4, interval=1):
            context.is_win = True
            return BattleAction.CONTINUE
        return BattleAction.CONTINUE

    def _handle_reward(self, context: BattleContext, config: GeneralBattleConfig) -> BattleAction:
        """复用孔雀国的奖励弹窗、双倍奖励和结算收尾逻辑。"""
        context.reward_no_battle_ts = None
        if handle_sr_confirm_tip(self):
            return BattleAction.CONTINUE
        if self.appear(self.I_BOSS_SHUTU):
            context.is_win = True
        if context.is_win and self.appear_then_click(self.I_SR_DOUBLE_REWARD_USE, interval=1.5):
            return BattleAction.CONTINUE
        if not context.is_win and self.appear_then_click(self.I_SR_DOUBLE_REWARD_CANCEL, interval=1.5):
            return BattleAction.CONTINUE
        self.click(pages.reward_random_click(), interval=1.2)
        if context.last_page != pages.page_reward:
            self.device.click_record_clear()
        return BattleAction.CONTINUE
