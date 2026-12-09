import time
from typing import Callable

from module.base.timer import Timer
from module.exception import TaskEnd
from module.logger import logger
from tasks.SixRealms.authentic_temple.base_authentic_temple import BaseAuthenticTemple
import tasks.SixRealms.authentic_temple.page as pages


class AuthenticTemple(BaseAuthenticTemple):
    """净佛刹：固定优先级选岛，战后选择万相之赐。"""

    def _default_detect_categories(self) -> set[str]:
        categories = super()._default_detect_categories()
        categories.add("six_realms")
        categories.add("authentic_temple")
        return categories

    @property
    def at_page_handle_dict(self) -> dict[pages.Page, Callable]:
        return {
            pages.page_pure_buddha_realm: self.run_on_at,
            pages.page_at_prepare: lambda: self.goto_page(pages.page_at_main),
            pages.page_at_main: self.run_on_at_main,
            pages.page_at_store_land: lambda: self.goto_page(pages.page_at_main),
            pages.page_at_mystery_land: lambda: self.goto_page(pages.page_at_main),
            pages.page_at_bloom_land: lambda: self.goto_page(pages.page_at_main),
            pages.page_at_chaos_land: self.run_on_at_chaos,
            pages.page_at_battle_land: self.run_on_at_battle,
            pages.page_at_challenge: self.run_on_at_challenge,
            pages.page_at_map: lambda: self.goto_page(pages.page_at_main),
            pages.page_at_exit: lambda: self.click(pages.random_click(ltrb=(True, False, False, False)), interval=1.2),
            pages.page_sr_prepare_exit: lambda: self.goto_page(pages.page_at_prepare),
            pages.page_battle_prepare: self.run_on_at_challenge,
            pages.page_battle: self.run_on_at_challenge,
            pages.page_battle_result: self.run_on_at_challenge,
            pages.page_reward: lambda: self.click(pages.reward_random_click(), interval=1.2),
        }

    def run(self):
        self.before_run()
        logger.hr('Authentic Temple', 1)
        while True:
            self.screenshot()
            current_page = self.get_current_page()
            if current_page is None:
                time.sleep(0.5)
                continue
            handle = self.at_page_handle_dict.get(current_page)
            if handle is None:
                self.goto_page(pages.page_pure_buddha_realm)
                continue
            try:
                handle()
            except TaskEnd:
                break
        logger.info('Authentic Temple task ended')

    def run_on_at(self):
        """净佛刹玩法入口。"""
        if self.appear_then_click(self.I_AT_CONTINUE, interval=1):
            return
        self.appear_then_click(self.I_AT_START, interval=1)

    def run_on_at_main(self):
        """优先 Boss；否则固定按商店、神秘、淬炼、战斗、混沌选岛。"""
        if self.appear(self.I_AT_BOSS_PREPARE) and self.appear(self.I_AT_BOSS_UNLOCK) and \
                self.enter_at_boss_battle():
            logger.info('Start Authentic Temple boss battle')
            self.run_general_battle(battle_key='boss', exit_matcher=pages.page_pure_buddha_realm)
            raise TaskEnd

        islands = [
            self.I_AT_LAND_STORE,
            self.I_AT_LAND_MYSTERY,
            self.I_AT_LAND_BLOOM,
            self.I_AT_LAND_FIRE,
            self.I_AT_LAND_CHAOS,
        ]
        self.choose_and_enter_island(islands)

    def enter_at_boss_battle(self) -> bool:
        """Boss 队伍可用时，直接点击挑战进入战斗。

        ``I_AT_BOSS_UNLOCK`` 是净佛刹 Boss 页面中持续显示的队伍状态图标，
        只用作进入挑战的前置识别，不能沿用通用流程点击至其消失。
        """
        self.device.stuck_record_clear()
        timeout_timer = Timer(12).start()
        while not timeout_timer.reached():
            self.screenshot()
            if self.get_current_page() in (
                    pages.page_battle_prepare, pages.page_battle, pages.page_battle_result):
                return True
            self.appear_then_click(self.I_AT_BOSS_FIRE, interval=0.8)
        return False

    def run_on_at_challenge(self):
        if self.enter_battle(self.I_AT_BATTLE_FIRE):
            self.run_general_battle(battle_key='normal', exit_matcher=pages.page_at_main)

    def run_on_at_chaos(self):
        """有宝箱则返回；否则按孔雀国逻辑点击中间精英怪进入战斗。"""
        logger.hr('chaos land')
        if self.appear(self.I_AT_CHAOS_BOX):
            logger.info('Do not get box')
            self.goto_page(pages.page_at_main)
            return
        self.ui_click(self.C_NPC_FIRE_CENTER, self.I_AT_BATTLE_FIRE, interval=0.8)
        if self.enter_battle(self.I_AT_BATTLE_FIRE):
            logger.info('Start elite battle')
            self.run_general_battle(battle_key='elite', exit_matcher=pages.page_at_main)

    def run_on_at_battle(self):
        """点击右侧普通怪进入挑战。"""
        logger.hr('fire land')
        self.ui_click(self.C_NPC_FIRE_RIGHT, self.I_AT_BATTLE_FIRE, interval=0.8)
        if self.enter_battle(self.I_AT_BATTLE_FIRE):
            logger.info('Start normal battle')
            self.run_general_battle(battle_key='normal', exit_matcher=pages.page_at_main)
