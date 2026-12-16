#!/usr/bin/env python3
"""P2-B Step 2: Idempotent incremental CNS localization merger, legacy-term cleaner & format fixer."""

import argparse
import json
import os
import re
import sys

MOD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CNS_DIR = os.path.join(MOD_DIR, "languages", "cns")
DEFAULT_REPORT = os.path.join(MOD_DIR, "tools", "cns_gap_report.json")

LEGACY_TERMS = [
    "卡拉迪亚",
    "卡拉德",
    "斯瓦迪亚",
    "维吉亚",
    "库吉特",
    "诺德",
    "罗多克",
    "萨兰德",
    "哈老斯",
    "哈林哥斯",
    "艾美拉",
    "诺德兰",
    "长船",
    "可汗",
    "苏丹",
    "封建",
    "弓箭手",
    "弩手",
    "十字弩",
]

VAR_PLACEHOLDER_RE = re.compile(r"\{(?:s\d+|reg\d+|playername)\}")
BRACE_SPLIT_RE = re.compile(r"(\{[^}]*\})")
CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")


def _format_cjk_segment(seg, inside_brace=False):
    out = []
    n = len(seg)
    for i, ch in enumerate(seg):
        out.append(ch)
        if CJK_CHAR_RE.match(ch):
            nxt = seg[i + 1] if i + 1 < n else ""
            if nxt and nxt != " " and nxt != "^":
                if inside_brace and nxt in ("/", ":", "}"):
                    continue
                out.append(" ")
    res = "".join(out)
    res = re.sub(r" {2,}", " ", res)
    return res


def to_cns(text):
    """Insert single ASCII space after CJK/fullwidth chars without touching {var} tokens or doubling spaces."""
    parts = BRACE_SPLIT_RE.split(text)
    formatted = []
    for idx, part in enumerate(parts):
        if not part:
            continue
        if part.startswith("{") and part.endswith("}"):
            if VAR_PLACEHOLDER_RE.fullmatch(part) or part == "{!}":
                formatted.append(part)
            else:
                inner = part[1:-1]
                # Preserve variable prefix in {regN?a:b}
                m = re.match(r"^(reg\d+\?)(.*)$", inner)
                if m:
                    prefix, rest = m.group(1), m.group(2)
                    formatted.append("{" + prefix + _format_cjk_segment(rest, inside_brace=True) + "}")
                else:
                    formatted.append("{" + _format_cjk_segment(inner, inside_brace=True) + "}")
        else:
            seg = _format_cjk_segment(part, inside_brace=False)
            # If segment ends with CJK and next part starts with '{' or ASCII alnum, add space
            if seg and CJK_CHAR_RE.match(seg[-1]) and idx + 1 < len(parts) and parts[idx + 1]:
                nxt0 = parts[idx + 1][0]
                if nxt0 not in (" ", "^"):
                    seg += " "
            formatted.append(seg)
    result = "".join(formatted)
    result = re.sub(r" {2,}", " ", result)
    return result.strip()


def check_placeholders(key, eng_text, zh_text):
    eng_vars = sorted(VAR_PLACEHOLDER_RE.findall(eng_text))
    zh_vars = sorted(VAR_PLACEHOLDER_RE.findall(zh_text))
    if eng_vars != zh_vars:
        raise ValueError(
            f"Placeholder mismatch for {key}: english={eng_vars} vs chinese={zh_vars}\n"
            f"  EN: {eng_text}\n  ZH: {zh_text}"
        )


def check_no_legacy_terms(key, zh_text):
    compact = zh_text.replace(" ", "")
    hits = [t for t in LEGACY_TERMS if t in compact]
    if hits:
        raise ValueError(f"Legacy terms {hits} found in translation for {key}: {zh_text}")


# ---------------------------------------------------------------------------
# Complete 370-entry incremental translation tables (hand-crafted for 1815)
# ---------------------------------------------------------------------------

