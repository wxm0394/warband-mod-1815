# Napoleonic 1815 Battle Mechanics Module
# Integrates:
#   1. Motomataru Formations (J=Ranks, K=Tight Line, L=Wedge, ;=Square, U=Undo) & FormAI (from ACWR)
#   2. MadVader Deathcam (from ACWR)
#   3. Line Infantry Volley Fire toggle (V key)
#   4. AI Auto-Bayonet switching for itp_next_item_as_melee muskets
#   5. ACWR-style AOE Explosion with distance-falloff damage & knockdown shockwave (Grenades & 12lb Cannon)

from header_common import *
from header_operations import *
from header_mission_templates import *
from header_items import *
from header_triggers import *
from module_constants import *
from ID_animations import *

# ============================================================================
# 1. ACWR MadVader Deathcam
# ============================================================================
## MadVader deathcam begin
common_init_deathcam = (
   0, 0, ti_once,
   [],
   [
      (assign, "$pop_camera_on", 0),
      # mouse center coordinates (non-windowed)
      (assign, "$pop_camera_mouse_center_x", 500),
      (assign, "$pop_camera_mouse_center_y", 375),
      # last recorded mouse coordinates
      (assign, "$pop_camera_mouse_x", "$pop_camera_mouse_center_x"),
      (assign, "$pop_camera_mouse_y", "$pop_camera_mouse_center_y"),
      # counts how many cycles the mouse stays in the same position, to determine new center in windowed mode
      (assign, "$pop_camera_mouse_counter", 0),
      # Add rotation bounds to prevent gyroscopic behavior
      (assign, "$pop_camera_rotx", 0),
      (assign, "$pop_camera_roty", 0),
      # Menu fix variables
      (assign, "$pop_camera_menu_was_open", 0),  # Track if menu was open last frame
   ]
)

common_start_deathcam = (
   0, 4, ti_once, # 4 seconds delay before the camera activates
   [
     (main_hero_fallen),
     (eq, "$pop_camera_on", 0),
   ],
   [
      (get_player_agent_no, ":player_agent"),
      (agent_get_position, pos1, ":player_agent"),
      (position_get_x, ":pos_x", pos1),
      (position_get_y, ":pos_y", pos1),
      (init_position, pos47),
      (position_set_x, pos47, ":pos_x"),
      (position_set_y, pos47, ":pos_y"),
      (position_set_z_to_ground_level, pos47),
      (position_move_z, pos47, 250),
      # Reset camera mode and rotation before setting new position
      (mission_cam_set_mode, 1, 0, 0),
      (mission_cam_set_position, pos47),
      # Reset rotation variables to prevent accumulation
      (assign, "$pop_camera_rotx", 0),
      (assign, "$pop_camera_roty", 0),
      (assign, "$pop_camera_on", 1),
      (get_player_agent_no, ":player_agent"),
      (agent_get_team, ":deathcam_player_team", ":player_agent"),
      (call_script, "script_formation_end", ":deathcam_player_team", grc_infantry),
      (call_script, "script_formation_end", ":deathcam_player_team", grc_archers),
      (call_script, "script_formation_end", ":deathcam_player_team", grc_cavalry),
      (team_give_order, ":deathcam_player_team", grc_everyone, mordr_stand_ground),
      (team_give_order, ":deathcam_player_team", grc_everyone, mordr_fire_at_will),
   ]
)

common_start_deathcam_custom = (
   0, 4, ti_once, # 4 seconds delay before the camera activates
   [
     (main_hero_fallen),
     (eq, "$pop_camera_on", 0),
   ],
   [
      (get_player_agent_no, ":player_agent"),
      (agent_get_position, pos1, ":player_agent"),
      (position_get_x, ":pos_x", pos1),
      (position_get_y, ":pos_y", pos1),
      (init_position, pos47),
      (position_set_x, pos47, ":pos_x"),
      (position_set_y, pos47, ":pos_y"),
      (position_set_z_to_ground_level, pos47),
      (position_move_z, pos47, 250),
      # Reset camera mode and rotation before setting new position
      (mission_cam_set_mode, 1, 0, 0),
      (mission_cam_set_position, pos47),
      # Reset rotation variables to prevent accumulation
      (assign, "$pop_camera_rotx", 0),
      (assign, "$pop_camera_roty", 0),
      (assign, "$pop_camera_on", 1),
      (get_player_agent_no, ":player_agent"),
      (agent_get_team, ":deathcam_player_team", ":player_agent"),
      (team_give_order, ":deathcam_player_team", grc_everyone, mordr_charge),
      (team_give_order, ":deathcam_player_team", grc_everyone, mordr_fire_at_will),
   ]
)

common_move_deathcam = (
   0, 0, 0,
   [
      (eq, "$pop_camera_on", 1),
      (this_or_next|game_key_clicked, gk_move_forward),
      (this_or_next|game_key_is_down, gk_move_forward),
      (this_or_next|game_key_clicked, gk_move_backward),
      (this_or_next|game_key_is_down, gk_move_backward),
      (this_or_next|game_key_clicked, gk_move_left),
      (this_or_next|game_key_is_down, gk_move_left),
      (this_or_next|game_key_clicked, gk_move_right),
      (this_or_next|game_key_is_down, gk_move_right),
      (this_or_next|key_clicked, key_e),
      (this_or_next|key_is_down, key_e),
      (this_or_next|key_clicked, key_x),
      (key_is_down, key_x),
   ],
   [
      (mission_cam_get_position, pos47),
      (assign, ":move_x", 0),
      (assign, ":move_y", 0),
      (assign, ":move_z", 0),
      
      (try_begin),
        (this_or_next|game_key_clicked, gk_move_forward),
        (game_key_is_down, gk_move_forward),
        (assign, ":move_y", 10),
      (try_end),
      (try_begin),
        (this_or_next|game_key_clicked, gk_move_backward),
        (game_key_is_down, gk_move_backward),
        (assign, ":move_y", -10),
      (try_end),
      (try_begin),
        (this_or_next|game_key_clicked, gk_move_left),
        (game_key_is_down, gk_move_left),
        (assign, ":move_x", -10),
      (try_end),
      (try_begin),
        (this_or_next|game_key_clicked, gk_move_right),
        (game_key_is_down, gk_move_right),
        (assign, ":move_x", 10),
      (try_end),
      (try_begin),
        (this_or_next|key_clicked, key_e),
        (key_is_down, key_e),
        (assign, ":move_z", 10),
      (try_end),
      (try_begin),
        (this_or_next|key_clicked, key_x),
        (key_is_down, key_x),
        (assign, ":move_z", -10),
      (try_end),

      (position_move_x, pos47, ":move_x"),
      (position_move_y, pos47, ":move_y"),
      (position_move_z, pos47, ":move_z"),
      (mission_cam_set_position, pos47),
   ]
)

deathcam_mouse_deadzone = 2 #set this to a positive number (MV: 2 or 3 works well for me, but needs testing on other people's PCs)

common_deathcam_menu_fix = (
   0, 0, 0,
   [
      (eq, "$pop_camera_on", 1),
   ],
   [
      (try_begin),
        # Menu just opened: freeze mouse-look by recentering on current cursor position
        (is_presentation_active, "prsnt_battle"),
        (eq, "$pop_camera_menu_was_open", 0),
        (mouse_get_position, pos1),
        (position_get_x, ":mouse_x", pos1),
        (position_get_y, ":mouse_y", pos1),
        (assign, "$pop_camera_mouse_center_x", ":mouse_x"),
        (assign, "$pop_camera_mouse_center_y", ":mouse_y"),
        (assign, "$pop_camera_menu_was_open", 1),
      (else_try),
        # Menu just closed: re-sync tracking so the first frame after close has zero delta
        (neg|is_presentation_active, "prsnt_battle"),
        (eq, "$pop_camera_menu_was_open", 1),
        (mouse_get_position, pos1),
        (position_get_x, ":mouse_x", pos1),
        (position_get_y, ":mouse_y", pos1),
        (assign, "$pop_camera_mouse_x", ":mouse_x"),
        (assign, "$pop_camera_mouse_y", ":mouse_y"),
        (assign, "$pop_camera_mouse_center_x", ":mouse_x"),
        (assign, "$pop_camera_mouse_center_y", ":mouse_y"),
        (assign, "$pop_camera_mouse_counter", 0),
        (assign, "$pop_camera_menu_was_open", 0),
      (try_end),
   ]
)

common_rotate_deathcam = (
   0, 0, 0,
   [
      (eq, "$pop_camera_on", 1),
      (neg|is_presentation_active, "prsnt_battle"),
      (mouse_get_position, pos1),
      (set_fixed_point_multiplier, 1000),
      (position_get_x, reg1, pos1),
      (position_get_y, reg2, pos1),
      (this_or_next|neq, reg1, "$pop_camera_mouse_center_x"),
      (neq, reg2, "$pop_camera_mouse_center_y"),
   ],
   [
      (assign, ":continue", 1),
      (try_begin),
        (eq, reg1, "$pop_camera_mouse_x"),
        (eq, reg2, "$pop_camera_mouse_y"),
        (val_add, "$pop_camera_mouse_counter", 1),
        (try_begin),
          (gt, "$pop_camera_mouse_counter", 50),
          (assign, "$pop_camera_mouse_center_x", reg1),
          (assign, "$pop_camera_mouse_center_y", reg2),
          (assign, "$pop_camera_mouse_counter", 0),
        (try_end),
        (assign, ":continue", 0),
      (try_end),
      (eq, ":continue", 1),
      (assign, "$pop_camera_mouse_counter", 0),
      (assign, "$pop_camera_mouse_x", reg1),
      (assign, "$pop_camera_mouse_y", reg2),

      (mission_cam_get_position, pos47),

      # --- Read the ACTUAL current rotation from the position register ---
      (position_get_rotation_around_x, ":cur_rot_x", pos47),

      (store_sub, ":shift", "$pop_camera_mouse_center_x", reg1),
      (store_sub, ":shift_vertical", reg2, "$pop_camera_mouse_center_y"),

      (try_for_range, ":pass", 0, 2),
        (try_begin),
          (eq, ":pass", 1),
          (assign, ":shift", ":shift_vertical"),
        (try_end),
        (this_or_next|lt, ":shift", -deathcam_mouse_deadzone),
        (gt, ":shift", deathcam_mouse_deadzone),

        (assign, ":sign", 1),
        (try_begin),
          (lt, ":shift", 0),
          (assign, ":sign", -1),
        (try_end),
        (val_abs, ":shift"),
        (val_sub, ":shift", deathcam_mouse_deadzone),
        (convert_to_fixed_point, ":shift"),
        (store_sqrt, ":shift", ":shift"),
        (convert_from_fixed_point, ":shift"),
        (val_clamp, ":shift", 1, 6),
        (val_mul, ":shift", ":sign"),

        (try_begin),
          (eq, ":pass", 0),
          # Yaw rotation (left/right)
          (store_mul, ":minusrotx", ":cur_rot_x", -1),
          (position_rotate_x, pos47, ":minusrotx"),
          (position_rotate_z, pos47, ":shift"),
          (position_rotate_x, pos47, ":cur_rot_x"),
          # Update the tracked rotation for bounds checking
          (val_add, "$pop_camera_roty", ":shift"),
          (val_clamp, "$pop_camera_roty", -90, 90),
        (try_end),
        (try_begin),
          (eq, ":pass", 1),
          # Pitch rotation (up/down)
          (position_rotate_x, pos47, ":shift"),
          (val_add, "$pop_camera_rotx", ":shift"),
          (val_clamp, "$pop_camera_rotx", -180, 180),
        (try_end),
      (try_end),
      (mission_cam_set_position, pos47),
   ]
)

common_vader_deathcam = [
    common_init_deathcam,
    common_start_deathcam,
    common_deathcam_menu_fix,
    common_move_deathcam,
    common_rotate_deathcam,
]

common_vader_deathcam_custom = [
    common_init_deathcam,
    common_start_deathcam_custom,
    common_deathcam_menu_fix,
    common_move_deathcam,
    common_rotate_deathcam,
]

## MadVader deathcam end

# ============================================================================
# 2. ACWR Motomataru Formations + FormAI Triggers
# ============================================================================
formations_mission_start = (
  ti_before_mission_start, 0, 0, [], [
        #(assign, "$gk_order", 0),
        #(assign, "$gk_order_hold_over_there", 0),
        (assign, "$autorotate_at_player", formation_autorotate_at_player),
        (assign, "$infantry_formation_type", formation_default),        #type set by first call; depends on faction
        (assign, "$archer_formation_type", formation_default),
        (assign, "$cavalry_formation_type", formation_default),
        (assign, "$infantry_space", formation_start_spread_out),        #give a little extra space for ease of forming up
        (assign, "$archer_space", formation_start_spread_out),
        (assign, "$cavalry_space", 0),
#       (assign, "$fclock", 1),
])

