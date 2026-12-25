/* SPDX-License-Identifier: MIT
 * The arithmetic of host/rt64.c against the PC's own. The assembler around it runs in the simulator only. */
#include <stdio.h>
#define __attribute__(x)
#define __asm__(x)
#include "../host/rt64.c"
#undef __attribute__
#undef __asm__
static int bad;
#define SAME(what, got, want) do { if ((got) != (want) && bad++ < 9) printf("%s: a = %llx, b = %llx\n", what, a, b); } while (0)
static u64 state = 88172645463325252ull;
static u64 any(void) { state ^= state << 13; state ^= state >> 7; state ^= state << 17; return state >> (state >> 58) ; }
int main(void)
{
  static const u64 edge[] = { 0, 1, 2, 3, 0x7fffffff, 0x80000000, 0xffffffff, 0x100000000, 0x1fffffffffffff, 0x20000000000001, 0x7fffffffffffffff, 0x8000000000000000, 0x8000000000000401, 0xffffffffffffffff };
  enum { N = sizeof edge / sizeof *edge };
  for (int i = 0; i < 300000; i++) {
    u64 a = i < N * N ? edge[i / N] : any(), b = i < N * N ? edge[i % N] : any(), r; s64 s;
    if (i & 1 && i >= N * N) a = 0 - a;
    if (b) {
      SAME("u64 /", shim_udivmod(a, b, &r), a / b); SAME("u64 %", r, a % b);
      if (!(a == 1ull << 63 && b == ~0ull)) { SAME("s64 /", (s64)shim_sdivmod((s64)a, (s64)b, &s), (s64)a / (s64)b); SAME("s64 %", s, (s64)a % (s64)b); }
    }
    unsigned c = (unsigned)a, d = (unsigned)b;
    if (d) {
      SAME("u32", shim_udiv32(c, d), (u64)(c % d) << 32 | c / d);
      if (!(c == 1u << 31 && d == ~0u)) SAME("s32", shim_sdiv32((int)c, (int)d), (u64)(unsigned)((int)c % (int)d) << 32 | (unsigned)((int)c / (int)d));
    }
    SAME("u64 to double", __u64tod(a), (double)a); SAME("s64 to double", __i64tod((s64)a), (double)(s64)a);
    SAME("u64 to float", __u64tos(a), (float)a); SAME("s64 to float", __i64tos((s64)a), (float)(s64)a);
    double f = (double)(a >> 12) / 8; s64 g = (s64)a >> 12;
    SAME("double to u64", __dtou64(f), (u64)f); SAME("double to s64", __dtoi64((double)g / 8), (s64)((double)g / 8));
    SAME("float to u64", __stou64((float)(a >> 2)), (u64)(float)(a >> 2)); SAME("float to s64", __stoi64((float)((s64)a >> 2)), (s64)(float)((s64)a >> 2));
  }
  return bad != 0;
}