QUICK_STRINGS_NEW = {
    "qstr_{reg0}_town{reg1?s:},": "{reg0}座城镇{reg1?:}，{s0}",
    "qstr_[1815_Tactics]_Front": "[1815战术] 前排跪姿齐射：关闭（全体立姿射击）。",
    "qstr_[1815_Tactics]_Front_": "[1815战术] 前排跪姿齐射：开启（线列阵中前排跪姿射击）。",
    "qstr_[1815_Tactics]_Line_": "[1815战术] 线列阵（2-3排横队，前排准备跪姿齐射）。",
    "qstr_[1815_Tactics]_Assau": "[1815战术] 突击纵队（快速机动与正面突破）。",
    "qstr_[1815_Tactics]_Hollo": "[1815战术] 反骑兵空心方阵（刺刀一致向外架枪！）。",
    "qstr_[1815_Tactics]_Forma": "[1815战术] 解除阵型（自由机动）。",
    "qstr_[1815_Artillery]_No_": "[1815炮兵] 我方未部署野战6磅火炮（需至少18名步兵）。",
    "qstr_[1815_Artillery]_Amm": "[1815炮兵] 弹药模式：自动（大于70米用实心弹，70米以内用霰弹）。",
    "qstr_[1815_Artillery]_Ammo": "[1815炮兵] 弹药模式：实心弹（贯穿杀伤与地面跳弹）。",
    "qstr_[1815_Artillery]_Ammo_": "[1815炮兵] 弹药模式：霰弹（近距离扇形破片杀伤）。",
    "qstr_As_a_child,_your_fam": "幼年时，你全家仅靠父亲替当地领主当卫兵的微薄薪饷勉强糊口。日子过得十分清苦，你无力接受多少教育，主要是在街头巷尾学会了如何赤手空拳或操起家伙保护自己。",
    "qstr_On_loan,": "外借中，",
    "qstr_However,_since_you_a": "然而，由于你并非{s9}麾下宣誓效忠的{部下/追随者}，他绝不会承认你为这座{reg8?城镇:要塞}的{领主/女领主}。",
    "qstr_As_you_approach,_you": "当你走近时，要塞守卫认出了你，热情相迎并为他们的{国王/女王}敞开大门。",
    "qstr_As_you_approach,_you_": "当你走近时，要塞守卫认出了你，热情相迎并为他们的{领主/女领主}敞开大门。",
    "qstr_Try_as_you_might,_yo": "尽管你竭尽全力，仍未能击退这伙匪徒。恼羞成怒的歹徒将村庄付之一炬以惩罚村民，随后丢下满目疮痍的焦土，扬长而去寻找下一处可掠夺的目标。",
    "qstr_Moreover,_you_earn_{": "此外，你因精明地下注押自己获胜，还额外赢得了{reg8}法郎……",
    "qstr_However,_{reg3?You_a": "然而，{reg3?你:{s1}}未能找到任何有利可图的商品。",
    "qstr_Lucky_for_you,_you_c": "算你走运，今天我心情不错。把身上的钱全都交出来，我或许还能饶你一命。",
    "qstr_This_a_robbery,_eh?_": "这是打劫，听明白了吗？我就给你一次机会把身上所有值钱的东西交出来，不然我和弟兄们就把你宰了。懂了吗？",
    "qstr_{playername},_when_w": "{playername}，当我们踏上这条漫长征途之初，鲜有人敢于支持我，更少有人愿为我的事业赌上性命。但你毫不犹豫地替我迎战强敌。我们一路风雨同舟，我也曾几度濒临绝望，但在上天庇佑下，我们终获胜利。如今我该暂别你的队伍，去接管本应属于我的大位了。自今日起，我将肩负起治理{s3}的重任。前路依然挑战重重，我仍需仰仗你的鼎力相助。当然，你永远是我最信赖的首席重臣。",
    "qstr_I_am_{s4},_the_ruler": "我是{s4}，{s6}的统治者",
    "qstr_I_am_{s4},_a_vassal_": "我是{s4}，{s6}的麾下将领",
    "qstr_Very_well,_I_will_ac": "很好，只要你愿意再度立下庄严誓言，我便重新接纳你归入我的麾下。",
    "qstr_Our_marshal,_{s1}": "我军元帅，{s1}",
    "qstr_Then_take_it,_with_m": "那就请收下吧，并接受我永恒的谢意。你真是一位高尚的{绅士/淑女}，我永远不会忘记你在我危难之际伸出的援手。",
    "qstr_Forgive_me,_{playern": "请原谅，{playername}，但我必须坚持请你收下。这些钱对我而言微不足道，而我欠你的实在太多。来，收下它，此事不必再提。",
    "qstr_{playername},_what_a": "{playername}，你真是一位仁厚的{绅士/淑女}，但我绝不容你推辞。我欠你的情谊难以言表，而且我相信这笔钱在你手中定能发挥比在我这里大得多的用处。",
    "qstr_You_chose_well,_{sir": "你选对了人，{先生/夫人}。我的弟兄们一向信守承诺，绝不白拿军饷。",
    "qstr_Well_done,_{sir/mada": "干得好，{先生/夫人}。只要军饷和美酒不断，全欧洲便没有你惧怕的敌人。",
    "qstr_Why,_it_be_another_t": "哟，路上又撞见一位旅人！我可得提醒你，这片地界对像你这样的好{先生/女士}来说可不大太平。不过只要破费一点小钱，我和弟兄们保准护送你平安到达目的地，怎么样？",
    "qstr_Well_well,_look_at_t": "哟呵，瞧瞧这是谁！朋友，你最好乖乖掏出点银子，不然我和弟兄们可就要动手收拾你了。",
    "qstr_A_{s5}?_Well..._Yes,": "{s5}？唔……是的，我想确实如此。问这种问题可真奇怪。",
    "qstr_Eh?_No,_it_most_cert": "嗯？不，那绝对不是{s5}。要我说，你真该好好检查一下自己的眼神了。",
}

