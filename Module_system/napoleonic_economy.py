# -*- coding: utf-8 -*-
"""
1815 Hundred Days Mod - PR #26-A Institutional Skeleton
Military Rank & Dual-Track Promotion, Capital Military Depots, and Attire Sociology.
Pure Warband 1.171 native opcodes (0 WSE).
"""

from header_common import *
from header_operations import *
from header_items import *
from header_parties import *
from module_constants import *


napoleonic_economy_scripts = [
    # -------------------------------------------------------------------------
    # script_nap_init_depot_and_attire_slots
    # Called once from script_game_start to tag 1815 uniforms, weapons, and
    # social impression tiers (0: civilian/tattered -5, 1: ranker 0,
    # 2: company officer/cuirass +3, 3: field officer/guard gilded +8).
    # -------------------------------------------------------------------------
    ("nap_init_depot_and_attire_slots", [
        # --- France (fac_kingdom_1) ---
        # Rank 1-3: Ranker / NCO gear
        (item_set_slot, "itm_french_charleville_musket", slot_item_req_rank, 1),
        (item_set_slot, "itm_french_charleville_musket", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_mousquiton_carbine", slot_item_req_rank, 2),
        (item_set_slot, "itm_french_mousquiton_carbine", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_briquet_sabre", slot_item_req_rank, 1),
        (item_set_slot, "itm_french_briquet_sabre", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_polish_lance", slot_item_req_rank, 2),
        (item_set_slot, "itm_polish_lance", slot_item_req_faction, "fac_kingdom_1"),

        (item_set_slot, "itm_french_45e_body_ranker", slot_item_req_rank, 1),
        (item_set_slot, "itm_french_45e_body_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_45e_body_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_french_84e_body_ranker", slot_item_req_rank, 1),
        (item_set_slot, "itm_french_84e_body_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_84e_body_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_french_winter_uniform", slot_item_req_rank, 1),
        (item_set_slot, "itm_french_winter_uniform", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_winter_uniform", slot_item_impression_tier, 1),
        (item_set_slot, "itm_french_voltigeur", slot_item_req_rank, 3),
        (item_set_slot, "itm_french_voltigeur", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_voltigeur", slot_item_impression_tier, 1),
        (item_set_slot, "itm_french_lancer_body_ranker", slot_item_req_rank, 2),
        (item_set_slot, "itm_french_lancer_body_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_lancer_body_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_french_hussards_ranker", slot_item_req_rank, 2),
        (item_set_slot, "itm_french_hussards_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_hussards_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_french_dragoon_body_ranker", slot_item_req_rank, 2),
        (item_set_slot, "itm_french_dragoon_body_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_dragoon_body_ranker", slot_item_impression_tier, 1),

        # Rank 4-6: French Company Officers & Cuirassiers
        (item_set_slot, "itm_french_45e_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_french_45e_officer", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_45e_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_voltigeur_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_french_voltigeur_officer", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_voltigeur_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_fr_cuirassier_body_ranker", slot_item_req_rank, 4),
        (item_set_slot, "itm_fr_cuirassier_body_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_fr_cuirassier_body_ranker", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_cuirassier_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_french_cuirassier_officer", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_cuirassier_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_hussards_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_french_hussards_officer", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_hussards_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_dragoon_body_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_french_dragoon_body_officer", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_dragoon_body_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_lancer_officer_body", slot_item_req_rank, 5),
        (item_set_slot, "itm_french_lancer_officer_body", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_lancer_officer_body", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_officier_cavarly_sabre", slot_item_req_rank, 4),
        (item_set_slot, "itm_french_officier_cavarly_sabre", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_pistol_1777", slot_item_req_rank, 4),
        (item_set_slot, "itm_french_pistol_1777", slot_item_req_faction, "fac_kingdom_1"),

        # Rank 7-9: French Field Officers & Imperial Guard
        (item_set_slot, "itm_french_guard_body_ranker", slot_item_req_rank, 7),
        (item_set_slot, "itm_french_guard_body_ranker", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_guard_body_ranker", slot_item_impression_tier, 2),
        (item_set_slot, "itm_french_guard_officier", slot_item_req_rank, 7),
        (item_set_slot, "itm_french_guard_officier", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_guard_officier", slot_item_impression_tier, 3),
        (item_set_slot, "itm_french_carabineer_officer", slot_item_req_rank, 7),
        (item_set_slot, "itm_french_carabineer_officer", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_carabineer_officer", slot_item_impression_tier, 3),
        (item_set_slot, "itm_grenadier_a_cheval_officer_french", slot_item_req_rank, 8),
        (item_set_slot, "itm_grenadier_a_cheval_officer_french", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_grenadier_a_cheval_officer_french", slot_item_impression_tier, 3),
        (item_set_slot, "itm_general_de_brigade", slot_item_req_rank, 9),
        (item_set_slot, "itm_general_de_brigade", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_general_de_brigade", slot_item_impression_tier, 3),
        (item_set_slot, "itm_french_general_body_boney", slot_item_req_rank, 9),
        (item_set_slot, "itm_french_general_body_boney", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_french_general_body_boney", slot_item_impression_tier, 3),
        (item_set_slot, "itm_french_officer_pistol", slot_item_req_rank, 7),
        (item_set_slot, "itm_french_officer_pistol", slot_item_req_faction, "fac_kingdom_1"),
        (item_set_slot, "itm_nwe_french_inf_off_sabre_garde", slot_item_req_rank, 7),
        (item_set_slot, "itm_nwe_french_inf_off_sabre_garde", slot_item_req_faction, "fac_kingdom_1"),

        # --- Britain (fac_kingdom_3) & Netherlands (fac_kingdom_4) ---
        (item_set_slot, "itm_brown_bess_musket", slot_item_req_rank, 1),
        (item_set_slot, "itm_brown_bess_musket", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_baker_rifle_musket", slot_item_req_rank, 3),
        (item_set_slot, "itm_baker_rifle_musket", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_infantry_ranker", slot_item_req_rank, 1),
        (item_set_slot, "itm_british_infantry_ranker", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_infantry_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_british_kgl_ranker", slot_item_req_rank, 1),
        (item_set_slot, "itm_british_kgl_ranker", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_kgl_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_british_highland_ranker", slot_item_req_rank, 2),
        (item_set_slot, "itm_british_highland_ranker", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_highland_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_british_rifle_ranker", slot_item_req_rank, 3),
        (item_set_slot, "itm_british_rifle_ranker", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_rifle_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_dutch_infantry", slot_item_req_rank, 1),
        (item_set_slot, "itm_dutch_infantry", slot_item_req_faction, "fac_kingdom_4"),
        (item_set_slot, "itm_dutch_infantry", slot_item_impression_tier, 1),
        (item_set_slot, "itm_british_infantry_sword", slot_item_req_rank, 1),
        (item_set_slot, "itm_british_infantry_sword", slot_item_req_faction, "fac_kingdom_3"),

        # Rank 4-6: British / Dutch Officers
        (item_set_slot, "itm_british_officer_uniform", slot_item_req_rank, 4),
        (item_set_slot, "itm_british_officer_uniform", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_officer_uniform", slot_item_impression_tier, 2),
        (item_set_slot, "itm_95th_rifles_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_95th_rifles_officer", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_95th_rifles_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_kgl_hussar_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_kgl_hussar_officer", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_kgl_hussar_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_british_light_dragoon_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_british_light_dragoon_officer", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_light_dragoon_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_dutch_carabineer", slot_item_req_rank, 4),
        (item_set_slot, "itm_dutch_carabineer", slot_item_req_faction, "fac_kingdom_4"),
        (item_set_slot, "itm_dutch_carabineer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_dutch_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_dutch_officer", slot_item_req_faction, "fac_kingdom_4"),
        (item_set_slot, "itm_dutch_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_1796_light_cavalry_saber", slot_item_req_rank, 4),
        (item_set_slot, "itm_1796_light_cavalry_saber", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_light_dragoon_pistol", slot_item_req_rank, 4),
        (item_set_slot, "itm_light_dragoon_pistol", slot_item_req_faction, "fac_kingdom_3"),

        # Rank 7-9: British Guard & Wellington Tier
        (item_set_slot, "itm_british_guard_officer", slot_item_req_rank, 7),
        (item_set_slot, "itm_british_guard_officer", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_guard_officer", slot_item_impression_tier, 3),
        (item_set_slot, "itm_british_lifeguards", slot_item_req_rank, 7),
        (item_set_slot, "itm_british_lifeguards", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_british_lifeguards", slot_item_impression_tier, 3),
        (item_set_slot, "itm_wellington_coat", slot_item_req_rank, 9),
        (item_set_slot, "itm_wellington_coat", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_wellington_coat", slot_item_impression_tier, 3),
        (item_set_slot, "itm_english_dragoon_pistol", slot_item_req_rank, 7),
        (item_set_slot, "itm_english_dragoon_pistol", slot_item_req_faction, "fac_kingdom_3"),
        (item_set_slot, "itm_nwe_british_officer_sword", slot_item_req_rank, 7),
        (item_set_slot, "itm_nwe_british_officer_sword", slot_item_req_faction, "fac_kingdom_3"),

        # --- Prussia (fac_kingdom_2) ---
        (item_set_slot, "itm_prussian_musket", slot_item_req_rank, 1),
        (item_set_slot, "itm_prussian_musket", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_jaeger_rifle_musket", slot_item_req_rank, 3),
        (item_set_slot, "itm_jaeger_rifle_musket", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_landwehr_ranker", slot_item_req_rank, 1),
        (item_set_slot, "itm_prussian_landwehr_ranker", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_landwehr_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_prussian_23_infantry_nco", slot_item_req_rank, 2),
        (item_set_slot, "itm_prussian_23_infantry_nco", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_23_infantry_nco", slot_item_impression_tier, 1),
        (item_set_slot, "itm_prussian_hussar_ranker", slot_item_req_rank, 2),
        (item_set_slot, "itm_prussian_hussar_ranker", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_hussar_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_prussian_lancer", slot_item_req_rank, 2),
        (item_set_slot, "itm_prussian_lancer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_lancer", slot_item_impression_tier, 1),
        (item_set_slot, "itm_prussian_lance", slot_item_req_rank, 2),
        (item_set_slot, "itm_prussian_lance", slot_item_req_faction, "fac_kingdom_2"),

        # Rank 4-6: Prussian Officers
        (item_set_slot, "itm_prussian_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_prussian_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_prussian_hussar_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_prussian_hussar_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_hussar_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_prussian_black_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_prussian_black_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_black_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_prussian_8_infantry_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_prussian_8_infantry_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_8_infantry_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_prussian_landwehr_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_prussian_landwehr_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_landwehr_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_german_dragoon_sword", slot_item_req_rank, 4),
        (item_set_slot, "itm_german_dragoon_sword", slot_item_req_faction, "fac_kingdom_2"),

        # Rank 7-9: Prussian Guard & Staff
        (item_set_slot, "itm_prussian_guard_officer", slot_item_req_rank, 7),
        (item_set_slot, "itm_prussian_guard_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_guard_officer", slot_item_impression_tier, 3),
        (item_set_slot, "itm_prussian_staff_officer", slot_item_req_rank, 8),
        (item_set_slot, "itm_prussian_staff_officer", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_staff_officer", slot_item_impression_tier, 3),
        (item_set_slot, "itm_prussian_feldmarschal", slot_item_req_rank, 9),
        (item_set_slot, "itm_prussian_feldmarschal", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_prussian_feldmarschal", slot_item_impression_tier, 3),
        (item_set_slot, "itm_blucher_coat", slot_item_req_rank, 9),
        (item_set_slot, "itm_blucher_coat", slot_item_req_faction, "fac_kingdom_2"),
        (item_set_slot, "itm_blucher_coat", slot_item_impression_tier, 3),
        (item_set_slot, "itm_potzdam_pistol", slot_item_req_rank, 7),
        (item_set_slot, "itm_potzdam_pistol", slot_item_req_faction, "fac_kingdom_2"),

        # --- Habsburg / Russian Forward Supply (fac_kingdom_6) & German Alliance (fac_kingdom_5) ---
        (item_set_slot, "itm_austrian_musket", slot_item_req_rank, 1),
        (item_set_slot, "itm_austrian_musket", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_russian_musket_1808", slot_item_req_rank, 1),
        (item_set_slot, "itm_russian_musket_1808", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_austrian_infantry", slot_item_req_rank, 1),
        (item_set_slot, "itm_austrian_infantry", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_austrian_infantry", slot_item_impression_tier, 1),
        (item_set_slot, "itm_austrian_grenadier_sima", slot_item_req_rank, 3),
        (item_set_slot, "itm_austrian_grenadier_sima", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_austrian_grenadier_sima", slot_item_impression_tier, 1),
        (item_set_slot, "itm_russian_hussar_ranker", slot_item_req_rank, 2),
        (item_set_slot, "itm_russian_hussar_ranker", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_russian_hussar_ranker", slot_item_impression_tier, 1),
        (item_set_slot, "itm_brunswick_hussar", slot_item_req_rank, 1),
        (item_set_slot, "itm_brunswick_hussar", slot_item_req_faction, "fac_kingdom_5"),
        (item_set_slot, "itm_brunswick_hussar", slot_item_impression_tier, 1),

        # Rank 4-6: Austrian / Russian / German Officers
        (item_set_slot, "itm_austrian_infantry_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_austrian_infantry_officer", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_austrian_infantry_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_austrian_cuirassier_officer", slot_item_req_rank, 5),
        (item_set_slot, "itm_austrian_cuirassier_officer", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_austrian_cuirassier_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_russian_hussar_officier", slot_item_req_rank, 5),
        (item_set_slot, "itm_russian_hussar_officier", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_russian_hussar_officier", slot_item_impression_tier, 2),
        (item_set_slot, "itm_brunswicker_officer", slot_item_req_rank, 4),
        (item_set_slot, "itm_brunswicker_officer", slot_item_req_faction, "fac_kingdom_5"),
        (item_set_slot, "itm_brunswicker_officer", slot_item_impression_tier, 2),
        (item_set_slot, "itm_austrian_pistol", slot_item_req_rank, 4),
        (item_set_slot, "itm_austrian_pistol", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_russian_pistol", slot_item_req_rank, 4),
        (item_set_slot, "itm_russian_pistol", slot_item_req_faction, "fac_kingdom_6"),

        # Rank 7-9: Austrian / Russian Guard Officers
        (item_set_slot, "itm_austrian_grenadier_officer", slot_item_req_rank, 7),
        (item_set_slot, "itm_austrian_grenadier_officer", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_austrian_grenadier_officer", slot_item_impression_tier, 3),
        (item_set_slot, "itm_hungarian_hussar_officer", slot_item_req_rank, 7),
        (item_set_slot, "itm_hungarian_hussar_officer", slot_item_req_faction, "fac_kingdom_6"),
        (item_set_slot, "itm_hungarian_hussar_officer", slot_item_impression_tier, 3),
        (item_set_slot, "itm_nwe_russian_guard_off_sword", slot_item_req_rank, 7),
        (item_set_slot, "itm_nwe_russian_guard_off_sword", slot_item_req_faction, "fac_kingdom_6"),

        # Fine civilian gentleman tailcoats -> Tier 1 (decent salon attire, no penalty)
        (item_set_slot, "itm_civ1815_frak_2", slot_item_impression_tier, 1),
        (item_set_slot, "itm_civ1815_frak_5", slot_item_impression_tier, 1),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_get_rank_thresholds
    # Input: arg1 = rank (1..9)
    # Output:
    #   reg0 = merit_req
    #   reg1 = renown_req
    #   reg2 = purchase_cost (base British price; 0 = merit/monarch only)
    #   reg3 = min_faction_relation
    #   reg4 = party_companion_limit_bonus
    # -------------------------------------------------------------------------
    ("nap_get_rank_thresholds", [
        (store_script_param, ":rank", 1),
        (assign, reg0, 999999),
        (assign, reg1, 999999),
        (assign, reg2, 0),
        (assign, reg3, 0),
        (assign, reg4, 0),
        (try_begin),
            (eq, ":rank", 1),
            (assign, reg0, 50),   (assign, reg1, 20),   (assign, reg2, 0),     (assign, reg3, 0),  (assign, reg4, 0),
        (else_try),
            (eq, ":rank", 2),
            (assign, reg0, 150),  (assign, reg1, 60),   (assign, reg2, 0),     (assign, reg3, 5),  (assign, reg4, 10),
        (else_try),
            (eq, ":rank", 3),
            (assign, reg0, 350),  (assign, reg1, 120),  (assign, reg2, 0),     (assign, reg3, 10), (assign, reg4, 20),
        (else_try),
            (eq, ":rank", 4),
            (assign, reg0, 700),  (assign, reg1, 200),  (assign, reg2, 4500),  (assign, reg3, 15), (assign, reg4, 35),
        (else_try),
            (eq, ":rank", 5),
            (assign, reg0, 1200), (assign, reg1, 320),  (assign, reg2, 9000),  (assign, reg3, 20), (assign, reg4, 50),
        (else_try),
            (eq, ":rank", 6),
            (assign, reg0, 2000), (assign, reg1, 480),  (assign, reg2, 18000), (assign, reg3, 30), (assign, reg4, 70),
        (else_try),
            (eq, ":rank", 7),
            (assign, reg0, 3200), (assign, reg1, 700),  (assign, reg2, 35000), (assign, reg3, 40), (assign, reg4, 95),
        (else_try),
            (eq, ":rank", 8),
            (assign, reg0, 5000), (assign, reg1, 1000), (assign, reg2, 65000), (assign, reg3, 55), (assign, reg4, 130),
        (else_try),
            (eq, ":rank", 9),
            (assign, reg0, 8000), (assign, reg1, 1500), (assign, reg2, 0),     (assign, reg3, 75), (assign, reg4, 180),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_get_commission_price
    # Input: arg1 = target_rank (1..9), arg2 = faction_id
    # Output: reg0 = commission purchase price (0 = cannot purchase)
    # Britain (fac_kingdom_3): Rank 4-8 standard price.
    # Netherlands/Germany/Habsburg (4,5,6): Rank 4-7 at 1.2x price.
    # France (1) & Prussia (2): Merit-first; privileged purchase only Rank 4-5 at 2x price.
    # -------------------------------------------------------------------------
    ("nap_get_commission_price", [
        (store_script_param, ":target_rank", 1),
        (store_script_param, ":faction_no", 2),
        (call_script, "script_nap_get_rank_thresholds", ":target_rank"),
        (assign, ":base_cost", reg2),
        (assign, reg0, 0),
        (try_begin),
            (gt, ":base_cost", 0),
            (try_begin),
                (eq, ":faction_no", "fac_kingdom_3"),
                # Britain: Rank 4-8 open for commission purchase
                (is_between, ":target_rank", 4, 9),
                (assign, reg0, ":base_cost"),
            (else_try),
                (this_or_next|eq, ":faction_no", "fac_kingdom_1"),
                (eq, ":faction_no", "fac_kingdom_2"),
                # France & Prussia: Merit-first; limited Rank 4-5 at 2x price
                (is_between, ":target_rank", 4, 6),
                (store_mul, reg0, ":base_cost", 2),
            (else_try),
                # Netherlands / German Alliance / Habsburg: Rank 4-7 at 1.2x
                (is_between, ":target_rank", 4, 8),
                (store_mul, reg0, ":base_cost", 6),
                (val_div, reg0, 5),
            (try_end),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_store_rank_name
    # Input: arg1 = rank (0..9)
    # Output: s0 = localized rank string
    # -------------------------------------------------------------------------
    ("nap_store_rank_name", [
        (store_script_param, ":rank", 1),
        (val_clamp, ":rank", 0, 10),
        (store_add, ":str_id", "str_nap_rank_0", ":rank"),
        (str_store_string, s0, ":str_id"),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_get_uniform_impression_bonus
    # Output: reg0 = First Impression relation modifier (-5, 0, +3, +8)
    #         reg1 = attire tier (0..3)
    # -------------------------------------------------------------------------
    ("nap_get_uniform_impression_bonus", [
        (troop_get_inventory_slot, ":body_item", "trp_player", ek_body),
        (assign, reg0, -5),
        (assign, reg1, 0),
        (try_begin),
            (ge, ":body_item", 0),
            (troop_get_inventory_slot_modifier, ":imod", "trp_player", ek_body),
            (neq, ":imod", imod_tattered),
            (neq, ":imod", imod_ragged),
            (neq, ":imod", imod_crude),
            (item_get_slot, ":tier", ":body_item", slot_item_impression_tier),
            (assign, reg1, ":tier"),
            (try_begin),
                (eq, ":tier", 3),
                (assign, reg0, 8),
            (else_try),
                (eq, ":tier", 2),
                (assign, reg0, 3),
            (else_try),
                (eq, ":tier", 1),
                (assign, reg0, 0),
            (try_end),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_apply_first_impression
    # Input: arg1 = target_troop (lord or noble lady)
    # Applies attire sociology first-impression modifier once per noble.
    # -------------------------------------------------------------------------
    ("nap_apply_first_impression", [
        (store_script_param, ":target_troop", 1),
        (try_begin),
            (troop_slot_eq, ":target_troop", slot_troop_attire_impression_done, 0),
            (troop_set_slot, ":target_troop", slot_troop_attire_impression_done, 1),
            (call_script, "script_nap_get_uniform_impression_bonus"),
            (assign, ":bonus", reg0),
            (assign, ":tier", reg1),
            (try_begin),
                (neq, ":bonus", 0),
                (call_script, "script_change_player_relation_with_troop", ":target_troop", ":bonus"),
                (str_store_troop_name, s1, ":target_troop"),
                (assign, reg2, ":bonus"),
                (try_begin),
                    (eq, ":tier", 3),
                    (display_message, "str_nap_attire_msg_tier3", 0xFF88FF88),
                (else_try),
                    (eq, ":tier", 2),
                    (display_message, "str_nap_attire_msg_tier2", 0xFFAAEEFF),
                (else_try),
                    (display_message, "str_nap_attire_msg_tier0", 0xFFFF8888),
                (try_end),
            (try_end),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_depot_can_access_item
    # Input: arg1 = item_id, arg2 = depot_faction
    # Output: reg0 = 1 (accessible) / 0 (locked)
    # -------------------------------------------------------------------------
    ("nap_depot_can_access_item", [
        (store_script_param, ":item", 1),
        (store_script_param, ":depot_fac", 2),
        (assign, reg0, 0),
        (troop_get_slot, ":player_fac", "trp_player", slot_troop_rank_faction),
        (troop_get_slot, ":player_rank", "trp_player", slot_troop_military_rank),
        (item_get_slot, ":req_rank", ":item", slot_item_req_rank),
        (item_get_slot, ":req_fac", ":item", slot_item_req_faction),
        (try_begin),
            (eq, ":player_fac", ":depot_fac"),
            (ge, ":player_rank", ":req_rank"),
            (this_or_next|eq, ":req_fac", 0),
            (eq, ":req_fac", ":depot_fac"),
            (assign, reg0, 1),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_award_battle_merit
    # Called on total_victory to convert battlefield victory & renown into
    # military merit points (slot_troop_merit_points).
    # -------------------------------------------------------------------------
    ("nap_award_battle_merit", [
        (assign, ":gain", 35),
        (try_begin),
            (gt, "$g_battle_result", 0),
            (store_mul, ":bonus", "$g_battle_result", 10),
            (val_add, ":gain", ":bonus"),
        (try_end),
        (try_begin),
            (gt, "$g_enemy_party", 0),
            (party_is_active, "$g_enemy_party"),
            (party_get_num_companions, ":enemy_sz", "$g_enemy_party"),
            (val_add, ":gain", ":enemy_sz"),
        (try_end),
        (val_clamp, ":gain", 25, 220),
        (troop_get_slot, ":cur_merit", "trp_player", slot_troop_merit_points),
        (val_add, ":cur_merit", ":gain"),
        (troop_set_slot, "trp_player", slot_troop_merit_points, ":cur_merit"),
        (assign, reg1, ":gain"),
        (assign, reg2, ":cur_merit"),
        (display_message, "str_nap_merit_awarded", 0xFFDDFF99),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_depot_issue_kit
    # Input: arg1 = depot_faction, arg2 = tier (1: Rank 1-3, 2: Rank 4-6, 3: Rank 7-9)
    # Issues faction-specific historical kit after checking rank, faction & gold.
    # -------------------------------------------------------------------------
    ("nap_depot_issue_kit", [
        (store_script_param, ":depot_fac", 1),
        (store_script_param, ":kit_tier", 2),
        (troop_get_slot, ":player_rank", "trp_player", slot_troop_military_rank),
        (troop_get_slot, ":player_fac", "trp_player", slot_troop_rank_faction),
        (store_troop_gold, ":gold", "trp_player"),
        (assign, ":req_rank", 1),
        (assign, ":cost", 400),
        (try_begin),
            (eq, ":kit_tier", 2),
            (assign, ":req_rank", 4),
            (assign, ":cost", 2400),
        (else_try),
            (eq, ":kit_tier", 3),
            (assign, ":req_rank", 7),
            (assign, ":cost", 8500),
        (try_end),

        (try_begin),
            (neq, ":player_fac", ":depot_fac"),
            (display_message, "str_nap_depot_wrong_faction", 0xFFFF8888),
        (else_try),
            (lt, ":player_rank", ":req_rank"),
            (assign, reg1, ":req_rank"),
            (display_message, "str_nap_depot_rank_too_low", 0xFFFF8888),
        (else_try),
            (lt, ":gold", ":cost"),
            (assign, reg1, ":cost"),
            (display_message, "str_nap_depot_no_gold", 0xFFFF8888),
        (else_try),
            (troop_remove_gold, "trp_player", ":cost"),
            (try_begin),
                # --- France ---
                (eq, ":depot_fac", "fac_kingdom_1"),
                (try_begin),
                    (eq, ":kit_tier", 1),
                    (troop_add_item, "trp_player", "itm_french_45e_body_ranker", 0),
                    (troop_add_item, "trp_player", "itm_french_charleville_musket", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                    (troop_add_item, "trp_player", "itm_french_briquet_sabre", 0),
                (else_try),
                    (eq, ":kit_tier", 2),
                    (troop_add_item, "trp_player", "itm_french_cuirassier_officer", 0),
                    (troop_add_item, "trp_player", "itm_french_officier_cavarly_sabre", 0),
                    (troop_add_item, "trp_player", "itm_french_pistol_1777", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (else_try),
                    (troop_add_item, "trp_player", "itm_french_guard_officier", 0),
                    (troop_add_item, "trp_player", "itm_nwe_french_inf_off_sabre_garde", 0),
                    (troop_add_item, "trp_player", "itm_french_officer_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (try_end),
            (else_try),
                # --- Britain ---
                (eq, ":depot_fac", "fac_kingdom_3"),
                (try_begin),
                    (eq, ":kit_tier", 1),
                    (troop_add_item, "trp_player", "itm_british_infantry_ranker", 0),
                    (troop_add_item, "trp_player", "itm_brown_bess_musket", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                    (troop_add_item, "trp_player", "itm_british_infantry_sword", 0),
                (else_try),
                    (eq, ":kit_tier", 2),
                    (troop_add_item, "trp_player", "itm_british_officer_uniform", 0),
                    (troop_add_item, "trp_player", "itm_1796_light_cavalry_saber", 0),
                    (troop_add_item, "trp_player", "itm_light_dragoon_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (else_try),
                    (troop_add_item, "trp_player", "itm_british_guard_officer", 0),
                    (troop_add_item, "trp_player", "itm_nwe_british_officer_sword", 0),
                    (troop_add_item, "trp_player", "itm_english_dragoon_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (try_end),
            (else_try),
                # --- Prussia ---
                (eq, ":depot_fac", "fac_kingdom_2"),
                (try_begin),
                    (eq, ":kit_tier", 1),
                    (troop_add_item, "trp_player", "itm_prussian_23_infantry_nco", 0),
                    (troop_add_item, "trp_player", "itm_prussian_musket", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                    (troop_add_item, "trp_player", "itm_prussian_lance", 0),
                (else_try),
                    (eq, ":kit_tier", 2),
                    (troop_add_item, "trp_player", "itm_prussian_officer", 0),
                    (troop_add_item, "trp_player", "itm_german_dragoon_sword", 0),
                    (troop_add_item, "trp_player", "itm_flintlock_pistol_2", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (else_try),
                    (troop_add_item, "trp_player", "itm_prussian_guard_officer", 0),
                    (troop_add_item, "trp_player", "itm_german_dragoon_sword", 0),
                    (troop_add_item, "trp_player", "itm_potzdam_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (try_end),
            (else_try),
                # --- Netherlands ---
                (eq, ":depot_fac", "fac_kingdom_4"),
                (try_begin),
                    (eq, ":kit_tier", 1),
                    (troop_add_item, "trp_player", "itm_dutch_infantry", 0),
                    (troop_add_item, "trp_player", "itm_baker_rifle_musket", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                    (troop_add_item, "trp_player", "itm_british_infantry_sword", 0),
                (else_try),
                    (eq, ":kit_tier", 2),
                    (troop_add_item, "trp_player", "itm_dutch_carabineer", 0),
                    (troop_add_item, "trp_player", "itm_1796_light_cavalry_saber", 0),
                    (troop_add_item, "trp_player", "itm_light_dragoon_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (else_try),
                    (troop_add_item, "trp_player", "itm_dutch_officer", 0),
                    (troop_add_item, "trp_player", "itm_nwe_british_officer_sword", 0),
                    (troop_add_item, "trp_player", "itm_english_dragoon_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (try_end),
            (else_try),
                # --- German Alliance ---
                (eq, ":depot_fac", "fac_kingdom_5"),
                (try_begin),
                    (eq, ":kit_tier", 1),
                    (troop_add_item, "trp_player", "itm_brunswick_hussar", 0),
                    (troop_add_item, "trp_player", "itm_jaeger_rifle_musket", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                    (troop_add_item, "trp_player", "itm_german_dragoon_sword", 0),
                (else_try),
                    (eq, ":kit_tier", 2),
                    (troop_add_item, "trp_player", "itm_brunswicker_officer", 0),
                    (troop_add_item, "trp_player", "itm_german_dragoon_sword", 0),
                    (troop_add_item, "trp_player", "itm_potzdam_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (else_try),
                    (troop_add_item, "trp_player", "itm_prussian_staff_officer", 0),
                    (troop_add_item, "trp_player", "itm_german_dragoon_sword", 0),
                    (troop_add_item, "trp_player", "itm_potzdam_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (try_end),
            (else_try),
                # --- Habsburg & Russian Forward Depot (fac_kingdom_6 / fallback) ---
                (try_begin),
                    (eq, ":kit_tier", 1),
                    (troop_add_item, "trp_player", "itm_austrian_infantry", 0),
                    (troop_add_item, "trp_player", "itm_russian_musket_1808", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                    (troop_add_item, "trp_player", "itm_nomad_bow", 0),
                    (troop_add_item, "trp_player", "itm_khergit_arrows", 0),
                (else_try),
                    (eq, ":kit_tier", 2),
                    (troop_add_item, "trp_player", "itm_austrian_cuirassier_officer", 0),
                    (troop_add_item, "trp_player", "itm_russian_hussar_sabre", 0),
                    (troop_add_item, "trp_player", "itm_russian_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (else_try),
                    (troop_add_item, "trp_player", "itm_austrian_grenadier_officer", 0),
                    (troop_add_item, "trp_player", "itm_nwe_russian_guard_off_sword", 0),
                    (troop_add_item, "trp_player", "itm_austrian_pistol", 0),
                    (troop_add_item, "trp_player", "itm_cartridges", 0),
                (try_end),
            (try_end),
            (display_message, "str_nap_depot_issued", 0xFF88FF88),
        (try_end),
    ]),

    # =========================================================================
    # PR #26-B: 1815 Fiscal Pressure, 4x Wages + Subsidies, Merchant Credit,
    # Marriage Stipend, Vendee Royalist Revolt & British Sterling Subsidies
    # =========================================================================

    # -------------------------------------------------------------------------
    # script_nap_init_fiscal_state
    # Called once from script_game_start. Records baseline center count for
    # each kingdom and initializes weekly army subsidy rates to 70%.
    # -------------------------------------------------------------------------
    ("nap_init_fiscal_state", [
        (try_for_range, ":fac", npc_kingdoms_begin, npc_kingdoms_end),
            (assign, ":cnt", 0),
            (try_for_range, ":center", walled_centers_begin, walled_centers_end),
                (store_faction_of_party, ":cfac", ":center"),
                (eq, ":cfac", ":fac"),
                (val_add, ":cnt", 1),
            (try_end),
            (faction_set_slot, ":fac", slot_faction_initial_centers, ":cnt"),
            (faction_set_slot, ":fac", slot_faction_fiscal_pressure, 15),
            (faction_set_slot, ":fac", slot_faction_subsidy_rate, 70),
            (faction_set_slot, ":fac", slot_faction_overextension, 0),
        (try_end),
        # France starts the Hundred Days already under mild fiscal strain (La Rente depressed)
        (faction_set_slot, "fac_kingdom_1", slot_faction_fiscal_pressure, 25),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_get_player_effective_subsidy
    # Output: reg0 = effective weekly wage subsidy % (0..75)
    # Only active when player holds an enlisted rank (>=1) in a valid kingdom.
    # -------------------------------------------------------------------------
    ("nap_get_player_effective_subsidy", [
        (assign, reg0, 0),
        (troop_get_slot, ":rank", "trp_player", slot_troop_military_rank),
        (troop_get_slot, ":rfac", "trp_player", slot_troop_rank_faction),
        (try_begin),
            (ge, ":rank", 1),
            (is_between, ":rfac", npc_kingdoms_begin, npc_kingdoms_end),
            (faction_get_slot, ":base_sub", ":rfac", slot_faction_subsidy_rate),
            (try_begin),
                (le, ":base_sub", 0),
                # Safety fallback for loaded pre-PR26B saves
                (assign, ":base_sub", 70),
            (try_end),
            # When treasury is healthy (>= 50%), higher ranks add up to +5% (capped at 75%)
            (try_begin),
                (ge, ":base_sub", 50),
                (store_div, ":rank_bonus", ":rank", 2),
                (val_add, ":base_sub", ":rank_bonus"),
                (val_clamp, ":base_sub", 0, nap_base_subsidy_max),
            (try_end),
            (assign, reg0, ":base_sub"),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_weekly_fiscal_tick
    # Triggered every 168 hours from module_simple_triggers.py.
    # 1) Computes France (fac_kingdom_1) fiscal pressure (overextension + field army + player impact)
    # 2) Adjusts France subsidy rate (70 -> 40 -> 15) & La Rente warning
    # 3) Triggers Vendee Royalist Insurgents in French rear when pressure >= 65
    # 4) Triggers British Sterling Subsidies to Coalition + Russian Steppe Raiders when pressure >= 50
    # 5) Settles Player noble marriage stipend & merchant credit weekly interest (10%)
    # -------------------------------------------------------------------------
    ("nap_weekly_fiscal_tick", [
        # Ensure baseline initialized even on older saves
        (faction_get_slot, ":fr_init", "fac_kingdom_1", slot_faction_initial_centers),
        (try_begin),
            (le, ":fr_init", 0),
            (call_script, "script_nap_init_fiscal_state"),
            (faction_get_slot, ":fr_init", "fac_kingdom_1", slot_faction_initial_centers),
        (try_end),

        # --- 1. Compute France (fac_kingdom_1) fiscal pressure ---
        (assign, ":fr_centers", 0),
        (try_for_range, ":center", walled_centers_begin, walled_centers_end),
            (store_faction_of_party, ":cfac", ":center"),
            (eq, ":cfac", "fac_kingdom_1"),
            (val_add, ":fr_centers", 1),
        (try_end),

        (store_sub, ":overext", ":fr_centers", ":fr_init"),
        (val_max, ":overext", 0),
        (faction_set_slot, "fac_kingdom_1", slot_faction_overextension, ":overext"),

        # Count active French field army strength (lords + player if serving France)
        (assign, ":fr_troops", 0),
        (try_for_range, ":lord", active_npcs_begin, active_npcs_end),
            (troop_slot_eq, ":lord", slot_troop_occupation, slto_kingdom_hero),
            (store_troop_faction, ":lfac", ":lord"),
            (eq, ":lfac", "fac_kingdom_1"),
            (troop_get_slot, ":lparty", ":lord", slot_troop_leaded_party),
            (gt, ":lparty", 0),
            (party_is_active, ":lparty"),
            (party_get_num_companions, ":psz", ":lparty"),
            (val_add, ":fr_troops", ":psz"),
        (try_end),

        (assign, ":player_fr_load", 0),
        (try_begin),
            (this_or_next|eq, "$players_kingdom", "fac_kingdom_1"),
            (troop_slot_eq, "trp_player", slot_troop_rank_faction, "fac_kingdom_1"),
            (party_get_num_companions, ":pl_sz", "p_main_party"),
            (val_add, ":fr_troops", ":pl_sz"),
            (troop_get_slot, ":pl_renown", "trp_player", slot_troop_renown),
            (store_div, ":player_fr_load", ":pl_renown", 80),
            (val_clamp, ":player_fr_load", 0, 20),
        (try_end),

        # Pressure formula: base 20 + overextension * 12 + fr_troops / 50 + player_fr_load
        (assign, ":pressure", 20),
        (store_mul, ":ext_pen", ":overext", 12),
        (val_add, ":pressure", ":ext_pen"),
        (store_div, ":army_pen", ":fr_troops", 50),
        (val_add, ":pressure", ":army_pen"),
        (val_add, ":pressure", ":player_fr_load"),
        (val_clamp, ":pressure", 0, 100),
        (faction_set_slot, "fac_kingdom_1", slot_faction_fiscal_pressure, ":pressure"),

        # --- 2. Tiered French Subsidy Rate & La Rente Bond Notification ---
        (store_sub, ":la_rente", 78, ":pressure"),
        (val_div, ":la_rente", 2),
        (val_add, ":la_rente", 35),
        (val_clamp, ":la_rente", 40, 75),
        (assign, reg21, ":pressure"),
        (assign, reg22, ":la_rente"),

        (try_begin),
            (lt, ":pressure", 40),
            (faction_set_slot, "fac_kingdom_1", slot_faction_subsidy_rate, 70),
        (else_try),
            (lt, ":pressure", 70),
            (faction_set_slot, "fac_kingdom_1", slot_faction_subsidy_rate, 40),
            (display_message, "str_nap_fiscal_warn_strain", 0xFFFFCC66),
        (else_try),
            (faction_set_slot, "fac_kingdom_1", slot_faction_subsidy_rate, 15),
            (display_message, "str_nap_fiscal_warn_crisis", 0xFFFF6666),
        (try_end),

        # --- 3. Rear-Area Containment: Vendee Royalist Revolt (pressure >= 65 or overext >= 2) ---
        (try_begin),
            (this_or_next|ge, ":pressure", 65),
            (ge, ":overext", 2),
            (store_num_parties_of_template, ":num_vendee", "pt_vendee_royalist_rebels"),
            (lt, ":num_vendee", 3),
            (assign, ":spawn_center", "p_town_1"),
            (store_random_in_range, ":r_sp", 0, 2),
            (try_begin),
                (eq, ":r_sp", 1),
                (assign, ":spawn_center", "p_town_4"),
            (try_end),
            (set_spawn_radius, 4),
            (spawn_around_party, ":spawn_center", "pt_vendee_royalist_rebels"),
            (assign, ":rebel_p", reg0),
            (party_set_faction, ":rebel_p", "fac_kingdom_3"),
            (party_set_ai_behavior, ":rebel_p", ai_bhvr_patrol_location),
            (party_set_ai_object, ":rebel_p", ":spawn_center"),
            (display_message, "str_nap_vendee_uprising_msg", 0xFFFF8844),
        (else_try),
            # Disband stale Vendee insurgent bands once French fiscal pressure eases (<50) and overextension clears
            (lt, ":pressure", 50),
            (le, ":overext", 0),
            (try_for_parties, ":cur_p"),
                (party_is_active, ":cur_p"),
                (party_get_template_id, ":cur_tpl", ":cur_p"),
                (eq, ":cur_tpl", "pt_vendee_royalist_rebels"),
                (remove_party, ":cur_p"),
            (try_end),
        (try_end),

        # --- 4. Coalition Lever: British Sterling Subsidies (pressure >= 50 or overext >= 2) ---
        (try_begin),
            (this_or_next|ge, ":pressure", 50),
            (ge, ":overext", 2),
            # Inject British sterling into Prussia, Netherlands, German Alliance & Habsburg lords
            (assign, ":reinforced", 0),
            (try_for_range, ":lord", active_npcs_begin, active_npcs_end),
                (lt, ":reinforced", 6),
                (troop_slot_eq, ":lord", slot_troop_occupation, slto_kingdom_hero),
                (store_troop_faction, ":lfac", ":lord"),
                (neq, ":lfac", "fac_kingdom_1"),
                (is_between, ":lfac", npc_kingdoms_begin, npc_kingdoms_end),
                (troop_get_slot, ":w", ":lord", slot_troop_wealth),
                (val_add, ":w", 2500),
                (troop_set_slot, ":lord", slot_troop_wealth, ":w"),
                (troop_get_slot, ":lparty", ":lord", slot_troop_leaded_party),
                (try_begin),
                    (gt, ":lparty", 0),
                    (party_is_active, ":lparty"),
                    (party_get_num_companions, ":psz", ":lparty"),
                    (lt, ":psz", 90),
                    (call_script, "script_cf_reinforce_party", ":lparty"),
                    (val_add, ":reinforced", 1),
                (try_end),
            (try_end),
            # Also accelerate Russian Steppe Flying Detachments (PR #25) on Coalition flank
            (store_num_parties_of_template, ":num_steppe", "pt_russian_steppe_raiders"),
            (try_begin),
                (lt, ":num_steppe", 3),
                (set_spawn_radius, 3),
                (spawn_around_party, "p_castle_5", "pt_russian_steppe_raiders"),
                (assign, ":steppe_p", reg0),
                (party_set_faction, ":steppe_p", "fac_kingdom_2"),
                (party_set_ai_behavior, ":steppe_p", ai_bhvr_patrol_location),
                (party_set_ai_object, ":steppe_p", "p_castle_6"),
            (try_end),
            (display_message, "str_nap_british_sterling_msg", 0xFF88CCFF),
        (try_end),

        # --- 5. Player Noble Marriage Stipend & Merchant Credit Weekly Interest ---
        (try_begin),
            (troop_slot_ge, "trp_player", slot_troop_spouse, 0),
            (assign, ":stipend", 1200),
            (call_script, "script_nap_get_uniform_impression_bonus"),
            (try_begin),
                (eq, reg1, 3),
                (troop_slot_ge, "trp_player", slot_troop_renown, 500),
                (assign, ":stipend", 2000),
            (try_end),
            (troop_add_gold, "trp_player", ":stipend"),
            (assign, reg23, ":stipend"),
            (display_message, "str_nap_marriage_stipend_msg", 0xFF88FF88),
        (try_end),

        (troop_get_slot, ":debt", "trp_player", slot_troop_merchant_debt),
        (try_begin),
            (gt, ":debt", 0),
            (store_div, ":interest", ":debt", 10),
            (val_max, ":interest", 100),
            (val_add, ":debt", ":interest"),
            (troop_set_slot, "trp_player", slot_troop_merchant_debt, ":debt"),
            (assign, reg24, ":interest"),
            (assign, reg25, ":debt"),
            (display_message, "str_nap_merchant_interest_msg", 0xFFFFAA66),
            (try_begin),
                (gt, ":debt", 30000),
                (call_script, "script_change_player_honor", -1),
                (display_message, "str_nap_merchant_default_msg", 0xFFFF5555),
            (try_end),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_merchant_borrow
    # Input: arg1 = amount (e.g. 3000)
    # Credit ceiling scales with Attire Sociology tier:
    #   Tier 0/1: 9,000 Francs | Tier 2: 15,000 Francs | Tier 3: 25,000 Francs
    # -------------------------------------------------------------------------
    ("nap_merchant_borrow", [
        (store_script_param, ":amt", 1),
        (troop_get_slot, ":debt", "trp_player", slot_troop_merchant_debt),
        (call_script, "script_nap_get_uniform_impression_bonus"),
        (assign, ":ceiling", 9000),
        (try_begin),
            (eq, reg1, 3),
            (assign, ":ceiling", 25000),
        (else_try),
            (eq, reg1, 2),
            (assign, ":ceiling", 15000),
        (try_end),
        (store_add, ":new_debt", ":debt", ":amt"),
        (try_begin),
            (le, ":new_debt", ":ceiling"),
            (troop_set_slot, "trp_player", slot_troop_merchant_debt, ":new_debt"),
            (troop_add_gold, "trp_player", ":amt"),
            (assign, reg1, ":amt"),
            (assign, reg2, ":new_debt"),
            (display_message, "str_nap_credit_borrowed", 0xFF88FF88),
        (else_try),
            (assign, reg1, ":ceiling"),
            (display_message, "str_nap_credit_limit_hit", 0xFFFF8888),
        (try_end),
    ]),

    # -------------------------------------------------------------------------
    # script_nap_merchant_repay
    # Input: arg1 = amount (0 = repay full debt)
    # -------------------------------------------------------------------------
    ("nap_merchant_repay", [
        (store_script_param, ":amt", 1),
        (troop_get_slot, ":debt", "trp_player", slot_troop_merchant_debt),
        (store_troop_gold, ":gold", "trp_player"),
        (try_begin),
            (le, ":debt", 0),
            (display_message, "str_nap_credit_no_debt", 0xFFAAEEFF),
        (else_try),
            (try_begin),
                (this_or_next|le, ":amt", 0),
                (gt, ":amt", ":debt"),
                (assign, ":amt", ":debt"),
            (try_end),
            (try_begin),
                (lt, ":gold", ":amt"),
                (assign, reg1, ":amt"),
                (display_message, "str_nap_depot_no_gold", 0xFFFF8888),
            (else_try),
                (troop_remove_gold, "trp_player", ":amt"),
                (val_sub, ":debt", ":amt"),
                (troop_set_slot, "trp_player", slot_troop_merchant_debt, ":debt"),
                (assign, reg1, ":amt"),
                (assign, reg2, ":debt"),
                (display_message, "str_nap_credit_repaid", 0xFF88FF88),
            (try_end),
        (try_end),
    ]),
]
