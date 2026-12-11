from tasks.GameUi.action import sequence
from tasks.GameUi.default_pages import (
    page_battle,
    page_battle_prepare,
    page_battle_result,
    page_reward,
    random_click,
    reward_random_click,
)
from tasks.GameUi.matcher import all_of, any_of, not_
from tasks.GameUi.page_definition import Page
from tasks.GlobalGame.assets import GlobalGameAssets
from tasks.SixRealms.assets import SixRealmsAssets
from tasks.SixRealms.page import handle_sr_confirm, page_pure_buddha_realm, page_sr_prepare_exit


# 净佛刹主界面；Boss 备战画面也归入此状态，由任务主流程优先处理。
page_at_main = Page(any_of(SixRealmsAssets.I_AT_CHECK_MAIN, SixRealmsAssets.I_AT_BOSS_PREPARE),
                    category="authentic_temple", priority=25)

# 净佛刹开局准备。依次开始、确认、选择破邪弓和开局的大妖威势。
page_at_prepare = Page(any_of(
    SixRealmsAssets.I_AT_START_CONFIRM,
    SixRealmsAssets.I_AT_START_CONFIRM2,
    SixRealmsAssets.I_AT_START_TWO_SKILL,
    SixRealmsAssets.I_AT_START_SELECT_3,
))
page_at_prepare.connect(
    page_at_main,
    sequence(
        SixRealmsAssets.I_AT_START_CONFIRM,
        SixRealmsAssets.I_AT_START_CONFIRM2,
        SixRealmsAssets.I_AT_START_TWO_SKILL,
        SixRealmsAssets.I_AT_START_SELECT_3,
        success_index=3,
    ),
    key="page_at_prepare->page_at_main",
)

# 挑战按钮所在的战斗确认页。
page_at_challenge = Page(SixRealmsAssets.I_AT_BATTLE_FIRE, category="authentic_temple", priority=25)

# 宁息商店。当前策略只需识别进入后的页面并点击退出。
page_at_store_land = Page(SixRealmsAssets.I_AT_STORE_EXIT, category="authentic_temple")
page_at_store_land.connect(page_at_main, SixRealmsAssets.I_AT_STORE_EXIT,
                            key="page_at_store_land->page_at_main")
page_at_main.connect(page_at_store_land, SixRealmsAssets.I_AT_LAND_STORE,
                     key="page_at_main->page_at_store_land")

# 神秘之屿。可能直接出现“仿造”，也可能先落到通用的货币/购买界面；
# 后者与淬炼之岛共用右上角货币标志，必须先排除淬炼之岛。
page_at_mystery_land = Page(any_of(
    SixRealmsAssets.I_AT_MYSTERY_IMITATE,
    all_of(
        SixRealmsAssets.I_MISTERY_COIN_RIGHT_TOP,
        not_(SixRealmsAssets.I_AT_BLOOM_EXIT),
    ),
), category="authentic_temple")
page_at_mystery_land.connect(page_at_main, GlobalGameAssets.I_UI_BACK_BLUE,
                             key="page_at_mystery_land->page_at_main")
page_at_main.connect(page_at_mystery_land, SixRealmsAssets.I_AT_LAND_MYSTERY,
                     key="page_at_main->page_at_mystery_land")

# 淬炼之岛。
page_at_bloom_land = Page(SixRealmsAssets.I_AT_BLOOM_EXIT, category="authentic_temple")
page_at_bloom_land.connect(page_at_main, SixRealmsAssets.I_AT_BLOOM_EXIT,
                           key="page_at_bloom_land->page_at_main")
page_at_main.connect(page_at_bloom_land, SixRealmsAssets.I_AT_LAND_BLOOM,
                     key="page_at_main->page_at_bloom_land")

# 混沌之屿。精英状态没有宝箱或退出按钮，需以精英标志作为页面锚点。
page_at_chaos_land = Page(any_of(
    SixRealmsAssets.I_AT_CHAOS_BOX,
    SixRealmsAssets.I_AT_CHAOS_EXIT,
    SixRealmsAssets.I_AT_CHAOS_ELITE_FLAG,
),
                          category="authentic_temple")