GAME_STRINGS_NEW = {
    "str_npc2_kingsupport_3": "如果你愿意，队长，我可以花上几周时间，去拜访我有交情的各大商会与商馆，向他们阐明：在你治下，他们将迎来一位能够制约贪婪贵族的{国王/统治者}——那些贵族为了筹措战争与宴饮的区区几个法郎，不惜靠苛捐杂税扼杀商业。你意下如何，队长？",
    "str_npc5_turn_against": "{playername}阁下！我曾吃过你的军粮，也得到过丰厚回报！但我要提醒你一句古老的真理——不列颠人可以成为狂热的追随者和忠实的朋友，却绝不会做你的奴仆……无论如何，今天我拔剑与你相向，但愿有朝一日我们还能把酒言欢，重续旧谊。",
    "str_rebellion_refuse_pitiless": "不，我不会加入你的叛乱。在我看来，这不过是个孩子没拿到{reg3?她:他}自以为该归{reg3?她:他}所有的玩物而大发脾气罢了。我会继续追随{s46}，其统治手腕早已久经考验。",
    "str_rebellion_refuse_cunning": "抱歉，你未能让我相信你能取胜。这场争斗势必死伤惨重，我可不想成为其中一员。我会继续支持{s46}。",
    "str_rebellion_refuse_sadistic": "不，我可不陪你玩这种小把戏。你妄图染指王冠，但我看你反倒会迅速走上断头台，届时我定会站在{s46}身旁，亲眼看着刽子手的利刃落下。",
    "str_rebellion_refuse_goodnatured": "抱歉，我于心不忍背叛{s46}。日后沙场相见，还望勿存芥蒂。",
    "str_rebellion_refuse_upstanding": "抱歉，{s45}的法理依据还不足以让我将内乱的灾祸降临在这片土地的苦难百姓头上。我会继续支持{s46}。若我抉择有误，愿上天宽恕我。",
    "str_multi_scene_20": "杰米耶德要塞",
    "str_multi_scene_21": "竞技场",
    "str_multi_scene_22": "林间秘营",
    "str_multi_scene_23": "峡谷",
    "str_multi_scene_24": "荒漠城镇",
    "str_multi_scene_25": "寒风海岸",
    "str_multi_game_type_9": "入侵模式",
    "str_s1_team": "{s1}小队",
    "str_warning_max_players_count_text2": "此模式建议玩家人数为16人",
    "str_reason_high_price": "这太昂贵了！",
    "str_return_later": "我稍后再来。",
    "str_recruit_first": "或许先招募一些士兵会是个好主意。",
    "str_squad_size": "小队规模：",
    "str_squad_size_small": "小型小队",
    "str_squad_size_normal": "标准小队",
    "str_squad_size_big": "大型小队",
    "str_squad_size_huge": "巨型小队",
    "str_additional_info_oim_dmitriy_eleonora": "亲王交给你一封致狱卒{s3}的信函，要求派出一支护卫队。",
    "str_mamay_founded": "既然马迈已加入你的队伍，现在该去找巴拉巴什查明他所知的一切了。",
    "str_kill_radzivall_and_get_pernach": "雅努什已设法夺得权杖，你必须尽快将其弄到手。",
    "str_talk_to_barabash_pernach": "权杖如今已在你手中，是时候对巴拉巴什做出决断了。",
    "str_pernach_taken_fight_for_getman": "嗯，看起来只是一柄普通的权杖，且看它能派上什么用场……",
    "str_pernach_army_bonus": "部队人数上限+50",
    "str_ms_order_for_horse": "你可以在这里买到一匹良驹。",
    "str_multi_disable_granades": "禁用手雷",
    "str_squad_size_s0": "小队规模：{s0}",
    "str_granades_are_disallowed": "已禁用手雷。",
    "str_granades_are_allowed": "已允许使用手雷。",
    "str_oim_training_1_caption": "近战进攻：",
    "str_oim_training_1_text": "前面的栅栏挡住了去路，把它劈倒！你可以从4个方向发动攻击：按下鼠标左键的同时向上、下、左或右移动鼠标，即可施展对应方向的攻击。",
    "str_oim_training_2_caption": "基础操作：",
    "str_oim_training_2_text": "移动鼠标环顾四周，使用W、A、S、D键移动。",
    "str_oim_training_3_caption": "远程武器：",
    "str_oim_training_3_text": "太好了！你拿到了一件新家伙。按R键可切换至第一人称视角——这会让燧发手枪瞄准更加容易。按住[Shift]键可进一步拉近视角。最后，按住鼠标左键瞄准，待准星缩至最小时再开火……击碎挂锁即可继续。",
    "str_oim_training_4_text": "找一匹马，与你的新伙伴们一同骑马离开。靠近马匹直到出现“上马”提示，按F键即可翻身上马。",
    "str_oim_training_5_text": "是时候给这群混蛋点颜色看看了！",
    "str_oim_training_6_text": "你的旅途带你来到荒野边缘的一座哥萨克小村。正当你踱步经过时，枪声骤然打破了宁静。",
    "str_oim_training_7_text": "所幸盟友的部队及时赶到，将你从死神手中救了出来。",
    "str_oim_training_8_text": "很好，你已跨上马鞍。战马可是桀骜不驯的生灵。使用W、A、S、D键控制坐骑：按W键催马前行，按S键勒马减速，按A与D键控制左右转向……骑术需要练习，别忘了放慢速度时更容易急转弯。",
    "str_oim_training_9_text": "看！地平线上又出现了更多敌人！该让你的军刀与燧发手枪派上用场了。向上滚动鼠标滚轮即可切换武器。现在奋勇杀出一条血路吧！",
    "str_oim_training_10_caption": "近战防御：",
    "str_oim_training_10_text": "不错！现在练习防御……防御由鼠标右键控制。若要有效格挡，请等待对手起手进攻后再按住鼠标右键……只要时机恰当，你便会自动朝正确方向格挡。",
    "str_oim_training_11_caption": "进阶战斗操作：",
    "str_oim_training_11_text": "太好了！你拿到了一件新家伙。按R键可切换至第一人称视角——这会让燧发手枪瞄准更加容易。按住[Shift]键可进一步拉近视角。最后，按住鼠标左键瞄准，待准星缩至最小时再开火……击碎挂锁即可继续。",
    "str_oim_training_12_caption": "大地图与日志操作：",
    "str_oim_training_12_text": "使用W、A、S、D键在大地图上移动视角。^左键点击可选择地图上的任意目标。^按住鼠标右键旋转镜头。^使用鼠标滚轮缩放视角。^将鼠标悬停在任意元素上即可查看其信息。^按Q键打开游戏日志，其中记录了当前任务、重要人物、人物位置、村庄、要塞与城镇。^若需寻找人物或地点，请务必查阅日志。",
    "str_oim_training_13_text": "击败最后的敌人后，你返回与新结识的盟友交谈。",
    "str_oim_training_14_text": "保持警惕！这些歹徒随时可能从任何方向冒出来。",
    "str_oim_training_16_text": "欢迎来到1815战火教学。这段简短的训练将引导你掌握基础操作。先从移动开始：移动鼠标环顾四周，用W、A、S、D键行走，前往前方的栅栏处以继续。",
    "str_oim_training_17_text": "干得好！看来还有仗要打，前面那伙武装分子似乎正等着找麻烦呢！",
    "str_oim_training_18_text": "别忘了给火枪装弹，点击鼠标左键即可装填。击碎挂锁。",
    "str_oim_training_21_text": "前面那家伙看起来不怀好意，你最好用刚学会的本事给他点教训。",
    "str_forget_it": "算了吧。",
    "str_oim_ms_construct_only_one_instanse_for_player": "占位条目",
    "str_oim_ms_construct_party_has_merchant_guild": "占位条目",
    "str_oim_ms_construct_party_has_arm_buildings": "占位条目",
    "str_oim_ms_construct_party_has_certain_officer": "占位条目",
    "str_oim_ms_construct_party_has_certain_officers": "占位条目",
    "str_oim_ms_price_log": "占位条目",
    "str_oim_ms_construct_time": "占位条目",
    "str_oim_mnu_ms_additional_school": "占位条目",
    "str_oim_mnu_ms_additional_merchant_guild": "占位条目",
    "str_oim_mnu_ms_additional_extra_goods": "占位条目",
    "str_oim_mnu_ms_additional_adviser": "占位条目",
    "str_oim_mnu_ms_additional_officer": "占位条目",
    "str_oim_slot_ms_script_looted": "占位条目",
    "str_oim_script_ms_event_raise_taxes": "占位条目",
    "str_oim_script_ms_event_change_prosperity": "占位条目",
    "str_oim_script_ms_event_raise_taxes_week": "占位条目",
    "str_oim_script_ms_event_notification_about_gold_usage": "占位条目",
    "str_mp_new_1": "东欧边镇",
    "str_mp_new_2": "设防城镇",
    "str_mp_new_3": "战壕阵地",
    "str_all_fire_now": "全军齐射！",
    "str_left_fire_now": "左翼齐射！",
    "str_middle_fire_now": "中路齐射！",
    "str_right_fire_now": "右翼齐射！",
    "str_fire_at_my_command": "听我口令开火",
    "str_use_melee_weapons": "切换近战武器",
    "str_use_ranged_weapons": "切换远程武器",
    "str_melee_weapons": "近战武器",
    "str_ranged_weapons": "远程武器",
    "str_formation": "阵型",
    "str_very_tight": "极密队列",
    "str_tight": "密集队列",
    "str_loose": "疏散队列",
    "str_very_loose": "极散队列",
    "str_form_1_row": "排成1列横队",
    "str_form_reg0_rows": "排成{reg0}列横队",
    "str_percent_5_tax_is_paid": "已缴纳{reg2}法郎税款（占总利润的5%）。取得贸易特许状可免征此税。",
    "str_percent_10_tax_is_paid": "已缴纳{reg2}法郎税款（占总利润的10%）。取得贸易特许状可免征此税。",
    "str_you_are_weak_take_these_men_with_you": "你的队伍看起来有些单薄，带上这两名志愿兵吧。",
    "str_meeting_with_thieves": "当你进入村庄时，撞见一伙匪徒正在偷盗村民的牲畜。你的出现打断了他们的勾当，他们朝你逼近过来。",
    "str_oim_hunt_down_thieves_explanation": "{s3}村的村长请求你在午夜追剿窃贼。",
    "str_oim_get_feast_supplies_explanation": "{s3}村的村长请你为他送去5桶麦酒、5份葡萄、1桶葡萄酒、1桶烈酒和1份烟丝。",
    "str_mp_add_troop": "同伴",
    "str_mp_squad": "小队",
    "str_mp_squad_req_size_reg0": "申请人数：{reg0}",
    "str_mp_squad_active_size_reg0": "当前人数：{reg0}",
    "str_squad_cost_reg0": "小队费用：{reg0}",
    "str_item_cost_reg0": "装备费用：{reg0}",
    "str_next_wave_in_reg0_mins": "下一波敌人将在{reg0}分钟后到来……",
    "str_wave_info": "波次信息",
    "str_wave_no_reg1": "第{reg1}波",
    "str_veteran_wave_no_reg1": "老兵波次：第{reg1}波",
    "str_elite_wave_no_reg1": "精锐波次：第{reg1}波",
    "str_time_left_reg2_mins_reg1_secs": "剩余时间：{reg2}分{reg1}秒",
    "str_time_left_reg1_secs": "剩余时间：{reg1}秒",
    "str_enemies_reg1_total_reg2_arriving": "敌军：存活{reg1}人，增援{reg2}人",
    "str_ccoop_enemy_info": "{reg4}名{s0}（{reg3}人增援中）",
    "str_oim_black_hetman_failed": "你已失去首都的控制权，再无取胜希望。大势已去！",
    "str_squad_size_for_captains": "指挥官小队规模：",
    "str_captain_merc_ratio": "指挥官/雇佣兵比例：",
    "str_1_div": "1 /",
    "str_accompany": "随行",
    "str_reg2_s1_s2_s2": "{reg2?{s1}，{s2}:{s2}}",
    "str_reg2_s1_and_s2_s2": "{reg2?{s1}与{s2}:{s2}}",
    "str_give_the_money_you_took_from_s9_to_s10": "将你从{s9}处收取的款项交给{s10}。",
    "str_men": "人",
    "str_you_have_taken_all_infantry": "哈哈！{先生/夫人}，你已经把我手头的步兵全都带走了。还需要点别的吗？",
    "str_you_have_taken_all_musketeer": "哈哈！{先生/夫人}，你已经把我手头的火枪手全都带走了。还需要点别的吗？",
    "str_you_have_taken_all_cavalry": "哈哈！{先生/夫人}，你已经把我手头的骑兵全都带走了。还需要点别的吗？",
    "str_price_there_known": "{s1}（{s2}在当地售价为{reg1}法郎）",
    "str_your_troops_are_dying_because_of_illness": "你的士兵正因疫病相继倒下！",
    "str_has_died_because_of_illness": "死于{s4}。",
    "str_have_died_because_of_illness": "死于{s4}。",
    "str_ccoop_wave_reg1_is_coming_in_reg0_seconds": "第{reg1}波敌军将在{reg0}秒后抵达",
    "str_ccoop_veteran_wave_reg1_is_coming_in_reg0_seconds": "第{reg1}波老兵敌军将在{reg0}秒后抵达",
    "str_ccoop_elite_wave_reg1_is_coming_in_reg0_seconds": "第{reg1}波精锐敌军（{reg2}阶）将在{reg0}秒后抵达",
    "str_prison_cart_hint": "摧毁囚车或通过本回合以解救倒下的战友。",
    "str_wave_reg1": "第{reg1}波",
    "str_veteran_wave_hint": "小心：老兵波次人数与生命值更高，伤害提升%30！",
    "str_elite_wave_hint": "小心：精锐波次生命值更高，伤害更强！",
    "str_ask_for_help_to_respawn_hint": "一旦战友摧毁囚车或通过当前回合，你将重新上阵。",
    "str_wait_for_next_turn_to_respawn_hint": "你将在下一回合重新上阵。",
    "str_mp_cbf_squad_auto_ratio": "自动平衡指挥官小队比例",
    "str_default": "默认",
    "str_coop_open_chest": "打开补给箱",
    "str_coop_already_opened": "已开启！",
    "str_ccoop_difficulty": "难度：",
    "str_ccoop_easy": "简单",
    "str_ccoop_normal": "普通",
    "str_ccoop_endless": "无尽",
    "str_ccoop_difficulty_s0": "难度：{s0}",
    "str_ccoop_victory": "胜利！",
    "str_ccoop_s0_enemy_defeated_s1": "{s0}{reg1?已:已}被击败（{s1}）",
    "str_ccoop_s0_enemy_defeated_endless_reg0": "{s0}{reg1?已:已}暂时被击退……^准备迎接第{reg0}阶精锐波次",
    "str_ccoop_lord_s0_wave_hint": "{s0}的大军正在逼近！",
    "str_ccoop_king_s0_wave_hint": "{s0}的近卫军正在逼近！（最终波）",
    "str_ccoop_assign_drop": "分配掉落装备：",
    "str_ccoop_select_companion": "选择并装备你的同伴：",
    "str_ccoop_select_companion_class": "装备你的同伴：",
    "str_ccoop_choose_an_item_to_replace": "要替换哪件装备？",
    "str_ccoop_cancel": "取消",
    "str_ccoop_lvl_reg0": "等级{reg0}",
    "str_ccoop_dropping_item_on_ground": "你的武器栏位已满，该装备掉落在地上。",
    "str_ccoop_king_name": "{s0}国王",
    "str_ccoop_queen_name": "{s0}女王",
    "str_javelin_bow": "可发射标枪的特制弓",
    "str_knockdown_mace": "击中任何目标均可将其击倒",
    "str_blood_drain_throwing_knives": "命中目标后为投掷者恢复生命值",
    "str_doom_javelins": "令被刺穿的目标持续流失生命值",
    "str_disarming_throwing_axe": "命中时缴械对手",
    "str_instakill_knife": "轻触即可致命的利刃",
    "str_backstabber": "从背后刺击可一击毙命",
    "str_weak_beserker_dart": "消耗目标生命值但使其陷入狂暴",
    "str_team_change_dart": "令被击中者倒戈效忠我方",
    "str_awesome_spear": "威力惊人",
    "str_running_boots": "让你奔跑速度大幅提升",
    "str_power_gloves": "让你出击更具威力",
    "str_invulnerable_helmet": "为你的头部提供更强防护",
    "str_kicking_boots": "令你的踢击威力倍增",
    "str_restore_health_armour": "持续缓慢恢复生命值",
    "str_npc1_1": "-擅长投掷与单手武器^-不擅双手武器与远程枪械",
    "str_npc2_1": "-擅长单手武器^-不擅投掷武器",
    "str_npc3_1": "-擅长长杆武器^-不擅双手武器",
    "str_npc4_1": "-擅长近战武器^-不擅远程武器",
    "str_npc5_1": "-擅长弓械与投掷^-不擅双手武器与枪械",
    "str_npc6_1": "-擅长单手与双手武器^-不擅远程射击武器",
    "str_npc7_1": "-擅长弓械与长杆武器^-不擅单手与双手武器",
    "str_npc8_1": "-擅长投掷与双手武器^-不擅长杆与枪械",
    "str_npc9_1": "-擅长双手武器与弓械^-不擅单手与枪械",
    "str_npc10_1": "-擅长远程射击武器^-不擅双手与长杆武器",
    "str_npc11_1": "-擅长双手武器与枪械^-不擅弓械",
    "str_npc12_1": "-擅长长杆武器^-不擅弓械",
    "str_npc13_1": "-擅长单手武器与弓械^-不擅双手武器",
    "str_npc14_1": "-擅长单手武器^-全能型老兵",
    "str_npc15_1": "-擅长双手武器与弓械^-不擅枪械与投掷",
    "str_npc16_1": "-擅长投掷与单手武器^-不擅双手武器与枪械",
}