# Start troops in formation
formations_start_troops_in_formation = (
  0, formation_delay_for_spawn, ti_once, [], [
        (get_player_agent_no, "$fplayer_agent_no"),
        (agent_get_team, "$fplayer_team_no", "$fplayer_agent_no"),
        (call_script, "script_store_battlegroup_data"),

        #get team fixed data
        (assign, ":team0_avg_faction", 0),
        (assign, ":team1_avg_faction", 0),
        (assign, ":team2_avg_faction", 0),
        (assign, ":team3_avg_faction", 0),
        (try_for_agents, ":cur_agent"),
                (agent_is_human, ":cur_agent"),
                (agent_get_team, ":cur_team", ":cur_agent"),
                (agent_get_troop_id, ":cur_troop", ":cur_agent"),
                (store_troop_faction, ":cur_faction", ":cur_troop"),
                (try_begin),
                        (eq, ":cur_team", 0),
                        (val_add, ":team0_avg_faction", ":cur_faction"),
                (else_try),
                        (eq, ":cur_team", 1),
                        (val_add, ":team1_avg_faction", ":cur_faction"),
                (else_try),
                        (eq, ":cur_team", 2),
                        (val_add, ":team2_avg_faction", ":cur_faction"),
                (else_try),
                        (eq, ":cur_team", 3),
                        (val_add, ":team3_avg_faction", ":cur_faction"),
                (try_end),
        (try_end),
        (try_begin),
                (gt, "$team0_size", 0),
                (team_get_leader, ":fleader", 0),
                (try_begin),
                        (ge, ":fleader", 0),
                        (agent_get_troop_id, ":fleader_troop", ":fleader"),
                        (store_troop_faction, "$team0_faction", ":fleader_troop"),
                (else_try),
                        (store_mul, "$team0_faction", ":team0_avg_faction", 10),
                        (val_div, "$team0_faction", "$team0_size"),
                        (val_add, "$team0_faction", 5),
                        (val_div, "$team0_faction", 10),
                (try_end),
        (try_end),
        (try_begin),
                (gt, "$team1_size", 0),
                (team_get_leader, ":fleader", 1),
                (try_begin),
                        (ge, ":fleader", 0),
                        (agent_get_troop_id, ":fleader_troop", ":fleader"),
                        (store_troop_faction, "$team1_faction", ":fleader_troop"),
                (else_try),
                        (store_mul, "$team1_faction", ":team1_avg_faction", 10),
                        (val_div, "$team1_faction", "$team1_size"),
                        (val_add, "$team1_faction", 5),
                        (val_div, "$team1_faction", 10),
                (try_end),
        (try_end),
        (try_begin),
                (gt, "$team2_size", 0),
                (team_get_leader, ":fleader", 2),
                (try_begin),
                        (ge, ":fleader", 0),
                        (agent_get_troop_id, ":fleader_troop", ":fleader"),
                        (store_troop_faction, "$team2_faction", ":fleader_troop"),
                (else_try),
                        (store_mul, "$team2_faction", ":team2_avg_faction", 10),
                        (val_div, "$team2_faction", "$team2_size"),
                        (val_add, "$team2_faction", 5),
                        (val_div, "$team2_faction", 10),
                (try_end),
        (try_end),
        (try_begin),
                (gt, "$team3_size", 0),
                (team_get_leader, ":fleader", 3),
                (try_begin),
                        (ge, ":fleader", 0),
                        (agent_get_troop_id, ":fleader_troop", ":fleader"),
                        (store_troop_faction, "$team3_faction", ":fleader_troop"),
                (else_try),
                        (store_mul, "$team3_faction", ":team3_avg_faction", 10),
                        (val_div, "$team3_faction", "$team3_size"),
                        (val_add, "$team3_faction", 5),
                        (val_div, "$team3_faction", 10),
                (try_end),
        (try_end),

        #(display_message, "@Forming ranks."),
        ##keep cavalry on the map
        #(call_script, "script_battlegroup_get_size", "$fplayer_team_no", grc_cavalry),
        #(val_mul, reg0, 2),
        #(convert_to_fixed_point, reg0),
        #(store_sqrt, ":depth_cavalry", reg0),
        #(convert_from_fixed_point, ":depth_cavalry"),
        #(val_sub, ":depth_cavalry", 1),
        #(store_mul, reg0, "$cavalry_space", 50),
        #(val_add, reg0, 250),
        #(val_mul, ":depth_cavalry", reg0),
        #(store_mul, reg0, "$infantry_space", 50),
        #(val_add, reg0, formation_minimum_spacing),
        #(val_mul, reg0, 2),
        #(val_sub, ":depth_cavalry", reg0),
        #(try_begin),
        #       (gt, ":depth_cavalry", 0),
        #       (agent_get_position, pos49, "$fplayer_agent_no"),
        #       (copy_position, pos2, pos49),
        #       (call_script, "script_team_get_position_of_enemies", pos60, "$fplayer_team_no", grc_everyone),
        #       (call_script, "script_point_y_toward_position", pos2, pos60),
        #       (position_move_y, pos2, ":depth_cavalry"),
        #       (agent_set_position, "$fplayer_agent_no", pos2),        #fake out script_cf_formation
        #(try_end),
    #
        #(call_script, "script_get_default_formation", "$fplayer_team_no"),
        #(call_script, "script_player_attempt_formation", grc_infantry, reg0),
        #(call_script, "script_player_attempt_formation", grc_cavalry, formation_wedge),
        #(call_script, "script_player_attempt_formation", grc_archers, formation_default),
        #(try_begin),
        #       (gt, ":depth_cavalry", 0),
        #       (agent_set_position, "$fplayer_agent_no", pos49),
        #(try_end),

        #(set_show_messages, 0),
        #(try_for_range, reg0, 3, 9),
        #       (team_give_order, "$fplayer_team_no", reg0, mordr_hold),
        #(try_end),

        #init troops for when formation ends
        #(try_for_range, reg0, 0, "$infantry_space"),
        #       (team_give_order, "$fplayer_team_no", grc_infantry, mordr_spread_out),
        #(try_end),
        #(try_for_range, reg0, 0, "$archer_space"),
        #       (team_give_order, "$fplayer_team_no", grc_archers, mordr_spread_out),
        #(try_end),
        #(try_for_range, reg0, 0, "$cavalry_space"),
        #       (team_give_order, "$fplayer_team_no", grc_cavalry, mordr_spread_out),
        #(try_end),
        #(set_show_messages, 1),
])

#form ranks command
formations_form_ranks_command = (
  0, 0, 1, [(key_clicked, key_for_ranks)], [
        (assign, "$fclock", 1),
        (call_script, "script_player_attempt_formation", grc_infantry, formation_ranks),
        (call_script, "script_player_attempt_formation", grc_archers, formation_ranks)
])

#form shield wall command
formations_form_shield_wall_command = (
  0, 0, 1, [(key_clicked, key_for_shieldwall)], [
        (assign, "$fclock", 1),
        (call_script, "script_player_attempt_formation", grc_infantry, formation_shield)
])

#form wedge command
formations_form_wedge_command = (
  0, 0, 1, [(key_clicked, key_for_wedge)], [
        (assign, "$fclock", 1),
        (call_script, "script_player_attempt_formation", grc_infantry, formation_wedge),
        (call_script, "script_player_attempt_formation", grc_cavalry, formation_wedge)
])

#form square command
formations_form_square_command = (
  0, 0, 1, [(key_clicked, key_for_square)], [
        (assign, "$fclock", 1),
        (call_script, "script_player_attempt_formation", grc_infantry, formation_square)
])

#end formation command
formations_end_formation_command = (
  0, 0, 1, [(key_clicked, key_for_undo)], [
        (assign, "$fclock", 1),
        (call_script, "script_player_order_formations", mordr_charge)
])

formations_hold_position_command = (
  0, 0.3, 0, [(game_key_clicked, gk_order_1)], [
        (eq, "$gk_order", gk_order_1),  #next trigger set MOVE menu?
        (game_key_is_down, gk_order_1), #BUT player is holding down key?
        (assign, "$gk_order_hold_over_there", 1),
        (assign, "$gk_order", 0),
])

formations_order_key_1 = (
  0, 0, 0, [(game_key_clicked, gk_order_1)], [
        (try_begin),
                (eq, "$gk_order", 0),
                (assign, "$gk_order", gk_order_1),
        (else_try),
                (eq, "$gk_order", gk_order_1),  #HOLD
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_hold),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_2),  #ADVANCE
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_advance),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_3),  #HOLD FIRE
                (assign, "$gk_order", 0),
        (try_end),
])

formations_order_key_2 = (
  0, 0, 0, [(game_key_clicked, gk_order_2)], [
        (try_begin),
                (eq, "$gk_order", 0),
                (assign, "$gk_order", gk_order_2),
        (else_try),
                (eq, "$gk_order", gk_order_1),  #FOLLOW
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_follow),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_2),  #FALL BACK
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_fall_back),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_3),  #FIRE AT WILL
                (assign, "$gk_order", 0),
        (try_end),
])

formations_order_key_3 = (
  0, 0, 0, [(game_key_clicked, gk_order_3)], [
        (try_begin),
                (eq, "$gk_order", 0),
                (assign, "$gk_order", gk_order_3),
        (else_try),
                (eq, "$gk_order", gk_order_1),  #CHARGE
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_charge),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_2),  #SPREAD OUT
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_spread_out),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_3),  #BLUNT WEAPONS
                (assign, "$gk_order", 0),
        (try_end),
])

formations_order_key_4 = (
  0, 0, 0, [(game_key_clicked, gk_order_4)], [
        (try_begin),
                (eq, "$gk_order", gk_order_1),  #STAND GROUND
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_stand_ground),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_2),  #STAND CLOSER
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_stand_closer),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_3),  #ANY WEAPON
                (assign, "$gk_order", 0),
        (try_end),
])

formations_order_key_5 = (
  0, 0, 0, [(game_key_clicked, gk_order_5)], [
        (try_begin),
                (eq, "$gk_order", gk_order_1),  #RETREAT
                (assign, "$fclock", 1),
                (call_script, "script_player_order_formations", mordr_retreat),
                (assign, "$gk_order", 0),
        (else_try),
                (eq, "$gk_order", gk_order_2),  #MOUNT
                (assign, "$gk_order", 0),
        (try_end),
])

formations_order_key_6 = (
  0, 0, 0, [(game_key_clicked, gk_order_6)], [
        (eq, "$gk_order", gk_order_2),  #DISMOUNT
        (assign, "$fclock", 1),
        (call_script, "script_player_order_formations", mordr_dismount),
        (assign, "$gk_order", 0),
])

formations_order_key_reset = (
  0, 0, 0, [
        (this_or_next|game_key_clicked, gk_group0_hear),
        (this_or_next|game_key_clicked, gk_group1_hear),
        (this_or_next|game_key_clicked, gk_group2_hear),
        (this_or_next|game_key_clicked, gk_group3_hear),
        (this_or_next|game_key_clicked, gk_group4_hear),
        (this_or_next|game_key_clicked, gk_group5_hear),
        (this_or_next|game_key_clicked, gk_group6_hear),
        (this_or_next|game_key_clicked, gk_group7_hear),
        (this_or_next|game_key_clicked, gk_group8_hear),
        (this_or_next|game_key_clicked, gk_reverse_order_group),        #shows up as "unknown 6" on Native screen
        (this_or_next|game_key_clicked, gk_everyone_around_hear),
        (this_or_next|game_key_clicked, gk_everyone_hear),
        (key_clicked, key_escape)       #doesn't work because ESC is omitted during command selection
], [
        (assign, "$gk_order", 0)
])

