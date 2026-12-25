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
/* host.cpp, for src/unit.rs; from any thread. Files are in the app's data folder, which updates keep. */
int host_write(const wchar_t *name, const void *bytes, unsigned n);  /* 1 if all of it is written */
int host_read(const wchar_t *name, void *bytes, unsigned n);         /* the file's size, or -1; reads n bytes at most */
int host_thread(DWORD (*work)(void *), void *arg);
/* the app, src/lib.rs */
void app_start(void);
void app_place(int x, int y, unsigned w, unsigned h, int full, int banner);
void app_touch(int kind, int x, int y);
void app_tick(void);        /* while the app is on the screen */
void app_poll(void);        /* always */
void app_hidden(void);      /* it has left the screen */
int app_draw(unsigned short *pixels, unsigned stride, unsigned lines, int *from, int *to);
#ifdef __cplusplus
}
#endif