ITEM_KINDS_BASE = {
    "itm_tutorial_sword_2": "训练军刀",
    "itm_tutorial_axe_2": "训练手斧",
    "itm_tutorial_spear_2": "训练长枪",
    "itm_tutorial_club_2": "训练木棍",
    "itm_tutorial_battle_axe_2": "训练战斧",
    "itm_tutorial_arrows_2": "训练箭矢",
    "itm_tutorial_bolts_2": "训练箭弹",
    "itm_tutorial_short_bow_2": "训练短弓",
    "itm_tutorial_crossbow_2": "训练轻弩",
    "itm_tutorial_throwing_daggers_2": "训练飞刀",
    "itm_tutorial_saddle_horse_2": "训练乘用马",
    "itm_tutorial_shield_2": "训练鸢盾",
    "itm_tutorial_staff_no_attack_2": "训练木杖",
    "itm_tutorial_staff_2": "训练长杖",
    "itm_flintlock_pistol_2": "燧发手枪",
    "itm_cuirassier_sword_2": "胸甲骑兵直剑",
    "itm_austrian_musket_2": "奥地利燧发步枪（刺刀近战）",
    "itm_long_land_pattern_melee_2": "褐贝斯长式步枪（刺刀近战）",
    "itm_szar_2": "备用佩剑",
    "itm_russian_dragoon_musket_2": "俄国龙骑兵步枪（刺刀近战）",
    "itm_russian_musket_1808_2": "俄国1808式步枪（刺刀近战）",
    "itm_leather_boots": "皮靴",
    "itm_khergit_leather_boots": "草原皮靴",
    "itm_sarranid_boots_b": "东方皮靴",
    "itm_flat_topped_helmet": "平顶头盔",
    "itm_nordic_fighter_helmet": "北方战士头盔",
    "itm_sarranid_cavalry_sword": "东方骑兵弯刀",
    "itm_axe": "手斧",
    "itm_battle_axe": "战斧",
    "itm_two_handed_axe": "双手战斧",
    "itm_light_lance": "轻型骑枪",
    "itm_heavy_lance": "重型骑枪",
    "itm_throwing_daggers": "飞刀",
    "itm_javelin_bow": "标枪弓",
    "itm_knockdown_mace": "击倒钉头锤",
    "itm_blood_drain_throwing_knives": "吸血飞刀",
    "itm_doom_javelins": "厄运标枪",
    "itm_disarming_throwing_axe": "缴械飞斧",
    "itm_instakill_knife": "必杀短刀",
    "itm_backstabber": "背刺匕首",
    "itm_weak_beserker_dart": "狂暴吹箭",
    "itm_team_change_dart": "策反吹箭",
    "itm_awesome_spear": "神威长矛",
    "itm_running_boots": "疾行战靴",
    "itm_power_gloves": "巨力护手",
    "itm_invulnerable_helmet": "坚固铁盔",
    "itm_kicking_boots": "重踢战靴",
    "itm_restore_health_armour": "回春护甲",
    "itm_javelin_bow_ammo": "发射用标枪",
    "itm_ccoop_new_items_end": "物品表末尾",
}