#implement HOLD OVER THERE when player lets go of key
formations_hold_over_there = (
  0.5, 0, 0, [(eq, "$gk_order_hold_over_there", 1),(neg|game_key_is_down, gk_order_1)], [
        (set_fixed_point_multiplier, 100),
        (assign, "$fclock", 1),
        (call_script, "script_team_get_position_of_enemies", pos60, "$fplayer_team_no", grc_everyone),
        (assign, ":num_bgroups", 0),
        (try_for_range, ":battle_group", 0, 9),
                (class_is_listening_order, "$fplayer_team_no", ":battle_group"),
                (call_script, "script_battlegroup_get_size", "$fplayer_team_no", ":battle_group"),
                (gt, reg0, 0),
                (val_add, ":num_bgroups", 1),
        (try_end),
        (agent_get_position, pos49, "$fplayer_agent_no"),
        (try_begin),
                (neq, "$infantry_formation_type", formation_none),
                (class_is_listening_order, "$fplayer_team_no", grc_infantry),
                (team_get_order_position, pos2, "$fplayer_team_no", grc_infantry),
                (call_script, "script_point_y_toward_position", pos2, pos60),
                (try_begin),
                        (gt, ":num_bgroups", 1),
                        (agent_set_position, "$fplayer_agent_no", pos2),        #fake out script_cf_formation
                        (try_begin),    #ignore script failure
                                (call_script, "script_cf_formation", "$fplayer_team_no", grc_infantry, "$infantry_space", "$infantry_formation_type"),
                        (try_end),
                (else_try),
                        (call_script, "script_set_formation_position", "$fplayer_team_no", grc_infantry, pos2),
                        (call_script, "script_battlegroup_get_size", "$fplayer_team_no", grc_infantry),
                        (assign, ":troop_count", reg0),
                        (call_script, "script_get_centering_amount", "$infantry_formation_type", ":troop_count", "$infantry_space"),
                        (position_move_x, pos2, reg0),
                        (copy_position, pos1, pos2),
                        (call_script, "script_form_infantry", "$fplayer_team_no", "$fplayer_agent_no", "$infantry_space", "$infantry_formation_type"),
                (try_end),
                (assign, "$infantry_formation_move_order", mordr_hold),
        (try_end),
        (try_begin),
                (neq, "$cavalry_formation_type", formation_none),
                (class_is_listening_order, "$fplayer_team_no", grc_cavalry),
                (team_get_order_position, pos2, "$fplayer_team_no", grc_cavalry),
                (call_script, "script_point_y_toward_position", pos2, pos60),
                (try_begin),
                        (gt, ":num_bgroups", 1),
                        (agent_set_position, "$fplayer_agent_no", pos2),        #fake out script_cf_formation
                        (try_begin),    #ignore script failure
                                (call_script, "script_cf_formation", "$fplayer_team_no", grc_cavalry, "$cavalry_space", "$cavalry_formation_type"),
                        (try_end),
                (else_try),
                        (call_script, "script_set_formation_position", "$fplayer_team_no", grc_cavalry, pos2),
                        # (call_script, "script_battlegroup_get_size", "$fplayer_team_no", grc_cavalry),
                        # (assign, ":troop_count", reg0),
                        # (call_script, "script_get_centering_amount", "$cavalry_formation_type", ":troop_count", "$cavalry_space"),
                        # (position_move_x, pos2, reg0),
                        (copy_position, pos1, pos2),
                        (call_script, "script_form_cavalry", "$fplayer_team_no", "$fplayer_agent_no", "$cavalry_space"),
                (try_end),
                (assign, "$cavalry_formation_move_order", mordr_hold),
        (try_end),
        (try_begin),
                (neq, "$archer_formation_type", formation_none),
                (class_is_listening_order, "$fplayer_team_no", grc_archers),
                (team_get_order_position, pos2, "$fplayer_team_no", grc_archers),
                (call_script, "script_point_y_toward_position", pos2, pos60),
                (try_begin),
                        (gt, ":num_bgroups", 1),
                        (agent_set_position, "$fplayer_agent_no", pos2),        #fake out script_cf_formation
                        (try_begin),    #ignore script failure
                                (call_script, "script_cf_formation", "$fplayer_team_no", grc_archers, "$archer_space", "$archer_formation_type"),
                        (try_end),
                (else_try),
                        (call_script, "script_set_formation_position", "$fplayer_team_no", grc_archers, pos2),
                        (call_script, "script_battlegroup_get_size", "$fplayer_team_no", grc_archers),
                        (assign, ":troop_count", reg0),
                        (call_script, "script_get_centering_amount", formation_default, ":troop_count", "$archer_space"),
                        (val_mul, reg0, -1),
                        (position_move_x, pos2, reg0),
                        (copy_position, pos1, pos2),
                        (call_script, "script_form_archers", "$fplayer_team_no", "$fplayer_agent_no", "$archer_space", "$archer_formation_type"),
                (try_end),
                (assign, "$archer_formation_move_order", mordr_hold),
        (try_end),
        (agent_set_position, "$fplayer_agent_no", pos49),
        (assign, "$gk_order_hold_over_there", 0)
])

formations_avoid_simultaneous_function_calls = (
  1, 0, 0, [    #attempt to avoid simultaneous formations function calls
        (call_script, "script_store_battlegroup_data"),
        (neg|key_is_down, key_for_ranks),
        (neg|key_is_down, key_for_shieldwall),
        (neg|key_is_down, key_for_wedge),
        (neg|key_is_down, key_for_square),
        (neg|key_is_down, key_for_undo),
        (neg|game_key_is_down, gk_order_1),
        (neg|game_key_is_down, gk_order_2),
        (neg|game_key_is_down, gk_order_3),
        (neg|game_key_is_down, gk_order_4),
        (neg|game_key_is_down, gk_order_5),
        (neg|game_key_is_down, gk_order_6)
  ], [
        (set_fixed_point_multiplier, 100),
        (store_mod, ":fifth_second", "$fclock", 5),
        (call_script, "script_team_get_position_of_enemies", pos60, "$fplayer_team_no", grc_everyone),
        (try_begin),
                (eq, reg0, 0),  #no more enemies?
                (call_script, "script_formation_end", "$fplayer_team_no", grc_everyone),
        (else_try),
                (assign, "$autorotate_at_player", 0),
                (try_begin),
                        (neq, "$infantry_formation_type", formation_none),
                        (try_begin),
                                (eq, "$infantry_formation_move_order", mordr_follow),
                                (call_script, "script_cf_formation", "$fplayer_team_no", grc_infantry, "$infantry_space", "$infantry_formation_type"),
                        (else_try),     #periodically reform
                                (eq, ":fifth_second", 0),
                                (team_get_movement_order, reg0, "$fplayer_team_no", grc_infantry),
                                (neq, reg0, mordr_stand_ground),
                                (call_script, "script_get_formation_position", pos1, "$fplayer_team_no", grc_infantry),
                                (position_move_y, pos1, -2000),
                                (call_script, "script_point_y_toward_position", pos1, pos60),
                                (position_move_y, pos1, 2000),
                                (call_script, "script_set_formation_position", "$fplayer_team_no", grc_infantry, pos1),
                                (call_script, "script_battlegroup_get_size", "$fplayer_team_no", grc_infantry),
                                (assign, ":troop_count", reg0),
                                (call_script, "script_get_centering_amount", "$infantry_formation_type", ":troop_count", "$infantry_space"),
                                (position_move_x, pos1, reg0),
                                (call_script, "script_form_infantry", "$fplayer_team_no", "$fplayer_agent_no", "$infantry_space", "$infantry_formation_type"),
                        (try_end),
                (try_end),
                (try_begin),
                        (neq, "$cavalry_formation_type", formation_none),
                        (try_begin),
                                (eq, "$cavalry_formation_move_order", mordr_follow),
                                (call_script, "script_cf_formation", "$fplayer_team_no", grc_cavalry, "$cavalry_space", "$cavalry_formation_type"),
                        (else_try),     #periodically reform
                                (eq, ":fifth_second", 0),
                                (team_get_movement_order, reg0, "$fplayer_team_no", grc_cavalry),
                                (neq, reg0, mordr_stand_ground),
                                (call_script, "script_get_formation_position", pos1, "$fplayer_team_no", grc_cavalry),
                                (call_script, "script_point_y_toward_position", pos1, pos60),
                                (call_script, "script_set_formation_position", "$fplayer_team_no", grc_cavalry, pos1),
                                (call_script, "script_form_cavalry", "$fplayer_team_no", "$fplayer_agent_no", "$cavalry_space"),
                        (try_end),
                (try_end),
                (try_begin),
                        (neq, "$archer_formation_type", formation_none),
                        (try_begin),
                                (eq, "$archer_formation_move_order", mordr_follow),
                                (call_script, "script_cf_formation", "$fplayer_team_no", grc_archers, "$archer_space", "$archer_formation_type"),
                        (else_try),     #periodically reform
                                (eq, ":fifth_second", 0),
                                (team_get_movement_order, reg0, "$fplayer_team_no", grc_archers),
                                (neq, reg0, mordr_stand_ground),
                                (call_script, "script_get_formation_position", pos1, "$fplayer_team_no", grc_archers),
                                (position_move_y, pos1, -2000),
                                (call_script, "script_point_y_toward_position", pos1, pos60),
                                (position_move_y, pos1, 2000),
                                (call_script, "script_set_formation_position", "$fplayer_team_no", grc_archers, pos1),
                                (call_script, "script_battlegroup_get_size", "$fplayer_team_no", grc_archers),
                                (assign, ":troop_count", reg0),
                                (call_script, "script_get_centering_amount", formation_default, ":troop_count", "$archer_space"),
                                (val_mul, reg0, -1),
                                (position_move_x, pos1, reg0),
                                (call_script, "script_form_archers", "$fplayer_team_no", "$fplayer_agent_no", "$archer_space", "$archer_formation_type"),
                        (try_end),
                (try_end),
                (assign, "$autorotate_at_player", formation_autorotate_at_player),
        (try_end),
        (val_add, "$fclock", 1),
])

formations_triggers = [
    formations_mission_start,
    formations_start_troops_in_formation,

    formations_form_ranks_command,
    formations_form_shield_wall_command,
    formations_form_wedge_command,
    formations_form_square_command,
    formations_end_formation_command,
    formations_hold_position_command,

    formations_order_key_1,
    formations_order_key_2,
    formations_order_key_3,
    formations_order_key_4,
    formations_order_key_5,
    formations_order_key_6,
    formations_order_key_reset,

    formations_hold_over_there,

    formations_avoid_simultaneous_function_calls,
]

formations_only_ai_triggers = [
    formations_mission_start,
    formations_start_troops_in_formation,
#    formations_avoid_simultaneous_function_calls, # probably not needed
]
#end formations triggers



# This function attaches AI_triggers only to missions "lead_charge" and "quick_battle_battle"
# For other missions, add to end of triggers list like so: " ] + AI_triggers "

# Make sure to comment out competing AI triggers in the mission templates modified
# But NOT morale scripts
# For example, for Warband 1.131 "lead_charge"

      # #AI Triggers
      # (0, 0, ti_once, [
          # (store_mission_timer_a,":mission_time"),(ge,":mission_time",2),
          # ],
       # [(call_script, "script_select_battle_tactic"),
        # (call_script, "script_battle_tactic_init"),
        # #(call_script, "script_battle_calculate_initial_powers"), #deciding run away method changed and that line is erased
        # ]),

# DON'T comment out morale/courage scripts that are HERE...

      # (5, 0, 0, [
          # (store_mission_timer_a,":mission_time"),

          # (ge,":mission_time",3),

          # (call_script, "script_battle_tactic_apply"),
          # ], []), #applying battle tactic

formAI_before_mission_start = (
  ti_before_mission_start, 0, 0, [], [
        (assign, "$cur_casualties", 0),
        (assign, "$prev_casualties", 0),
        (assign, "$ranged_clock", 1),
        (assign, "$battle_phase", BP_Setup),
        (assign, "$clock_reset", 0),
        (assign, "$team0_default_formation", formation_default),
        (assign, "$team1_default_formation", formation_default),
        (assign, "$team2_default_formation", formation_default),
        (assign, "$team3_default_formation", formation_default),
        (init_position, Team0_Cavalry_Destination),
        (init_position, Team1_Cavalry_Destination),
        (init_position, Team2_Cavalry_Destination),
        (init_position, Team3_Cavalry_Destination),
        (assign, "$team0_reinforcement_stage", 0),
        (assign, "$team1_reinforcement_stage", 0),
])

formAI_after_spawn = (
  0, AI_Delay_For_Spawn, ti_once, [], [
        (try_for_agents, ":cur_agent"),
                (agent_set_slot, ":cur_agent",  slot_agent_is_running_away, 0),
        (try_end),
        (set_fixed_point_multiplier, 100),
        (call_script, "script_battlegroup_get_position", Team0_Starting_Point, 0, grc_everyone),
        (call_script, "script_battlegroup_get_position", Team1_Starting_Point, 1, grc_everyone),
        (call_script, "script_battlegroup_get_position", Team2_Starting_Point, 2, grc_everyone),
        (call_script, "script_battlegroup_get_position", Team3_Starting_Point, 3, grc_everyone),
        #(call_script, "script_field_tactics", 1),
])

