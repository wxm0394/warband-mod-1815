from header_music import *
####################################################################################################################
#  Each track record contains the following fields:
#  1) Track id: used for referencing tracks.
#  2) Track file: filename of the track
#  3) Track flags. See header_music.py for a list of available flags
#  4) Continue Track flags: Shows in which situations or cultures the track can continue playing. See header_music.py for a list of available flags
####################################################################################################################

# WARNING: You MUST add mtf_module_track flag to the flags of the tracks located under module directory

tracks = [
##  ("losing_battle", "alosingbattle.mp3", sit_calm|sit_action),
##  ("reluctant_hero", "reluctanthero.mp3", sit_action),
##  ("the_great_hall", "thegreathall.mp3", sit_calm),
##  ("requiem", "requiem.mp3", sit_calm),
##  ("silent_intruder", "silentintruder.mp3", sit_calm|sit_action),
##  ("the_pilgrimage", "thepilgrimage.mp3", sit_calm),
##  ("ambushed", "ambushed.mp3", sit_action),
##  ("triumph", "triumph.mp3", sit_action),

##  ("losing_battle", "alosingbattle.mp3", mtf_sit_map_travel|mtf_sit_attack),
##  ("reluctant_hero", "reluctanthero.mp3", mtf_sit_attack),
##  ("the_great_hall", "thegreathall.mp3", mtf_sit_map_travel),
##  ("requiem", "requiem.mp3", mtf_sit_map_travel),
##  ("silent_intruder", "silentintruder.mp3", mtf_sit_map_travel|mtf_sit_attack),
##  ("the_pilgrimage", "thepilgrimage.mp3", mtf_sit_map_travel),
##  ("ambushed", "ambushed.mp3", mtf_sit_attack),
##  ("triumph", "triumph.mp3", mtf_sit_attack),
  ("bogus", "cant_find_this.ogg", 0, 0),
  ("mount_and_blade_title_screen", "title_1815_overture.ogg", mtf_module_track|mtf_sit_main_title|mtf_start_immediately, 0),

  ("ambushed_by_neutral", "siege_1815_charge.ogg", mtf_module_track|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight),
  ("ambushed_by_khergit", 'chopin_polonaise_military.ogg', mtf_module_track|mtf_culture_3|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_culture_all),
  ("ambushed_by_nord", 'rossini_william_tell_overture.ogg', mtf_module_track|mtf_culture_4|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_culture_all),
  ("ambushed_by_rhodok", 'beethoven_symphony_5_1.ogg', mtf_module_track|mtf_culture_5|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_culture_all),
  ("ambushed_by_swadian", "siege_1815_charge.ogg", mtf_module_track|mtf_culture_1|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_culture_all),
  ("ambushed_by_vaegir", 'vivaldi_winter_allegro.ogg', mtf_module_track|mtf_culture_2|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_culture_all),
  ("ambushed_by_sarranid", "siege_1815_charge.ogg", mtf_module_track|mtf_culture_6|mtf_sit_ambushed|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_culture_all),
  
  ("arena_1", "travel_1815_campaign.ogg", mtf_module_track|mtf_sit_arena, 0),
#  ("arena_2", "travel_swadian.ogg", mtf_module_track|mtf_looping|mtf_sit_arena, 0),
  ("armorer", "town_1815_salon.ogg", mtf_module_track|mtf_sit_travel, 0),
  ("bandit_fight", "infiltration_1815_night.ogg", mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),

  ("calm_night_1", "town_1815_salon.ogg", mtf_module_track|mtf_sit_night, mtf_sit_town|mtf_sit_tavern|mtf_sit_travel),
  ("captured", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished, 0),
  ("defeated_by_neutral", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_killed, 0),
  ("defeated_by_neutral_2", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_killed, 0),
  ("defeated_by_neutral_3", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_killed, 0),

  ("empty_village", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished, 0),
  ("encounter_hostile_nords", "infiltration_1815_night.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_encounter_hostile, 0),
  ("escape", "infiltration_1815_night.ogg", mtf_module_track|mtf_persist_until_finished, 0),

  ("fight_1", 'chopin_polonaise_military.ogg', mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),
  ("fight_2", 'beethoven_symphony_5_1.ogg', mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),
  ("fight_3", 'rossini_william_tell_overture.ogg', mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),
  ("fight_as_khergit", "cavalry_1815_charge.ogg", mtf_module_track|mtf_culture_3|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, mtf_culture_all),
  ("fight_4", "cavalry_1815_charge.ogg", mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),  
  ("fight_as_nord", 'tchaikovsky_overture_1812.ogg', mtf_module_track|mtf_culture_4|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, mtf_culture_all),
  ("fight_as_rhodok", 'vivaldi_winter_allegro.ogg', mtf_module_track|mtf_culture_5|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, mtf_culture_all),
#  ("fight_as_swadian", "fight_2.ogg", mtf_module_track|mtf_culture_1|mtf_sit_fight|mtf_sit_multiplayer_fight, mtf_culture_all),
  ("fight_as_vaegir", 'rossini_william_tell_overture.ogg', mtf_module_track|mtf_culture_2|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, mtf_culture_all),
  ("fight_while_mounted_1", "cavalry_1815_charge.ogg", mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),
  ("fight_while_mounted_2", "cavalry_1815_charge.ogg", mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),
  ("fight_while_mounted_3", "cavalry_1815_charge.ogg", mtf_module_track|mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed, 0),
  
  ("infiltration_khergit", "infiltration_1815_night.ogg", mtf_module_track|mtf_culture_3|mtf_sit_town_infiltrate, mtf_culture_all),

  ("killed_by_khergit", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_3|mtf_sit_killed, 0),
#  ("killed_by_neutral", "travel_1815_campaign.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_6|mtf_sit_killed, 0),
#  ("killed_by_nord", "travel_swadian.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_4|mtf_sit_killed, 0),
#  ("killed_by_rhodok", "travel_1815_campaign.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_5|mtf_sit_killed, 0),
  ("killed_by_swadian", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_1|mtf_sit_killed, 0),
#  ("killed_by_vaegir", "travel_1815_campaign.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_2|mtf_sit_killed, 0),
  
  ("lords_hall_khergit", "town_1815_salon.ogg", mtf_module_track|mtf_culture_3|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern|mtf_culture_all),
  ("lords_hall_nord", "town_1815_salon.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),
  ("lords_hall_swadian", "town_1815_salon.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),
  ("lords_hall_rhodok", "town_1815_salon.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),
  ("lords_hall_vaegir", "town_1815_salon.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),

  ("mounted_snow_terrain_calm", "travel_1815_campaign.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_night|mtf_sit_tavern),
  ("neutral_infiltration", "infiltration_1815_night.ogg", mtf_module_track|mtf_sit_town_infiltrate, 0),
  ("outdoor_beautiful_land", 'franz_schubert_marche_militaire.ogg', mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_night|mtf_sit_tavern),
  ("retreat", "defeat_1815_elegy.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_killed, 0),

  ("seige_neutral", "siege_1815_charge.ogg", mtf_module_track|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed),
  ("enter_the_juggernaut", "siege_1815_charge.ogg", mtf_module_track|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed),  
  ("siege_attempt", "siege_1815_charge.ogg", mtf_module_track|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed),  
  ("crazy_battle_music", 'wagner_ride_of_the_valkyries.ogg', mtf_module_track|mtf_sit_siege, mtf_sit_fight|mtf_sit_multiplayer_fight|mtf_sit_ambushed),
  
  ("tavern_1", "tavern_1815_folk.ogg", mtf_module_track|mtf_sit_tavern|mtf_sit_feast, 0),
  ("tavern_2", "tavern_1815_folk.ogg", mtf_module_track|mtf_sit_tavern|mtf_sit_feast, 0),

  ("town_neutral", "town_1815_salon.ogg", mtf_module_track|mtf_sit_town|mtf_sit_travel, mtf_sit_tavern|mtf_sit_night),
  ("town_khergit", "town_1815_salon.ogg", mtf_module_track|mtf_culture_3|mtf_sit_town|mtf_sit_travel, mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("town_nord", "town_1815_salon.ogg", mtf_module_track|mtf_culture_4|mtf_sit_town|mtf_sit_travel, mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("town_rhodok", "town_1815_salon.ogg", mtf_module_track|mtf_culture_5|mtf_sit_town|mtf_sit_travel, mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("town_swadian", "town_1815_salon.ogg", mtf_module_track|mtf_culture_1|mtf_sit_town|mtf_sit_travel, mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("town_vaegir", "town_1815_salon.ogg", mtf_module_track|mtf_culture_2|mtf_sit_town|mtf_sit_travel, mtf_sit_tavern|mtf_sit_night|mtf_culture_all),

  ("travel_khergit", 'strauss_radetzky_march.ogg', mtf_module_track|mtf_culture_3|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("travel_neutral", "travel_1815_campaign.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night),
  ("travel_nord", 'chopin_polonaise_military.ogg', mtf_module_track|mtf_culture_4|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("travel_rhodok", "travel_1815_campaign.ogg", mtf_module_track|mtf_culture_5|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("travel_swadian", 'mozart_eine_kleine_nachtmusik_allegro.ogg', mtf_module_track|mtf_culture_1|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("travel_vaegir", 'franz_schubert_marche_militaire.ogg', mtf_module_track|mtf_culture_2|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night|mtf_culture_all),
  ("travel_sarranid", "travel_1815_campaign.ogg", mtf_module_track|mtf_culture_6|mtf_sit_travel, mtf_sit_town|mtf_sit_tavern|mtf_sit_night|mtf_culture_all),

  ("uncertain_homestead", "infiltration_1815_night.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),
  ("hearth_and_brotherhood", "travel_1815_campaign.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),
  ("tragic_village", "defeat_1815_elegy.ogg", mtf_module_track|mtf_sit_travel, mtf_sit_town|mtf_sit_night|mtf_sit_tavern),

  ("victorious_evil", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished, 0),
  ("victorious_neutral_1", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_victorious, 0),
  ("victorious_neutral_2", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_victorious, 0),
  ("victorious_neutral_3", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished|mtf_sit_victorious, 0),

  ("victorious_swadian", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_1|mtf_sit_victorious, 0),
  ("victorious_vaegir", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_2|mtf_sit_victorious, 0),
  ("victorious_vaegir_2", "victory_1815_triumph.ogg", mtf_module_track|mtf_persist_until_finished|mtf_culture_2|mtf_sit_victorious, 0),
  ("wedding", "town_1815_salon.ogg", mtf_module_track|mtf_persist_until_finished, 0),

  ("coronation", "town_1815_salon.ogg", mtf_module_track|mtf_persist_until_finished, 0),



  
]