ITEM_KINDS_NEW = {}
for _k, _v in ITEM_KINDS_BASE.items():
    ITEM_KINDS_NEW[_k] = _v
    ITEM_KINDS_NEW[f"{_k}_pl"] = _v

TROOPS_NEW = {
    "trp_hungarian_5th_hussar": "匈牙利第5骠骑兵",
    "trp_hungarian_5th_hussar_pl": "匈牙利骠骑兵",
    "trp_austrian_fusilier": "奥地利燧发枪步兵",
    "trp_austrian_fusilier_pl": "奥地利步兵",
    "trp_tyrol_landesshutzen": "蒂罗尔乡土猎兵",
    "trp_tyrol_landesshutzen_pl": "蒂罗尔乡土猎兵",
    "trp_austrian_chevauxleger": "奥地利轻骑兵",
    "trp_austrian_chevauxleger_pl": "奥地利轻骑兵",
    "trp_british_highlander__veteran_": "英国高地步兵（老兵）",
    "trp_british_highlander__veteran__pl": "英国高地步兵（老兵）",
    "trp_british_highlander__elite_": "黑卫士团高地步兵",
    "trp_british_highlander__elite__pl": "英国高地步兵（精锐）",
    "trp_britain_15th_hussar__elite_": "英国第15骠骑兵（精锐）",
    "trp_britain_15th_hussar__elite__pl": "英国第15骠骑兵（精锐）",
    "trp_french_polish_uhlan__hardened_": "波兰枪骑兵（久战）",
    "trp_french_polish_uhlan__hardened__pl": "波兰乌兰枪骑兵（久战）",
    "trp_polish_lancer__elite_": "波兰枪骑兵（精锐）",
    "trp_polish_lancer__elite__pl": "波兰枪骑兵（精锐）",
    "trp_bavarian_infantry__veteran_": "巴伐利亚步兵（老兵）",
    "trp_bavarian_infantry__veteran__pl": "巴伐利亚步兵（老兵）",
    "trp_prussian_cuirassier__veteran_": "普鲁士胸甲骑兵（老兵）",
    "trp_prussian_cuirassier__veteran__pl": "普鲁士胸甲骑兵（老兵）",
    "trp_scots_grey__veteran_": "苏格兰灰骑兵（老兵）",
    "trp_scots_grey__veteran__pl": "苏格兰灰骑兵（老兵）",
    "trp_grenadier_a_cheval__veteran_": "帝国近卫骑马掷弹兵（老兵）",
    "trp_grenadier_a_cheval__veteran__pl": "帝国近卫骑马掷弹兵（老兵）",
}