formAI_battle_phase_handling = (
  1, 0.5, 0, [], [      #delay to offset half a second from formations trigger
        (try_begin),
                (call_script, "script_cf_count_casualties"),
                (assign, "$cur_casualties", reg0),
                (assign, "$battle_phase", BP_Fight),
        (try_end),

        (set_fixed_point_multiplier, 100),
        (call_script, "script_store_battlegroup_data"),
        (try_begin),    #reassess ranged position when fighting starts
                (ge, "$battle_phase", BP_Fight),
                (eq, "$clock_reset", 0),
                (call_script, "script_field_tactics", 1),
                (assign, "$ranged_clock", 0),
                (assign, "$clock_reset", 1),
        (else_try),     #reassess ranged position every five seconds after setup
                (ge, "$battle_phase", BP_Jockey),
                (store_mod, reg0, "$ranged_clock", 5),
                (eq, reg0, 0),
                (call_script, "script_field_tactics", 1),
                (assign, "$team0_reinforcement_stage", "$defender_reinforcement_stage"),
                (assign, "$team1_reinforcement_stage", "$attacker_reinforcement_stage"),
        (else_try),
                (call_script, "script_field_tactics", 0),
        (try_end),

        (try_begin),
                (eq, "$battle_phase", BP_Setup),
                (assign, ":not_in_setup_position", 0),
                (try_for_range, ":bgteam", 0, 4),
                        (neq, ":bgteam", "$fplayer_team_no"),
                        (call_script, "script_battlegroup_get_size", ":bgteam", grc_everyone),
                        (gt, reg0, 0),
                        (call_script, "script_battlegroup_get_position", pos1, ":bgteam", grc_archers),
                        (team_get_order_position, pos0, ":bgteam", grc_archers),
                        (get_distance_between_positions, reg0, pos0, pos1),
                        (gt, reg0, 500),
                        (assign, ":not_in_setup_position", 1),
                (try_end),
                (eq, ":not_in_setup_position", 0),      #all AI reached setup position?
                (assign, "$battle_phase", BP_Jockey),
        (try_end),

        (val_add, "$ranged_clock", 1),
])

AI_triggers = [
    formAI_before_mission_start,
    formAI_after_spawn,
    formAI_battle_phase_handling,
]
# formations AI triggers END