page_at_chaos_land.connect(page_at_main, SixRealmsAssets.I_AT_CHAOS_EXIT,
                           key="page_at_chaos_land->page_at_main")
page_at_chaos_land.connect(page_at_challenge, SixRealmsAssets.C_NPC_FIRE_CENTER,
                           key="page_at_chaos_land->page_at_challenge")
page_at_main.connect(page_at_chaos_land, SixRealmsAssets.I_AT_LAND_CHAOS,
                     key="page_at_main->page_at_chaos_land")

# 鏖战之岛及其挑战确认页。普通怪物同样复用六道通用的右侧怪物点击区域。
page_at_battle_land = Page(SixRealmsAssets.I_AT_BATTLE_COMMON, category="authentic_temple")
page_at_battle_land.connect(page_at_challenge, SixRealmsAssets.C_NPC_FIRE_RIGHT,
                            key="page_at_battle_land->page_at_challenge")
page_at_challenge.connect(page_at_battle_land, GlobalGameAssets.I_UI_BACK_BLUE,
                          key="page_at_challenge->page_at_battle_land")
page_at_challenge.connect(page_at_chaos_land, GlobalGameAssets.I_UI_BACK_BLUE,
                          key="page_at_challenge->page_at_chaos_land")
page_at_main.connect(page_at_battle_land, SixRealmsAssets.I_AT_LAND_FIRE,
                     key="page_at_main->page_at_battle_land")

# 右上角地图/岛屿列表。
page_at_map = Page(SixRealmsAssets.I_AT_CHECK_MAP, category="authentic_temple")
page_at_map.connect(page_at_main, GlobalGameAssets.I_UI_BACK_BLUE, key="page_at_map->page_at_main")

# 主界面退出确认页。
page_at_exit = Page(SixRealmsAssets.I_AT_EXIT_MAIN, category="authentic_temple", priority=88)
page_at_exit.connect(page_pure_buddha_realm, SixRealmsAssets.I_AT_EXIT_MAIN,
                     key="page_at_exit->page_pure_buddha_realm")
page_at_exit.connect(page_at_main, random_click(ltrb=(True, True, True, True)),
                     key="page_at_exit->page_at_main")
page_at_exit.connect(page_at_store_land, random_click(ltrb=(True, True, True, True)),
                     key="page_at_exit->page_at_store_land")
page_at_exit.connect(page_at_mystery_land, random_click(ltrb=(True, True, True, True)),
                     key="page_at_exit->page_at_mystery_land")
page_at_exit.connect(page_at_bloom_land, random_click(ltrb=(True, True, True, True)),
                     key="page_at_exit->page_at_bloom_land")
page_at_exit.connect(page_at_chaos_land, random_click(ltrb=(True, True, True, True)),
                     key="page_at_exit->page_at_chaos_land")
page_at_exit.connect(page_at_battle_land, random_click(ltrb=(True, True, True, True)),
                     key="page_at_exit->page_at_battle_land")
page_at_main.connect(page_at_exit, GlobalGameAssets.I_UI_BACK_BLUE, key="page_at_main->page_at_exit")
page_at_battle_land.connect(page_at_exit, GlobalGameAssets.I_UI_BACK_BLUE,
                            key="page_at_battle_land->page_at_exit")

# 从开局准备页退出，以及关闭“是否退出准备”的弹窗。
page_sr_prepare_exit.connect(page_pure_buddha_realm, handle_sr_confirm,
                             key="page_sr_prepare_exit->page_pure_buddha_realm")
page_sr_prepare_exit.connect(page_at_prepare, GlobalGameAssets.I_UI_CANCEL,
                             key="page_sr_prepare_exit->page_at_prepare")
page_at_prepare.connect(page_sr_prepare_exit, GlobalGameAssets.I_UI_BACK_BLUE,
                        key="page_at_prepare->page_sr_prepare_exit")
page_sr_prepare_exit.add_enter_failure_hooks(GlobalGameAssets.I_UI_BACK_BLUE)

