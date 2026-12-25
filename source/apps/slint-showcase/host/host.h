/* SPDX-License-Identifier: MIT */
#pragma once
#include <ihu/ihu.h>
enum { SCREEN_W = 768, SCREEN_H = 1024 };
#ifdef __cplusplus
extern "C" {
#endif
/* screen.c */
int screen_load(void);
void screen_place(int x, int y, int w, int h);
int screen_refresh(void);
void screen_draw(void);
/* host.cpp, for the app: a small file in its data folder that updates keep */
void host_save(const void *bytes, unsigned n);
unsigned host_load(void *bytes, unsigned n);
/* the app, src/lib.rs */
void app_start(void);
void app_place(int x, int y, unsigned w, unsigned h, int full, int banner);
void app_touch(int kind, int x, int y);
void app_tick(void);
int app_draw(unsigned short *pixels, unsigned stride, unsigned lines, int *from, int *to);
#ifdef __cplusplus
}
#endif