# ============================================================================
# 3. Napoleonic 1815 Custom Scripts (AOE Explosion & AI Auto-Bayonet)
# ============================================================================
napoleonic_scripts = [
  # script_napoleonic_aoe_explosion
  # INPUT: param1 = attacker_agent_no, param2 = radius_meters, param3 = base_damage
  # Expects impact position in pos1 (as provided by ti_on_missile_hit)
  ("napoleonic_aoe_explosion", [
    (store_script_param, ":attacker", 1),
    (store_script_param, ":radius", 2),
    (store_script_param, ":base_dmg", 3),

    (set_fixed_point_multiplier, 100),
    (copy_position, pos2, pos1),

    # Explosion visuals & audio (reusing 1815 Mod assets)
    (particle_system_burst, "psys_grenade_explosion", pos2, 15),
    (particle_system_burst, "psys_grenade_explosion2", pos2, 15),
    (particle_system_burst, "psys_grenade_smoke", pos2, 20),
    (particle_system_burst, "psys_musket_smoke", pos2, 15),
    (play_sound_at_position, "snd_cannon_fire_a", pos2),

    # ACWR-style distance-falloff AOE damage + shockwave knockdown
    (try_for_agents, ":agent"),
      (agent_is_alive, ":agent"),
      (agent_is_active, ":agent"),
      (agent_get_position, pos3, ":agent"),
      (get_distance_between_positions_in_meters, ":dist", pos3, pos2),
      (le, ":dist", ":radius"),

      (store_random_in_range, ":roll", 80, 121),
      (store_mul, ":dmg", ":base_dmg", ":roll"),
      (val_div, ":dmg", 100),

      (try_begin),
        (le, ":dist", 1),
        (val_mul, ":dmg", 3),
        (val_div, ":dmg", 2),
      (else_try),
        (le, ":dist", 2),
        # full base damage
      (else_try),
        (le, ":dist", 4),
        (val_div, ":dmg", 2),
      (else_try),
        (val_div, ":dmg", 4),
      (try_end),

      (try_begin),
        (ge, ":attacker", 0),
        (agent_is_active, ":attacker"),
        (agent_deliver_damage_to_agent, ":attacker", ":agent", ":dmg"),
      (else_try),
        (agent_deliver_damage_to_agent, ":agent", ":agent", ":dmg"),
      (try_end),

      # Shockwave knockdown on surviving foot soldiers within 5m
      (try_begin),
        (le, ":dist", 5),
        (agent_is_human, ":agent"),
        (agent_is_alive, ":agent"),
        (agent_get_horse, ":horse", ":agent"),
        (lt, ":horse", 0),
        (agent_set_animation, ":agent", "anim_strike_fall_back_rise"),
      (try_end),
    (try_end),
  ]),

  # script_napoleonic_auto_bayonet_tick
  # Automatically switches AI foot soldiers with itp_next_item_as_melee muskets
  # to bayonet melee mode when enemies close within 14m, and back to musket > 22m.
  ("napoleonic_auto_bayonet_tick", [
    (set_fixed_point_multiplier, 100),
    (get_player_agent_no, ":player_agent"),
    (try_for_agents, ":agent"),
      (neq, ":agent", ":player_agent"),
      (agent_is_alive, ":agent"),
      (agent_is_human, ":agent"),
      (agent_get_horse, ":horse", ":agent"),
      (lt, ":horse", 0), # foot soldiers only

      (agent_get_wielded_item, ":wielded", ":agent", 0),
      (gt, ":wielded", 0),
      (agent_get_slot, ":in_bayonet", ":agent", slot_agent_nap_bayonet_mode),
      (agent_get_team, ":my_team", ":agent"),
      (agent_get_position, pos1, ":agent"),

      # Find nearest alive enemy distance (in cm)
      (assign, ":nearest_dist", 999999),
      (try_for_agents, ":enemy"),
        (agent_is_alive, ":enemy"),
        (agent_is_human, ":enemy"),
        (agent_get_team, ":en_team", ":enemy"),
        (teams_are_enemies, ":my_team", ":en_team"),
        (agent_get_position, pos2, ":enemy"),
        (get_distance_between_positions, ":d", pos1, pos2),
        (lt, ":d", ":nearest_dist"),
        (assign, ":nearest_dist", ":d"),
      (try_end),

      (try_begin),
        # Enemy close -> switch musket to bayonet melee (item_id + 1 if in inventory)
        (eq, ":in_bayonet", 0),
        (le, ":nearest_dist", nap_bayonet_close_dist),
        (item_get_type, ":itype", ":wielded"),
        (eq, ":itype", itp_type_musket),
        (store_add, ":melee_itm", ":wielded", 1),
        (item_get_type, ":mtype", ":melee_itm"),
        (eq, ":mtype", itp_type_polearm),
        (agent_has_item_equipped, ":agent", ":wielded"),
        (agent_set_wielded_item, ":agent", ":melee_itm"),
        (agent_set_slot, ":agent", slot_agent_nap_bayonet_mode, 1),
      (else_try),
        # Enemy far -> switch back to musket (item_id - 1) if not braced in anti-cavalry square
        (eq, ":in_bayonet", 1),
        (agent_slot_eq, ":agent", slot_agent_nap_in_square, 0),
        (gt, ":nearest_dist", nap_bayonet_far_dist),
        (item_get_type, ":itype", ":wielded"),
        (eq, ":itype", itp_type_polearm),
        (store_sub, ":musket_itm", ":wielded", 1),
        (gt, ":musket_itm", 0),
        (item_get_type, ":ftype", ":musket_itm"),
        (eq, ":ftype", itp_type_musket),
        (agent_has_item_equipped, ":agent", ":musket_itm"),
        (agent_set_wielded_item, ":agent", ":musket_itm"),
        (agent_set_slot, ":agent", slot_agent_nap_bayonet_mode, 0),
      (try_end),
    (try_end),
  ]),

  # ==========================================================================
  # PR #23: Napoleonic 1815 Tactical Formations, Crouch Volley,
  #         Anti-Cavalry Hollow Square & Dynamic Smoke/Ballistic Occlusion
  # ==========================================================================

  # script_napoleonic_apply_formation_matrix
  # INPUT: param1 = team_no, param2 = form_mode (0=none, 1=line, 2=column, 3=square)
  #        param3 = use_player_anchor (1 if player issued order, 0 for AI team center)
  ("napoleonic_apply_formation_matrix", [
    (store_script_param, ":team_no", 1),
    (store_script_param, ":form_mode", 2),
    (store_script_param, ":use_player_anchor", 3),

    (set_fixed_point_multiplier, 100),
    (get_player_agent_no, ":player_agent"),

    # Handle release / undo formation cleanly
    (try_begin),
      (eq, ":form_mode", nap_form_none),
      (team_set_slot, ":team_no", slot_team_nap_formation, nap_form_none),
      (try_for_agents, ":agent"),
        (neq, ":agent", ":player_agent"),
        (agent_is_alive, ":agent"),
        (agent_is_human, ":agent"),
        (agent_get_team, ":ateam", ":agent"),
        (eq, ":ateam", ":team_no"),
        (agent_get_horse, ":horse", ":agent"),
        (lt, ":horse", 0),
        (agent_slot_eq, ":agent", slot_agent_nap_cannon_prop, 0),
        (agent_clear_scripted_mode, ":agent"),
        (agent_set_speed_modifier, ":agent", 100),
        (agent_set_crouch_mode, ":agent", 0),
        (agent_set_slot, ":agent", slot_agent_nap_in_square, 0),
        (agent_set_slot, ":agent", slot_agent_nap_crouching, 0),
        (agent_set_slot, ":agent", slot_agent_nap_rank_idx, -1),
      (try_end),
    (else_try),
      # Count eligible foot soldiers & compute team average anchor (X_ref, Y_ref)
      (assign, ":count", 0),
      (assign, ":sum_x", 0),
      (assign, ":sum_y", 0),
      (try_for_agents, ":agent"),
        (neq, ":agent", ":player_agent"),
        (agent_is_alive, ":agent"),
        (agent_is_human, ":agent"),
        (agent_get_team, ":ateam", ":agent"),
        (eq, ":ateam", ":team_no"),
        (agent_get_horse, ":horse", ":agent"),
        (lt, ":horse", 0),
        (agent_get_position, pos1, ":agent"),
        (position_get_x, ":ax", pos1),
        (position_get_y, ":ay", pos1),
        (val_add, ":sum_x", ":ax"),
        (val_add, ":sum_y", ":ay"),
        (val_add, ":count", 1),
      (try_end),

      (gt, ":count", 0),

      # Compute enemy average center in pos61 for facing angle theta
      (assign, ":en_count", 0),
      (assign, ":en_x", 0),
      (assign, ":en_y", 0),
      (try_for_agents, ":enemy"),
        (agent_is_alive, ":enemy"),
        (agent_is_human, ":enemy"),
        (agent_get_team, ":eteam", ":enemy"),
        (teams_are_enemies, ":team_no", ":eteam"),
        (agent_get_position, pos1, ":enemy"),
        (position_get_x, ":ex", pos1),
        (position_get_y, ":ey", pos1),
        (val_add, ":en_x", ":ex"),
        (val_add, ":en_y", ":ey"),
        (val_add, ":en_count", 1),
      (try_end),

      # Build reference frame in pos60: origin = (X_ref, Y_ref), Y-axis facing enemy (angle theta)
      (init_position, pos60),
      (try_begin),
        (eq, ":use_player_anchor", 1),
        (ge, ":player_agent", 0),
        (agent_is_alive, ":player_agent"),
        (agent_get_position, pos60, ":player_agent"),
        (position_move_y, pos60, 400), # 4m ahead of commander
      (else_try),
        (store_div, ":ref_x", ":sum_x", ":count"),
        (store_div, ":ref_y", ":sum_y", ":count"),
        (position_set_x, pos60, ":ref_x"),
        (position_set_y, pos60, ":ref_y"),
        (position_set_z_to_ground_level, pos60),
        (try_begin),
          (gt, ":en_count", 0),
          (init_position, pos61),
          (val_div, ":en_x", ":en_count"),
          (val_div, ":en_y", ":en_count"),
          (position_set_x, pos61, ":en_x"),
          (position_set_y, pos61, ":en_y"),
          (position_set_z_to_ground_level, pos61),
          (call_script, "script_point_y_toward_position", pos60, pos61),
        (try_end),
      (try_end),

      # If square requested with too few troops, fall back gracefully to tight line
      (try_begin),
        (eq, ":form_mode", nap_form_square),
        (lt, ":count", nap_square_min_troops),
        (assign, ":form_mode", nap_form_line),
      (try_end),

      (team_set_slot, ":team_no", slot_team_nap_formation, ":form_mode"),

      # Precompute grid dimensions per formation mode
      (assign, ":cols", 1),
      (assign, ":d_col", 115),
      (assign, ":d_row", 145),
      (assign, ":side_len", 4),
      (try_begin),
        (eq, ":form_mode", nap_form_line),
        # 2 ranks up to 40 men, 3 ranks above 40
        (try_begin),
          (gt, ":count", 40),
          (store_div, ":cols", ":count", 3),
        (else_try),
          (store_div, ":cols", ":count", 2),
        (try_end),
        (val_add, ":cols", 1),
        (assign, ":d_col", 115),
        (assign, ":d_row", 145),
      (else_try),
        (eq, ":form_mode", nap_form_column),
        # Narrow 4-column assault column
        (assign, ":cols", 4),
        (assign, ":d_col", 110),
        (assign, ":d_row", 135),
      (else_try),
        (eq, ":form_mode", nap_form_square),
        # Hollow 4-sided square: perimeter divided across 4 faces
        (store_div, ":side_len", ":count", 4),
        (val_max, ":side_len", 4),
        (assign, ":d_col", 115),
      (try_end),

      # Apply relative coordinate transform matrix to each foot soldier
      (assign, ":idx", 0),
      (try_for_agents, ":agent"),
        (neq, ":agent", ":player_agent"),
        (agent_is_alive, ":agent"),
        (agent_is_human, ":agent"),
        (agent_get_team, ":ateam", ":agent"),
        (eq, ":ateam", ":team_no"),
        (agent_get_horse, ":horse", ":agent"),
        (lt, ":horse", 0),
        (agent_slot_eq, ":agent", slot_agent_nap_cannon_prop, 0),

        (copy_position, pos62, pos60),

        (try_begin),
          (eq, ":form_mode", nap_form_square),
          # Distribute along 4 outward-facing edges (0=North, 1=East, 2=South, 3=West)
          (store_div, ":face", ":idx", ":side_len"),
          (val_mod, ":face", 4),
          (store_mod, ":pos_on_edge", ":idx", ":side_len"),
          (store_mul, ":half_span", ":side_len", ":d_col"),
          (val_div, ":half_span", 2),
          (store_mul, ":x_rel", ":pos_on_edge", ":d_col"),
          (val_sub, ":x_rel", ":half_span"),

          # Waterloo two-rank hollow square: outer ring (ring=0) braces bayonets, inner ring (ring=1) fires muskets
          (store_mod, ":sq_ring", ":idx", 2),
          (store_mul, ":rot_deg", ":face", 90),
          (position_rotate_z, pos62, ":rot_deg"),
          (position_move_x, pos62, ":x_rel"),
          (assign, ":y_edge", ":half_span"),
          (try_begin),
            (eq, ":sq_ring", 1),
            (val_sub, ":y_edge", 115), # inner firing rank stands 1.15m behind bayonet wall
          (try_end),
          (position_move_y, pos62, ":y_edge"),
          (position_set_z_to_ground_level, pos62),

          (agent_set_scripted_destination, ":agent", pos62, 1),
          (agent_set_speed_modifier, ":agent", 75),
          (agent_set_slot, ":agent", slot_agent_nap_rank_idx, ":sq_ring"),

          (try_begin),
            (eq, ":sq_ring", 0),
            # Outer ring: braced bayonet wall
            (agent_set_crouch_mode, ":agent", 0),
            (agent_set_slot, ":agent", slot_agent_nap_in_square, 1),
            (agent_set_slot, ":agent", slot_agent_nap_crouching, 0),
            (agent_get_wielded_item, ":wielded", ":agent", 0),
            (try_begin),
              (gt, ":wielded", 0),
              (item_get_type, ":itype", ":wielded"),
              (eq, ":itype", itp_type_musket),
              (store_add, ":melee_itm", ":wielded", 1),
              (item_get_type, ":mtype", ":melee_itm"),
              (eq, ":mtype", itp_type_polearm),
              (agent_set_wielded_item, ":agent", ":melee_itm"),
              (agent_set_slot, ":agent", slot_agent_nap_bayonet_mode, 1),
            (try_end),
            (agent_set_defend_action, ":agent", 3, 1800),
          (else_try),
            # Inner ring: standing musket firing rank (prevents "mute square" vs skirmishing cavalry)
            (agent_set_crouch_mode, ":agent", 0),
            (agent_set_slot, ":agent", slot_agent_nap_in_square, 0),
            (agent_set_slot, ":agent", slot_agent_nap_crouching, 0),
          (try_end),
        (else_try),
          # Line or Column: (row i, col j) -> local (x_rel, y_rel) rotated by pos60's theta
          (store_div, ":row", ":idx", ":cols"),
          (store_mod, ":col", ":idx", ":cols"),
          (store_mul, ":half_w", ":cols", ":d_col"),
          (val_div, ":half_w", 2),
          (store_mul, ":x_rel", ":col", ":d_col"),
          (val_sub, ":x_rel", ":half_w"),
          (store_mul, ":y_rel", ":row", ":d_row"),
          (val_mul, ":y_rel", -1), # rear ranks stand behind front rank

          (position_move_x, pos62, ":x_rel"),
          (position_move_y, pos62, ":y_rel"),
          (position_set_z_to_ground_level, pos62),

          (agent_set_scripted_destination, ":agent", pos62, 1),
          (agent_set_slot, ":agent", slot_agent_nap_rank_idx, ":row"),
          (agent_set_slot, ":agent", slot_agent_nap_in_square, 0),

          (try_begin),
            (eq, ":form_mode", nap_form_line),
            # Line: disciplined marching pace; front rank eligible for kneel-fire
            (agent_set_speed_modifier, ":agent", 86),
            (try_begin),
              (eq, ":row", 0),
              (eq, "$g_nap_front_crouch", 1),
              (agent_ai_set_can_crouch, ":agent", 1),
              (agent_set_slot, ":agent", slot_agent_nap_crouching, 1),
            (else_try),
              (agent_set_crouch_mode, ":agent", 0),
              (agent_set_slot, ":agent", slot_agent_nap_crouching, 0),
            (try_end),
          (else_try),
            # Column: fast maneuver speed, upright posture
            (agent_set_speed_modifier, ":agent", 112),
            (agent_set_crouch_mode, ":agent", 0),
            (agent_set_slot, ":agent", slot_agent_nap_crouching, 0),
          (try_end),
        (try_end),

        (val_add, ":idx", 1),
      (try_end),
    (try_end),
  ]),

  # script_napoleonic_front_rank_crouch_tick
  # Keeps stationary front-rank Line musketeers cleanly crouched (NWE anims) and stands them up in melee/move.
  ("napoleonic_front_rank_crouch_tick", [
    (set_fixed_point_multiplier, 100),
    (get_player_agent_no, ":player_agent"),
    (try_for_agents, ":agent"),
      (neq, ":agent", ":player_agent"),
      (agent_is_alive, ":agent"),
      (agent_is_human, ":agent"),
      (agent_get_horse, ":horse", ":agent"),
      (lt, ":horse", 0),

      (agent_get_slot, ":want_crouch", ":agent", slot_agent_nap_crouching),
      (agent_get_slot, ":in_bayonet", ":agent", slot_agent_nap_bayonet_mode),
      (agent_get_slot, ":in_square", ":agent", slot_agent_nap_in_square),
      (try_begin),
        (eq, ":want_crouch", 1),
        (eq, ":in_bayonet", 0),
        (eq, ":in_square", 0),
        (eq, "$g_nap_front_crouch", 1),
        (agent_get_wielded_item, ":wielded", ":agent", 0),
        (gt, ":wielded", 0),
        (item_get_type, ":itype", ":wielded"),
        (eq, ":itype", itp_type_musket),
        (agent_ai_set_can_crouch, ":agent", 1),
        (agent_set_crouch_mode, ":agent", 1),
      (else_try),
        (agent_get_crouch_mode, ":cur_crouch", ":agent"),
        (eq, ":cur_crouch", 1),
        (agent_set_crouch_mode, ":agent", 0),
      (try_end),
    (try_end),
  ]),

  # script_napoleonic_square_anti_cavalry_tick
  # Anti-cavalry bayonet wall: charging horses hitting braced hollow-square infantry take piercing stop damage.
  ("napoleonic_square_anti_cavalry_tick", [
    (set_fixed_point_multiplier, 100),
    (try_for_agents, ":inf"),
      (agent_is_alive, ":inf"),
      (agent_is_human, ":inf"),
      (agent_slot_eq, ":inf", slot_agent_nap_in_square, 1),
      (agent_get_team, ":inf_team", ":inf"),
      (agent_get_position, pos1, ":inf"),
      # Keep bayonet brace defense active
      (agent_set_defend_action, ":inf", 3, 1200),

      (try_for_agents, ":cav"),
        (agent_is_alive, ":cav"),
        (agent_is_human, ":cav"),
        (agent_get_horse, ":horse", ":cav"),
        (ge, ":horse", 0),
        (agent_is_alive, ":horse"),
        (agent_get_team, ":cav_team", ":cav"),
        (teams_are_enemies, ":inf_team", ":cav_team"),
        (agent_get_position, pos2, ":cav"),
        (get_distance_between_positions, ":d", pos1, pos2),
        (le, ":d", nap_square_brace_dist),

        # Deliver bayonet wall impact to horse and rider
        (store_random_in_range, ":horse_dmg", 18, 33),
        (store_random_in_range, ":rider_dmg", 10, 22),
        (agent_deliver_damage_to_agent, ":inf", ":horse", ":horse_dmg"),
        (agent_deliver_damage_to_agent, ":inf", ":cav", ":rider_dmg"),
      (try_end),
    (try_end),
  ]),

  # script_napoleonic_ai_tactical_director
  # Autonomous 1815 tactical AI for non-player teams (and player team after player falls):
  #   - Cavalry threat <= 42m -> Hollow Anti-Cavalry Square
  #   - Enemy > 110m -> Fast Assault Column
  #   - Enemy 24m..110m -> Disciplined Line with front-rank crouch & synchronized Volley Fire
  #   - Enemy < 22m (infantry clash) -> Bayonet Charge
  ("napoleonic_ai_tactical_director", [
    (set_fixed_point_multiplier, 100),
    (get_player_agent_no, ":player_agent"),
    (assign, ":player_team", -1),
    (try_begin),
      (ge, ":player_agent", 0),
      (neg|main_hero_fallen),
      (agent_get_team, ":player_team", ":player_agent"),
    (try_end),

    (try_for_range, ":team", 0, 4),
      (neq, ":team", ":player_team"),

      # Compute team infantry count & center
      (assign, ":inf_count", 0),
      (assign, ":cx", 0),
      (assign, ":cy", 0),
      (try_for_agents, ":a"),
        (agent_is_alive, ":a"),
        (agent_is_human, ":a"),
        (agent_get_team, ":at", ":a"),
        (eq, ":at", ":team"),
        (agent_get_horse, ":h", ":a"),
        (lt, ":h", 0),
        (agent_get_position, pos1, ":a"),
        (position_get_x, ":ax", pos1),
        (position_get_y, ":ay", pos1),
        (val_add, ":cx", ":ax"),
        (val_add, ":cy", ":ay"),
        (val_add, ":inf_count", 1),
      (try_end),

      (gt, ":inf_count", 0),
      (val_div, ":cx", ":inf_count"),
      (val_div, ":cy", ":inf_count"),
      (init_position, pos55),
      (position_set_x, pos55, ":cx"),
      (position_set_y, pos55, ":cy"),
      (position_set_z_to_ground_level, pos55),

      # Measure nearest enemy & cavalry counts inside 42m threat / 55m release hysteresis zones
      (assign, ":min_enemy_d", 999999),
      (assign, ":cav_in_threat", 0),
      (assign, ":cav_in_release", 0),
      (try_for_agents, ":e"),
        (agent_is_alive, ":e"),
        (agent_is_human, ":e"),
        (agent_get_team, ":et", ":e"),
        (teams_are_enemies, ":team", ":et"),
        (agent_get_position, pos2, ":e"),
        (get_distance_between_positions, ":d", pos55, pos2),
        (try_begin),
          (lt, ":d", ":min_enemy_d"),
          (assign, ":min_enemy_d", ":d"),
        (try_end),
        (agent_get_horse, ":eh", ":e"),
        (ge, ":eh", 0),
        (try_begin),
          (le, ":d", nap_cavalry_threat_dist),
          (val_add, ":cav_in_threat", 1),
        (try_end),
        (try_begin),
          (le, ":d", nap_cavalry_release_dist),
          (val_add, ":cav_in_release", 1),
        (try_end),
      (try_end),

      (lt, ":min_enemy_d", 999999),

      # Read current formation & anti-jitter hold timer
      (team_get_slot, ":cur_formation", ":team", slot_team_nap_formation),
      (team_get_slot, ":hold_timer", ":team", slot_team_nap_square_hold),
      (try_begin),
        (gt, ":hold_timer", 0),
        (val_sub, ":hold_timer", 1),
        (team_set_slot, ":team", slot_team_nap_square_hold, ":hold_timer"),
      (try_end),

      (assign, ":keep_square", 0),
      (try_begin),
        (ge, ":inf_count", nap_square_min_troops),
        (try_begin),
          # Not in square yet: require >=3 enemy cavalry within 42m
          (neq, ":cur_formation", nap_form_square),
          (ge, ":cav_in_threat", nap_cavalry_min_count),
          (assign, ":keep_square", 1),
          (team_set_slot, ":team", slot_team_nap_square_hold, 3), # min 6s hold (3 x 2s ticks)
        (else_try),
          # Already in square: hold while >=2 enemy cavalry within 55m OR min hold timer active
          (eq, ":cur_formation", nap_form_square),
          (this_or_next|ge, ":cav_in_release", nap_cavalry_keep_count),
          (gt, ":hold_timer", 0),
          (assign, ":keep_square", 1),
        (try_end),
      (try_end),

      # If breaking out of square, explicitly restore fire-at-will before entering Line/Column/Charge
      (try_begin),
        (eq, ":cur_formation", nap_form_square),
        (eq, ":keep_square", 0),
        (team_give_order, ":team", grc_infantry, mordr_fire_at_will),
        (team_give_order, ":team", grc_archers, mordr_fire_at_will),
      (try_end),

      (try_begin),
        # 1. Cavalry threat -> Two-Rank Hollow Anti-Cavalry Square (outer bayonet wall + inner firing rank)
        (eq, ":keep_square", 1),
        (team_give_order, ":team", grc_infantry, mordr_fire_at_will),
        (call_script, "script_napoleonic_apply_formation_matrix", ":team", nap_form_square, 0),
      (else_try),
        # 2. Close infantry clash -> Release to bayonet charge
        (lt, ":min_enemy_d", 2200),
        (call_script, "script_napoleonic_apply_formation_matrix", ":team", nap_form_none, 0),
        (team_give_order, ":team", grc_infantry, mordr_charge),
        (team_give_order, ":team", grc_infantry, mordr_fire_at_will),
      (else_try),
        # 3. Medium range (22m..110m) -> Line formation + synchronized AI Volley Fire
        (le, ":min_enemy_d", 11000),
        (call_script, "script_napoleonic_apply_formation_matrix", ":team", nap_form_line, 0),
        (team_get_slot, ":vtimer", ":team", slot_team_nap_volley_timer),
        (team_get_slot, ":vstate", ":team", slot_team_nap_volley_state),
        (val_sub, ":vtimer", 2),
        (try_begin),
          (le, ":vtimer", 0),
          (try_begin),
            (eq, ":vstate", 0),
            (team_set_slot, ":team", slot_team_nap_volley_state, 1),
            (team_set_slot, ":team", slot_team_nap_volley_timer, 2),
            (team_give_order, ":team", grc_infantry, mordr_fire_at_will),
            (team_give_order, ":team", grc_archers, mordr_fire_at_will),
          (else_try),
            (team_set_slot, ":team", slot_team_nap_volley_state, 0),
            (team_set_slot, ":team", slot_team_nap_volley_timer, 4),
            (team_give_order, ":team", grc_infantry, mordr_hold_fire),
            (team_give_order, ":team", grc_archers, mordr_hold_fire),
          (try_end),
        (else_try),
          (team_set_slot, ":team", slot_team_nap_volley_timer, ":vtimer"),
        (try_end),
      (else_try),
        # 4. Long range (>110m) -> Advance rapidly in Assault Column
        (call_script, "script_napoleonic_apply_formation_matrix", ":team", nap_form_column, 0),
        (team_give_order, ":team", grc_infantry, mordr_hold_fire),
      (try_end),
    (try_end),
  ]),

  # script_napoleonic_ballistic_and_smoke_tick
  # Decays global black-powder smoke density and applies exponential distance accuracy decay
  # P_hit(d) = P0 * exp(-lambda * d) + smoke occlusion penalty to ranged musketeers.
  ("napoleonic_ballistic_and_smoke_tick", [
    (set_fixed_point_multiplier, 100),

    # Decay smoke density
    (val_sub, "$g_nap_smoke_density", nap_smoke_decay_per_sec),
    (val_clamp, "$g_nap_smoke_density", 0, 220),

    # Compute smoke occlusion penalty (0..35%)
    (assign, ":smoke_pen", 0),
    (try_begin),
      (ge, "$g_nap_smoke_density", nap_smoke_max_density),
      (assign, ":smoke_pen", 35),
    (else_try),
      (ge, "$g_nap_smoke_density", nap_smoke_mid_density),
      (assign, ":smoke_pen", 20),
    (else_try),
      (ge, "$g_nap_smoke_density", 45),
      (assign, ":smoke_pen", 10),
    (try_end),

    (get_player_agent_no, ":player_agent"),
    (try_for_agents, ":agent"),
      (neq, ":agent", ":player_agent"),
      (agent_is_alive, ":agent"),
      (agent_is_human, ":agent"),
      (agent_get_wielded_item, ":wielded", ":agent", 0),
      (gt, ":wielded", 0),
      (item_get_type, ":itype", ":wielded"),
      (this_or_next|eq, ":itype", itp_type_musket),
      (eq, ":itype", itp_type_pistol),

      (agent_get_team, ":my_team", ":agent"),
      (agent_get_position, pos1, ":agent"),

      # Estimate distance to nearest enemy in cm
      (assign, ":nearest_d", 12000),
      (try_for_agents, ":en"),
        (agent_is_alive, ":en"),
        (agent_is_human, ":en"),
        (agent_get_team, ":et", ":en"),
        (teams_are_enemies, ":my_team", ":et"),
        (agent_get_position, pos2, ":en"),
        (get_distance_between_positions, ":d", pos1, pos2),
        (lt, ":d", ":nearest_d"),
        (assign, ":nearest_d", ":d"),
      (try_end),

      # Piecewise exponential decay curve P_hit(d) = P0 * exp(-lambda * d)
      (try_begin),
        (le, ":nearest_d", 2500),
        (assign, ":acc", 100),
      (else_try),
        (le, ":nearest_d", 4500),
        (assign, ":acc", 86),
      (else_try),
        (le, ":nearest_d", 7000),
        (assign, ":acc", 68),
      (else_try),
        (le, ":nearest_d", 9500),
        (assign, ":acc", 48),
      (else_try),
        (assign, ":acc", 30),
      (try_end),

      (val_sub, ":acc", ":smoke_pen"),
      (val_clamp, ":acc", 15, 100),
      (agent_set_accuracy_modifier, ":agent", ":acc"),

      # Extreme smoke blinds long-range (>75m) musketeers
      (try_begin),
        (ge, "$g_nap_smoke_density", nap_smoke_max_density),
        (gt, ":nearest_d", 7500),
        (agent_set_attack_action, ":agent", -2, 0),
      (try_end),
    (try_end),
  ]),

  # ==========================================================================
  # PR #24: Napoleonic 1815 Field 6lb Artillery System
  #   - Automatic battery deployment & 3-man crew binding (spr_cannon_6lb)
  #   - Crew survival & station guard (prevents L'Aigle reload-lock bug)
  #   - Dual-munition physics: Solid Shot (penetration + ground ricochet)
  #     & Canister Shot (cone-shaped close-range shrapnel fan <= 70m)
  #   - Recoil kickback & crew push-back reset via prop_instance_animate_to_position
  # ==========================================================================

  # script_napoleonic_artillery_deploy
  # Spawns 1-2 field 6lb cannons per active team (>=18 footmen) & binds 3 crew agents per gun.
  ("napoleonic_artillery_deploy", [
    (set_fixed_point_multiplier, 100),
    (get_player_agent_no, ":player_agent"),

    # Clear agent cannon binding slot first
    (try_for_agents, ":a"),
      (agent_set_slot, ":a", slot_agent_nap_cannon_prop, 0),
    (try_end),

    (try_for_range, ":team", 0, 4),
      # Count eligible foot soldiers & compute team center
      (assign, ":foot_cnt", 0),
      (assign, ":tx", 0),
      (assign, ":ty", 0),
      (try_for_agents, ":a"),
        (neq, ":a", ":player_agent"),
        (agent_is_alive, ":a"),
        (agent_is_human, ":a"),
        (agent_get_team, ":at", ":a"),
        (eq, ":at", ":team"),
        (agent_get_horse, ":h", ":a"),
        (lt, ":h", 0),
        (agent_get_position, pos1, ":a"),
        (position_get_x, ":ax", pos1),
        (position_get_y, ":ay", pos1),
        (val_add, ":tx", ":ax"),
        (val_add, ":ty", ":ay"),
        (val_add, ":foot_cnt", 1),
      (try_end),

      (ge, ":foot_cnt", 18),
      (val_div, ":tx", ":foot_cnt"),
      (val_div, ":ty", ":foot_cnt"),

      # Compute enemy center for initial battery facing
      (assign, ":en_cnt", 0),
      (assign, ":ex", 0),
      (assign, ":ey", 0),
      (try_for_agents, ":e"),
        (agent_is_alive, ":e"),
        (agent_is_human, ":e"),
        (agent_get_team, ":et", ":e"),
        (teams_are_enemies, ":team", ":et"),
        (agent_get_position, pos1, ":e"),
        (position_get_x, ":x2", pos1),
        (position_get_y, ":y2", pos1),
        (val_add, ":ex", ":x2"),
        (val_add, ":ey", ":y2"),
        (val_add, ":en_cnt", 1),
      (try_end),

      (init_position, pos50),
      (position_set_x, pos50, ":tx"),
      (position_set_y, pos50, ":ty"),
      (position_set_z_to_ground_level, pos50),
      (try_begin),
        (gt, ":en_cnt", 0),
        (val_div, ":ex", ":en_cnt"),
        (val_div, ":ey", ":en_cnt"),
        (init_position, pos51),
        (position_set_x, pos51, ":ex"),
        (position_set_y, pos51, ":ey"),
        (position_set_z_to_ground_level, pos51),
        (call_script, "script_point_y_toward_position", pos50, pos51),
      (try_end),

      # Determine gun count: 1 gun (18..45 footmen), 2 guns (>45 footmen)
      (assign, ":num_guns", 1),
      (try_begin),
        (gt, ":foot_cnt", 45),
        (assign, ":num_guns", 2),
      (try_end),

      (try_for_range, ":g_idx", 0, ":num_guns"),
        (copy_position, pos52, pos50),
        # Place battery 8m behind infantry center and offset laterally (+7m / -7m)
        (position_move_y, pos52, -800),
        (try_begin),
          (eq, ":g_idx", 0),
          (position_move_x, pos52, 700),
        (else_try),
          (position_move_x, pos52, -700),
        (try_end),
        (position_set_z_to_ground_level, pos52),

        (set_spawn_position, pos52),
        (spawn_scene_prop, "spr_cannon_6lb"),
        (assign, ":cannon_prop", reg0),

        # Spawn accompanying cannonballs pile 1.6m to the right rear
        (copy_position, pos53, pos52),
        (position_move_x, pos53, 160),
        (position_move_y, pos53, -90),
        (position_set_z_to_ground_level, pos53),
        (set_spawn_position, pos53),
        (spawn_scene_prop, "spr_cannon_balls"),

        # Initialize cannon state machine slots
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_team, ":team"),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_state, nap_cannon_state_loading),
        (store_random_in_range, ":init_timer", 5, 9),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_timer, ":init_timer"),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_ammo, nap_ammo_auto),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_crew_1, -1),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_crew_2, -1),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_crew_3, -1),

        (position_get_x, ":hx", pos52),
        (position_get_y, ":hy", pos52),
        (position_get_z, ":hz", pos52),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_home_x, ":hx"),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_home_y, ":hy"),
        (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_home_z, ":hz"),

        # Bind 3 nearest unbound foot soldiers as crew (Loader, Gunner, Commander)
        (assign, ":bound", 0),
        (try_for_agents, ":cand"),
          (lt, ":bound", 3),
          (neq, ":cand", ":player_agent"),
          (agent_is_alive, ":cand"),
          (agent_is_human, ":cand"),
          (agent_get_team, ":ct", ":cand"),
          (eq, ":ct", ":team"),
          (agent_get_horse, ":ch", ":cand"),
          (lt, ":ch", 0),
          (agent_slot_eq, ":cand", slot_agent_nap_cannon_prop, 0),

          (agent_set_slot, ":cand", slot_agent_nap_cannon_prop, ":cannon_prop"),
          (copy_position, pos54, pos52),
          (try_begin),
            (eq, ":bound", 0),
            (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_crew_1, ":cand"),
            (position_move_x, pos54, -120),
            (position_move_y, pos54, -60),
          (else_try),
            (eq, ":bound", 1),
            (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_crew_2, ":cand"),
            (position_move_x, pos54, 120),
            (position_move_y, pos54, -60),
          (else_try),
            (scene_prop_set_slot, ":cannon_prop", slot_prop_cannon_crew_3, ":cand"),
            (position_move_y, pos54, -200),
          (try_end),
          (position_set_z_to_ground_level, pos54),
          (agent_set_scripted_destination, ":cand", pos54, 1),
          (val_add, ":bound", 1),
        (try_end),
      (try_end),
    (try_end),
  ]),

  # script_napoleonic_cannon_fire_solid_shot
  # INPUT: param1 = cannon_prop, param2 = firing_crew_agent, param3 = owning_team
  # Expects aimed cannon muzzle frame in pos60 (Y-axis pointing at target).
  # Simulates straight-line penetrating solid shot + secondary ground ricochet bounce.
  ("napoleonic_cannon_fire_solid_shot", [
    (store_script_param, ":cannon_prop", 1),
    (store_script_param, ":gunner", 2),
    (store_script_param, ":team", 3),

    (set_fixed_point_multiplier, 100),
    (copy_position, pos61, pos60),
    (position_move_y, pos61, 160),  # muzzle tip
    (position_move_z, pos61, 110),  # barrel height ~1.1m

    # Muzzle blast & smoke
    (play_sound_at_position, "snd_cannon_fire_a", pos61),
    (particle_system_burst, "psys_flash", pos61, 20),
    (particle_system_burst, "psys_grenade_smoke", pos61, 18),
    (particle_system_burst, "psys_musket_smoke", pos61, 12),
    (val_add, "$g_nap_smoke_density", 12),

    # Primary flight beam (16 steps x 9m = 144m) + ground ricochet bounce (8 steps x 6m = +48m)
    (copy_position, pos62, pos61),
    (assign, ":bounced", 0),
    (assign, ":hits_remaining", 5), # Max 5 soldiers penetrated per solid shot
    (try_for_range, ":step", 1, 25),
      (gt, ":step", 0),
      (gt, ":hits_remaining", 0),
      (try_begin),
        (eq, ":bounced", 0),
        (position_move_y, pos62, 900),
        (position_move_z, pos62, -18), # gravity drop
        (position_get_distance_to_ground_level, ":alt", pos62),
        (try_begin),
          (le, ":alt", 40),
          # First ground impact -> trigger ricochet bounce ("skipping" solid shot)
          (assign, ":bounced", 1),
          (position_set_z_to_ground_level, pos62),
          (position_move_z, pos62, 85), # bounce grazing height ~0.85m
          (particle_system_burst, "psys_grenade_smoke", pos62, 12),
          (particle_system_burst, "psys_grenade_explosion2", pos62, 6),
        (try_end),
      (else_try),
        # Secondary ricochet grazing leg (low, devastating against deep columns & squares)
        (position_move_y, pos62, 600),
        (position_set_z_to_ground_level, pos62),
        (position_move_z, pos62, 80),
      (try_end),

      # Penetrating cylinder hit check along trajectory
      (try_for_agents, ":target"),
        (gt, ":hits_remaining", 0),
        (agent_is_alive, ":target"),
        (agent_is_active, ":target"),
        (agent_get_team, ":tt", ":target"),
        (teams_are_enemies, ":team", ":tt"),
        (agent_get_position, pos63, ":target"),
        (get_distance_between_positions, ":d", pos62, pos63),
        (le, ":d", 150), # 1.5m lethal corridor

        (try_begin),
          (eq, ":bounced", 0),
          (store_random_in_range, ":dmg", 70, 115),
        (else_try),
          (store_random_in_range, ":dmg", 48, 82),
        (try_end),

        (try_begin),
          (ge, ":gunner", 0),
          (agent_is_active, ":gunner"),
          (agent_deliver_damage_to_agent, ":gunner", ":target", ":dmg"),
        (else_try),
          (agent_deliver_damage_to_agent, ":target", ":target", ":dmg"),
        (try_end),

        (try_begin),
          (agent_is_alive, ":target"),
          (agent_is_human, ":target"),
          (agent_get_horse, ":th", ":target"),
          (lt, ":th", 0),
          (agent_set_animation, ":target", "anim_strike_fall_back_rise"),
        (try_end),
        (val_sub, ":hits_remaining", 1),
      (try_end),
    (try_end),

    # Terminal impact dust burst
    (position_set_z_to_ground_level, pos62),
    (particle_system_burst, "psys_grenade_smoke", pos62, 14),
    (particle_system_burst, "psys_grenade_explosion", pos62, 8),
    (assign, ":cannon_prop", ":cannon_prop"), # silence unused warning
  ]),

  # script_napoleonic_cannon_fire_canister
  # INPUT: param1 = cannon_prop, param2 = firing_crew_agent, param3 = owning_team
  # Expects aimed cannon frame in pos60. Projects a 15m..70m expanding shrapnel cone.
  ("napoleonic_cannon_fire_canister", [
    (store_script_param, ":cannon_prop", 1),
    (store_script_param, ":gunner", 2),
    (store_script_param, ":team", 3),

    (set_fixed_point_multiplier, 100),
    (copy_position, pos61, pos60),
    (position_move_y, pos61, 160),
    (position_move_z, pos61, 110),

    # Intense canister muzzle blast & wide smoke cloud
    (play_sound_at_position, "snd_cannon_fire_a", pos61),
    (particle_system_burst, "psys_flash", pos61, 28),
    (particle_system_burst, "psys_grenade_explosion", pos61, 14),
    (particle_system_burst, "psys_grenade_smoke", pos61, 24),
    (particle_system_burst, "psys_musket_smoke", pos61, 18),
    (val_add, "$g_nap_smoke_density", 16),

    # 5 expanding cone slices from 14m to 66m ahead of muzzle
    (try_for_range, ":slice", 0, 5),
      (store_mul, ":dist_cm", ":slice", 1300),
      (val_add, ":dist_cm", 1400),        # 14m, 27m, 40m, 53m, 66m
      (store_mul, ":cone_r", ":slice", 200),
      (val_add, ":cone_r", 350),          # 3.5m, 5.5m, 7.5m, 9.5m, 11.5m
      (store_mul, ":dmg_drop", ":slice", 15),
      (store_sub, ":base_dmg", 88, ":dmg_drop"), # 88 -> 73 -> 58 -> 43 -> 28

      (copy_position, pos62, pos60),
      (position_move_y, pos62, ":dist_cm"),
      (position_set_z_to_ground_level, pos62),
      (position_move_z, pos62, 100),
      (particle_system_burst, "psys_musket_smoke", pos62, 4),

      (try_for_agents, ":target"),
        (agent_is_alive, ":target"),
        (agent_is_active, ":target"),
        (agent_get_team, ":tt", ":target"),
        (teams_are_enemies, ":team", ":tt"),
        (agent_get_position, pos63, ":target"),
        (get_distance_between_positions, ":d", pos62, pos63),
        (le, ":d", ":cone_r"),

        # 65% pellet hit probability per target in cone slice
        (store_random_in_range, ":roll", 0, 100),
        (lt, ":roll", 65),
        (store_random_in_range, ":var", 75, 120),
        (store_mul, ":dmg", ":base_dmg", ":var"),
        (val_div, ":dmg", 100),

        (try_begin),
          (ge, ":gunner", 0),
          (agent_is_active, ":gunner"),
          (agent_deliver_damage_to_agent, ":gunner", ":target", ":dmg"),
        (else_try),
          (agent_deliver_damage_to_agent, ":target", ":target", ":dmg"),
        (try_end),
      (try_end),
    (try_end),
    (assign, ":cannon_prop", ":cannon_prop"), # silence unused warning
  ]),

  # script_napoleonic_artillery_tick
  # Runs every 1.0s: validates crew survival & proximity, drives reload -> fire -> recoil -> push-back cycle.
  ("napoleonic_artillery_tick", [
    (set_fixed_point_multiplier, 100),
    (try_for_prop_instances, ":cannon", "spr_cannon_6lb"),
      (scene_prop_get_slot, ":team", ":cannon", slot_prop_cannon_team),
      (scene_prop_get_slot, ":state", ":cannon", slot_prop_cannon_state),
      (scene_prop_get_slot, ":timer", ":cannon", slot_prop_cannon_timer),
      (scene_prop_get_slot, ":ammo_mode", ":cannon", slot_prop_cannon_ammo),
      (scene_prop_get_slot, ":c1", ":cannon", slot_prop_cannon_crew_1),
      (scene_prop_get_slot, ":c2", ":cannon", slot_prop_cannon_crew_2),
      (scene_prop_get_slot, ":c3", ":cannon", slot_prop_cannon_crew_3),

      (prop_instance_get_position, pos60, ":cannon"),

      # Check living crew count & station presence (prevents uncrewed firing or reload deadlock)
      (assign, ":alive_crew", 0),
      (assign, ":on_station", 0),
      (assign, ":active_gunner", -1),

      (try_for_range, ":slot_idx", 0, 3),
        (try_begin),
          (eq, ":slot_idx", 0),
          (assign, ":crew", ":c1"),
        (else_try),
          (eq, ":slot_idx", 1),
          (assign, ":crew", ":c2"),
        (else_try),
          (assign, ":crew", ":c3"),
        (try_end),

        (ge, ":crew", 0),
        (agent_is_active, ":crew"),
        (agent_is_alive, ":crew"),
        (val_add, ":alive_crew", 1),
        (assign, ":active_gunner", ":crew"),

        # Keep crew stationed beside the carriage
        (copy_position, pos1, pos60),
        (try_begin),
          (eq, ":slot_idx", 0),
          (position_move_x, pos1, -120),
          (position_move_y, pos1, -60),
        (else_try),
          (eq, ":slot_idx", 1),
          (position_move_x, pos1, 120),
          (position_move_y, pos1, -60),
        (else_try),
          (position_move_y, pos1, -200),
        (try_end),
        (position_set_z_to_ground_level, pos1),
        (agent_set_scripted_destination, ":crew", pos1, 1),

        (agent_get_position, pos2, ":crew"),
        (get_distance_between_positions, ":cd", pos60, pos2),
        (try_begin),
          (le, ":cd", nap_cannon_crew_radius),
          (val_add, ":on_station", 1),
        (try_end),
      (try_end),

      # Only advance artillery state machine if at least 1 living crewman is on station
      (try_begin),
        (gt, ":alive_crew", 0),
        (gt, ":on_station", 0),

        (try_begin),
          (eq, ":state", nap_cannon_state_loading),
        # Reload faster with full 3-man crew
        (assign, ":tick_dec", 1),
        (try_begin),
          (ge, ":on_station", 3),
          (assign, ":tick_dec", 2),
        (try_end),
        (val_sub, ":timer", ":tick_dec"),

        (try_begin),
          (le, ":timer", 0),
          # Acquire best enemy target within max range (220m)
          (assign, ":best_target", -1),
          (assign, ":best_dist", nap_cannon_max_range),
          (try_for_agents, ":en"),
            (agent_is_alive, ":en"),
            (agent_is_human, ":en"),
            (agent_get_team, ":et", ":en"),
            (teams_are_enemies, ":team", ":et"),
            (agent_get_position, pos2, ":en"),
            (get_distance_between_positions, ":d", pos60, pos2),
            (gt, ":d", 1000), # >10m safety
            (lt, ":d", ":best_dist"),
            (assign, ":best_dist", ":d"),
            (assign, ":best_target", ":en"),
          (try_end),

          (try_begin),
            (ge, ":best_target", 0),
            # Aim cannon toward target
            (agent_get_position, pos2, ":best_target"),
            (call_script, "script_point_y_toward_position", pos60, pos2),
            (prop_instance_set_position, ":cannon", pos60),

            # Save home firing position for push-back reset
            (position_get_x, ":hx", pos60),
            (position_get_y, ":hy", pos60),
            (position_get_z, ":hz", pos60),
            (scene_prop_set_slot, ":cannon", slot_prop_cannon_home_x, ":hx"),
            (scene_prop_set_slot, ":cannon", slot_prop_cannon_home_y, ":hy"),
            (scene_prop_set_slot, ":cannon", slot_prop_cannon_home_z, ":hz"),

            # Select munition: Auto switches to Canister <= 70m, Solid Shot > 70m
            (assign, ":use_canister", 0),
            (try_begin),
              (eq, ":ammo_mode", nap_ammo_canister),
              (assign, ":use_canister", 1),
            (else_try),
              (eq, ":ammo_mode", nap_ammo_auto),
              (le, ":best_dist", nap_cannon_canister_range),
              (assign, ":use_canister", 1),
            (try_end),

            (try_begin),
              (eq, ":use_canister", 1),
              (call_script, "script_napoleonic_cannon_fire_canister", ":cannon", ":active_gunner", ":team"),
            (else_try),
              (call_script, "script_napoleonic_cannon_fire_solid_shot", ":cannon", ":active_gunner", ":team"),
            (try_end),

            # Trigger physical recoil kickback (-1.4m backward in 0.25s)
            (copy_position, pos3, pos60),
            (position_move_y, pos3, -140),
            (position_set_z_to_ground_level, pos3),
            (prop_instance_animate_to_position, ":cannon", pos3, 25),
            (scene_prop_set_slot, ":cannon", slot_prop_cannon_state, nap_cannon_state_recoiling),
            (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, 2),
          (else_try),
            # No target in range yet; hold loaded and re-check in 2s
            (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, 2),
          (try_end),
        (else_try),
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, ":timer"),
        (try_end),

      (else_try),
        (eq, ":state", nap_cannon_state_recoiling),
        (val_sub, ":timer", 1),
        (try_begin),
          (le, ":timer", 0),
          # Crew pushes carriage smoothly back to home firing position (2.2s)
          (scene_prop_get_slot, ":hx", ":cannon", slot_prop_cannon_home_x),
          (scene_prop_get_slot, ":hy", ":cannon", slot_prop_cannon_home_y),
          (scene_prop_get_slot, ":hz", ":cannon", slot_prop_cannon_home_z),
          (copy_position, pos3, pos60),
          (position_set_x, pos3, ":hx"),
          (position_set_y, pos3, ":hy"),
          (position_set_z, pos3, ":hz"),
          (prop_instance_animate_to_position, ":cannon", pos3, 220),
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_state, nap_cannon_state_resetting),
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, 3),
        (else_try),
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, ":timer"),
        (try_end),

      (else_try),
        (eq, ":state", nap_cannon_state_resetting),
        (val_sub, ":timer", 1),
        (try_begin),
          (le, ":timer", 0),
          # Carriage back in battery -> begin next reload cycle (10 ticks = 5-10s)
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_state, nap_cannon_state_loading),
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, 10),
        (else_try),
          (scene_prop_set_slot, ":cannon", slot_prop_cannon_timer, ":timer"),
        (try_end),
        (try_end),
      (try_end),
    (try_end),
  ]),
]