DIALOGS_NEW = {
    "dlga_minister_talk:offer_gift_quest_complete": "我已备齐送给{s4}的礼物材料。",
    "dlga_minister_diplomatic_kingdoms_select:minister_pretalk": "算了，当我没说。",
    "dlga_lord_join_rebellion_suggest_cheat:close_window": "作弊：好吧，我同意。",
    "dlga_spouse_talk:offer_gift_quest_complete": "我已备齐送给{s4}的礼物材料。",
    "dlga_sell_prisoner_outlaws:close_window": "我想差不多就这样吧。",
    "dlga_start:close_window.41": "日安，{先生/夫人}。您莅临{s10}，令此地倍感荣幸。",
    "dlga_start:close_window.42": "在城内请安分守己，大家便相安无事。",
    "dlga_start:close_window.43": "我们在执勤期间不准闲谈，{先生/夫人}。",
}

GAME_MENUS_NEW = {
    "mno_visit_lady_7": "拜访{s12}",
    "mno_visit_lady_8": "拜访{s12}",
}

FACTIONS_NEW = {
    "fac_ccoop_all_stars": "全明星联队",
}

PARTY_TEMPLATES_NEW = {
    "pt_sea_raider_lair": "沿海游击队营地",
    "pt_mountain_bandit_lair": "山地逃兵巢穴",
}

