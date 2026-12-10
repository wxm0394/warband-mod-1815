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
        # Enemy far -> switch back to musket (item_id - 1) if not charging
        (eq, ":in_bayonet", 1),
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
]

# ============================================================================
# 4. Napoleonic 1815 Battle Triggers (Volley Fire V-key & Auto-Bayonet)
# ============================================================================
napoleonic_battle_init = (
  ti_before_mission_start, 0, 0, [], [
    (assign, "$g_nap_volley_mode", 0),
    (assign, "$g_nap_volley_state", 0), # 0 = reloading/holding, 1 = firing
    (assign, "$g_nap_volley_timer", 0),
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

napoleonic_battle_triggers = [
  napoleonic_battle_init,
  napoleonic_volley_toggle,
  napoleonic_volley_tick,
  napoleonic_auto_bayonet_trigger,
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
            mt[5].extend(common_vader_deathcam)