# ============================================================================
# 4. Napoleonic 1815 Battle Triggers (Volley Fire V-key & Auto-Bayonet)
# ============================================================================
napoleonic_battle_init = (
  ti_before_mission_start, 0, 0, [], [
    (assign, "$g_nap_volley_mode", 0),
    (assign, "$g_nap_volley_state", 0), # 0 = reloading/holding, 1 = firing
    (assign, "$g_nap_volley_timer", 0),
    (assign, "$g_nap_smoke_density", 0),
    (assign, "$g_nap_front_crouch", 1), # Front-rank kneel-fire enabled by default in Line
    (try_for_range, ":t", 0, 4),
      (team_set_slot, ":t", slot_team_nap_formation, nap_form_none),
      (team_set_slot, ":t", slot_team_nap_volley_state, 0),
      (team_set_slot, ":t", slot_team_nap_volley_timer, 3),
      (team_set_slot, ":t", slot_team_nap_square_hold, 0),
    (try_end),
  ]
)

napoleonic_volley_toggle = (
  0, 0, 0.5, [
    (key_clicked, key_for_volley),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (try_begin),
      (eq, "$g_nap_volley_mode", 0),
      (assign, "$g_nap_volley_mode", 1),
      (assign, "$g_nap_volley_state", 0),
      (assign, "$g_nap_volley_timer", 3),
      (team_give_order, ":player_team", grc_infantry, mordr_hold_fire),
      (team_give_order, ":player_team", grc_archers, mordr_hold_fire),
      (display_message, "@[Volley Fire ON] Line infantry holding fire to reload...", 0xFFFFCC66),
    (else_try),
      (assign, "$g_nap_volley_mode", 0),
      (assign, "$g_nap_volley_state", 0),
      (team_give_order, ":player_team", grc_infantry, mordr_fire_at_will),
      (team_give_order, ":player_team", grc_archers, mordr_fire_at_will),
      (display_message, "@[Volley Fire OFF] Free fire resumed (Fire at Will).", 0xFF99DDFF),
    (try_end),
  ]
)