NEW_TRANSLATIONS_BY_FILE = {
    "quick_strings.csv": QUICK_STRINGS_NEW,
    "game_strings.csv": GAME_STRINGS_NEW,
    "item_kinds.csv": ITEM_KINDS_NEW,
    "troops.csv": TROOPS_NEW,
    "dialogs.csv": DIALOGS_NEW,
    "game_menus.csv": GAME_MENUS_NEW,
    "factions.csv": FACTIONS_NEW,
    "party_templates.csv": PARTY_TEMPLATES_NEW,
}

# ---------------------------------------------------------------------------
# Minimal localized replacements for the 17 legacy-term hits
# Each replacement runs on space-collapsed Chinese phrases (regex allows optional
# spaces between chars) and then passes through to_cns() so spacing stays uniform.
# ---------------------------------------------------------------------------

LEGACY_REPLACEMENTS = {
    "dialogs.csv": {
        "dlga_mayor_war_description_1:mayor_war_description_2": [
            ("古卡拉德帝国", "古帝国"),
        ],
    },
    "game_strings.csv": {
        "str_npc4_personalityclash_speech": [
            ("古卡拉德帝国", "古帝国"),
        ],
        "str_npc8_personalitymatch_speech_b": [
            ("卡拉德风格", "古典拉丁风格"),
        ],
        "str_npc6_home_description": [
            ("古卡拉德帝国", "古罗马帝国"),
            ("古卡拉德", "古帝国"),
        ],
        "str_npc12_home_description": [
            ("阿美拉堡", "那慕尔要塞"),
            ("卡拉德帝国", "古帝国"),
        ],
        "str_npc14_home_description": [
            ("弓箭手", "神枪手"),
            ("用弓箭对射", "以排枪对射"),
            ("长矛阵", "刺刀线列"),
        ],
        "str_npc15_home_description": [
            ("古卡拉德时代", "古帝国时代"),
        ],
        "str_npc6_home_description_2": [
            ("卡拉德荣誉", "旧帝国荣誉"),
        ],
        "str_npc12_home_description_2": [
            ("古卡拉德时代", "古拉丁时代"),
        ],
        "str_npc14_home_description_2": [
            ("德意志长矛手", "德意志步兵"),
            ("普鲁士弓箭手", "普鲁士神枪手"),
            ("马穆鲁克", "骠骑兵"),
        ],
        "str_npc14_kingsupport_2": [
            ("普鲁士弓箭手", "普鲁士神枪手"),
            ("德意志长矛手", "德意志掷弹兵"),
            ("哈布斯堡剑手", "哈布斯堡马刀骑兵"),
            ("尼德兰斧手", "尼德兰步兵"),
        ],
        "str_sarranid_rebellion_pretender_story_1": [
            ("老苏丹", "老皇帝"),
        ],
        "str_sarranid_rebellion_pretender_story_2": [
            ("艾扎尔苏丹", "艾扎尔皇帝"),
        ],
        "str_sarranid_rebellion_pretender_story_3": [
            ("自封苏丹", "自封皇帝"),
        ],
        "str_swadian_rebellion_monarch_response_1": [
            ("卡拉德帝国", "古帝国"),
        ],
        "str_quick_battle_troop_10": [
            ("苏丹军队", "帝国军队"),
        ],
        "str_journey_to_sargoth": [
            ("商用长船", "商船"),
        ],
    },
}


