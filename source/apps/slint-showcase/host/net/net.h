/* SPDX-License-Identifier: MIT
 * HTTPS on the unit, for src/net.rs. What the unit wants was learnt from aaayd's SPAppstore docs/network-requirements.md
 * (car evidence there); this code is written anew. */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
/* The GUI thread only. The unit opens its way out for one host at a time. */
int net_ask(const char *host);          /* 1 if the unit took the request */
void net_give_back(void);
/* Any thread, but one at a time: these share the socket library, the firewall rule and the answer. */
int net_answer(void);                   /* -1 none yet, 0 granted, else the unit's refusal */
int net_firewall(int all);              /* lets this program out, or all of them. 0, or an error; holds until net_firewall_end */
void net_firewall_end(void);
typedef struct { unsigned address; int found, tried; } NetRoute;
int net_connect(const char *host, NetRoute *r);      /* a socket, or minus: the Winsock error, or NET_NO_... */
enum { NET_NO_SOCKETS = 1, NET_NO_NAMES };             /* no names: the lookup took more than ten seconds */
/* GET. The answer with its head goes to buf. BR_ERR_IO (31) with some bytes: the line was closed without TLS's goodbye, so check
 * that all is there. 0, or an error of BearSSL (bearssl_ssl.h, bearssl_x509.h), or NET_... */
enum { NET_NO_RANDOM = 1001, NET_NO_CLOCK, NET_TIMEOUT, NET_NO_MEMORY };
int net_fetch(int socket, const char *host, const char *path, unsigned seconds, char *buf, unsigned n, unsigned *got);
int net_clock(unsigned short *t);       /* the unit's UTC: year, month, weekday, day, hour, minute, second, ms */
/* The position. The GUI thread only. */
int gps_start(void);                    /* 1 if the unit took the request */
void gps_stop(void);
unsigned gps_read(int *longitude, int *latitude);    /* how many came so far; thousandths of an arcsecond */
#ifdef __cplusplus
}
#endif