napoleonic_volley_tick = (
  1, 0, 0, [
    (eq, "$g_nap_volley_mode", 1),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (val_sub, "$g_nap_volley_timer", 1),
    (try_begin),
      (le, "$g_nap_volley_timer", 0),
      (try_begin),
        (eq, "$g_nap_volley_state", 0),
        # Execute concentrated volley!
        (assign, "$g_nap_volley_state", 1),
        (assign, "$g_nap_volley_timer", 2),
        (team_give_order, ":player_team", grc_infantry, mordr_fire_at_will),
        (team_give_order, ":player_team", grc_archers, mordr_fire_at_will),
        (display_message, "@Make ready... PRESENT... FIRE!", 0xFFFF6644),
      (else_try),
        # Cease fire & reload
        (assign, "$g_nap_volley_state", 0),
        (assign, "$g_nap_volley_timer", 5),
        (team_give_order, ":player_team", grc_infantry, mordr_hold_fire),
        (team_give_order, ":player_team", grc_archers, mordr_hold_fire),
      (try_end),
    (try_end),
  ]
)

napoleonic_auto_bayonet_trigger = (
  2, 0, 0, [], [
    (call_script, "script_napoleonic_auto_bayonet_tick"),
  ]
)

napoleonic_player_line_hotkey = (
  0, 0, 0.5, [
    (this_or_next|key_clicked, key_for_ranks),
    (key_clicked, key_for_shieldwall),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (call_script, "script_napoleonic_apply_formation_matrix", ":player_team", nap_form_line, 1),
    (display_message, "@[1815 Tactics] Line Formation (2-3 ranks, front rank kneel-fire ready).", 0xFF99EE99),
  ]
)

