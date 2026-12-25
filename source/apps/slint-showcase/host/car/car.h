/* SPDX-License-Identifier: MIT
 * Two settings of the unit, and whether the car drives, for src/car.rs. The GUI thread only. Not seen in a car yet by us. Each first call is logged before it is made, so a crash
 * shows which one it was. */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
int car_night(void);                    /* 1 is night, 0 day; -1: the unit does not tell. The way of SensusAuto */
int car_language(void);                 /* the unit's number for its language; -1: it does not tell */
int car_listen(void);                   /* 1: the car's messages about driving are heard from now on. The way of SensusAuto */
void car_unlisten(void);
int car_driving(int *level);            /* -1 no message yet, 0 free to use everything, 1 restricted */
#ifdef __cplusplus
}
#endif