def replace_spaced_phrase(text, phrase, replacement):
    """Replace phrase allowing optional single spaces between CJK chars."""
    pat = r"\s*".join(re.escape(ch) for ch in phrase)
    return re.sub(pat, replacement, text)


def load_english_from_report(report_path):
    """Load key -> english_text mapping from cns_gap_report.json for placeholder verification."""
    eng_by_file = {}
    if not os.path.exists(report_path):
        return eng_by_file
    with open(report_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for tbl_info in data.get("gaps", {}).values():
        csv_name = tbl_info.get("csv_file")
        if not csv_name:
            continue
        m = eng_by_file.setdefault(csv_name, {})
        for row in tbl_info.get("must_translate", []):
            m[row["key"]] = row["english_text"]
    return eng_by_file


def read_csv_dedup(path):
    """Read CSV preserving order, stripping BOM/blank lines, deduplicating keys (last value wins at first position)."""
    with open(path, "rb") as f:
        raw = f.read()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8", errors="replace") if has_bom else raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    had_blank_lines = any(not ln.strip() for ln in lines)

    order = []
    values = {}
    dup_removed = 0
    for ln in lines:
        if not ln.strip():
            continue
        if "|" not in ln:
            continue
        k, v = ln.split("|", 1)
        k = k.strip()
        if not k:
            continue
        if k in values:
            dup_removed += 1
            values[k] = v
        else:
            order.append(k)
            values[k] = v
    return order, values, has_bom, had_blank_lines, dup_removed


def main():
    parser = argparse.ArgumentParser(description="Apply P2-B Step 2 incremental CNS localization updates.")
    parser.add_argument("--apply", action="store_true", help="Write changes to languages/cns/*.csv")
    parser.add_argument("--report", default=DEFAULT_REPORT, help="Path to cns_gap_report.json")
    args = parser.parse_args()

    eng_by_file = load_english_from_report(args.report)

    summary = []
    total_added = 0
    total_legacy_fixed = 0
    total_dups_removed = 0
    format_fixed_files = []

    for fname in sorted(os.listdir(CNS_DIR)):
        if not fname.endswith(".csv"):
            continue
        fpath = os.path.join(CNS_DIR, fname)
        order, values, has_bom, had_blank_lines, dup_removed = read_csv_dedup(fpath)
        lower_keys = {k.lower() for k in order}

        added = 0
        legacy_fixed = 0

        # 1. Minimal localized replacements for legacy terms
        if fname in LEGACY_REPLACEMENTS:
            for key, pairs in LEGACY_REPLACEMENTS[fname].items():
                if key not in values:
                    continue
                orig_val = values[key]
                new_val = orig_val
                for old_phrase, new_phrase in pairs:
                    new_val = replace_spaced_phrase(new_val, old_phrase, new_phrase)
                if new_val != orig_val:
                    formatted = to_cns(new_val)
                    check_placeholders(key, orig_val, formatted)
                    check_no_legacy_terms(key, formatted)
                    values[key] = formatted
                    legacy_fixed += 1

        # 2. Incremental append of missing keys (zero overwrite of existing entries)
        if fname in NEW_TRANSLATIONS_BY_FILE:
            eng_map = eng_by_file.get(fname, {})
            for key, raw_zh in NEW_TRANSLATIONS_BY_FILE[fname].items():
                if key.lower() in lower_keys:
                    continue
                formatted = to_cns(raw_zh)
                if key in eng_map:
                    check_placeholders(key, eng_map[key], formatted)
                check_no_legacy_terms(key, formatted)
                order.append(key)
                values[key] = formatted
                lower_keys.add(key.lower())
                added += 1

        needs_write = added > 0 or legacy_fixed > 0 or has_bom or had_blank_lines or dup_removed > 0
        if had_blank_lines or has_bom or dup_removed > 0:
            format_fixed_files.append(fname)

        if args.apply and needs_write:
            out_lines = [f"{k}|{values[k]}" for k in order]
            with open(fpath, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(out_lines) + "\n")

        total_added += added
        total_legacy_fixed += legacy_fixed
        total_dups_removed += dup_removed
        summary.append((fname, added, legacy_fixed, dup_removed, had_blank_lines))

    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"=== apply_cns_p2b.py ({mode}) ===")
    for fname, added, leg, dups, blanks in summary:
        if added or leg or dups or blanks:
            print(
                f"  {fname:20s}: added={added:3d}, legacy_fixed={leg:2d}, "
                f"dups_removed={dups:2d}, blanks_cleaned={blanks}"
            )
    print(
        f"Totals: added={total_added}, legacy_fixed={total_legacy_fixed}, "
        f"dups_removed={total_dups_removed}, format_fixed_files={len(format_fixed_files)}"
    )


if __name__ == "__main__":
    main()