napoleonic_player_column_hotkey = (
  0, 0, 0.5, [
    (key_clicked, key_nap_column),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (call_script, "script_napoleonic_apply_formation_matrix", ":player_team", nap_form_column, 1),
    (display_message, "@[1815 Tactics] Assault Column Formation (fast maneuver & breakthrough).", 0xFF88CCFF),
  ]
)

napoleonic_player_square_hotkey = (
  0, 0, 0.5, [
    (key_clicked, key_for_square),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (team_give_order, ":player_team", grc_infantry, mordr_fire_at_will),
    (call_script, "script_napoleonic_apply_formation_matrix", ":player_team", nap_form_square, 1),
    (display_message, "@[1815 Tactics] Hollow Anti-Cavalry Square (bayonets braced outward!).", 0xFFFFAA55),
  ]
)

napoleonic_player_undo_hotkey = (
  0, 0, 0.5, [
    (key_clicked, key_for_undo),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (call_script, "script_napoleonic_apply_formation_matrix", ":player_team", nap_form_none, 0),
    (display_message, "@[1815 Tactics] Formation released (free maneuver).", 0xFFCCCCCC),
  ]
)

napoleonic_crouch_toggle_hotkey = (
  0, 0, 0.5, [
    (key_clicked, key_nap_crouch_toggle),
    (neg|main_hero_fallen),
  ], [
    (try_begin),
      (eq, "$g_nap_front_crouch", 1),
      (assign, "$g_nap_front_crouch", 0),
      (display_message, "@[1815 Tactics] Front-rank kneel volley: OFF (all ranks standing).", 0xFFCCCCCC),
    (else_try),
      (assign, "$g_nap_front_crouch", 1),
      (display_message, "@[1815 Tactics] Front-rank kneel volley: ON (front rank kneels in Line).", 0xFF99EE99),
    (try_end),
  ]
)

napoleonic_front_rank_crouch_trigger = (
  0.6, 0, 0, [], [
    (call_script, "script_napoleonic_front_rank_crouch_tick"),
  ]
)

napoleonic_square_anti_cavalry_trigger = (
  0.4, 0, 0, [], [
    (call_script, "script_napoleonic_square_anti_cavalry_tick"),
  ]
)

napoleonic_ballistic_smoke_trigger = (
  1.0, 0, 0, [], [
    (call_script, "script_napoleonic_ballistic_and_smoke_tick"),
  ]
)

napoleonic_ai_tactical_trigger = (
  2.0, 0, 0, [], [
    (call_script, "script_napoleonic_ai_tactical_director"),
  ]
)

napoleonic_battle_triggers = [
  napoleonic_battle_init,
  napoleonic_volley_toggle,
  napoleonic_volley_tick,
  napoleonic_auto_bayonet_trigger,
  napoleonic_crouch_toggle_hotkey,
  napoleonic_front_rank_crouch_trigger,
  napoleonic_square_anti_cavalry_trigger,
  napoleonic_ballistic_smoke_trigger,
]

napoleonic_artillery_deploy_trigger = (
  0, 1.5, ti_once, [], [
    (call_script, "script_napoleonic_artillery_deploy"),
  ]
)

napoleonic_artillery_tick_trigger = (
  1.0, 0, 0, [], [
    (call_script, "script_napoleonic_artillery_tick"),
  ]
)

napoleonic_artillery_ammo_hotkey = (
  0, 0, 0.5, [
    (key_clicked, key_nap_artillery_ammo),
    (neg|main_hero_fallen),
  ], [
    (get_player_agent_no, ":player_agent"),
    (agent_get_team, ":player_team", ":player_agent"),
    (assign, ":new_mode", nap_ammo_auto),
    (assign, ":found_gun", 0),
    (try_for_prop_instances, ":cannon", "spr_cannon_6lb"),
      (scene_prop_slot_eq, ":cannon", slot_prop_cannon_team, ":player_team"),
      (try_begin),
        (eq, ":found_gun", 0),
        (scene_prop_get_slot, ":cur", ":cannon", slot_prop_cannon_ammo),
        (store_add, ":new_mode", ":cur", 1),
        (val_mod, ":new_mode", 3),
        (assign, ":found_gun", 1),
      (try_end),
      (scene_prop_set_slot, ":cannon", slot_prop_cannon_ammo, ":new_mode"),
    (try_end),
    (try_begin),
      (eq, ":found_gun", 0),
      (display_message, "@[1815 Artillery] No field 6lb cannon deployed for your side (need 18+ infantry).", 0xFFCCCCCC),
    (else_try),
      (eq, ":new_mode", nap_ammo_auto),
      (display_message, "@[1815 Artillery] Ammo mode: AUTO (Solid Shot > 70m, Canister <= 70m).", 0xFF99DDFF),
    (else_try),
      (eq, ":new_mode", nap_ammo_solid),
      (display_message, "@[1815 Artillery] Ammo mode: SOLID SHOT (penetrating + ground ricochet).", 0xFFFFCC66),
    (else_try),
      (display_message, "@[1815 Artillery] Ammo mode: CANISTER SHOT (close-range shrapnel fan).", 0xFFFF6644),
    (try_end),
  ]
)

napoleonic_field_tactical_triggers = [
  napoleonic_player_line_hotkey,
  napoleonic_player_column_hotkey,
  napoleonic_player_square_hotkey,
  napoleonic_player_undo_hotkey,
  napoleonic_ai_tactical_trigger,
  napoleonic_artillery_deploy_trigger,
  napoleonic_artillery_tick_trigger,
  napoleonic_artillery_ammo_hotkey,
]

def attach_napoleonic_mechanics(mission_templates):
    field_missions = {"lead_charge", "quick_battle_battle"}
    all_combat_missions = {
        "lead_charge", "quick_battle_battle", "quick_battle_siege",
        "village_attack_bandits", "village_raid",
        "besiege_inner_battle_castle", "besiege_inner_battle_town_center",
        "castle_attack_walls_defenders_sally", "castle_attack_walls_belfry",
        "castle_attack_walls_ladder",
    }
    for mt in mission_templates:
        name = mt[0]
        if name in all_combat_missions:
            mt[5].extend(napoleonic_battle_triggers)
        if name in field_missions:
            mt[5].extend(formations_triggers)
            mt[5].extend(AI_triggers)
            mt[5].extend(napoleonic_field_tactical_triggers)
            mt[5].extend(common_vader_deathcam)
