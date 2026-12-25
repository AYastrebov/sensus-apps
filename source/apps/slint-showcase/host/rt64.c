/* SPDX-License-Identifier: MIT
 * __rt_udiv64: MSVC ARM helper. In: r0:r1 divisor, r2:r3 dividend. Out: r0:r1 quotient, r2:r3 remainder. */
typedef unsigned long long u64; typedef long long s64;
u64 shim_udivmod(u64 n, u64 d, u64 *rem)
{
  u64 q = 0, r = 0;
  for (int i = 63; i >= 0; i--) { r = (r << 1) | ((n >> i) & 1); if (r >= d) { r -= d; q |= 1ull << i; } }
  *rem = r; return q;
}
u64 shim_sdivmod(s64 n, s64 d, s64 *rem)
{
  u64 r, q = shim_udivmod(n < 0 ? 0 - (u64)n : n, d < 0 ? 0 - (u64)d : d, &r);
  *rem = n < 0 ? 0 - r : r; return (n < 0) != (d < 0) ? 0 - q : q;
}
#define SHIM(name, fn) __attribute__((naked)) void name(void) { \
  __asm__("push {r4, lr}\n sub sp, #16\n mov r12, r0\n mov r4, r1\n mov r0, r2\n mov r1, r3\n mov r2, r12\n mov r3, r4\n" \
          "add r12, sp, #8\n str r12, [sp]\n bl " fn "\n ldrd r2, r3, [sp, #8]\n add sp, #16\n pop {r4, pc}\n"); }
SHIM(__rt_udiv64, "shim_udivmod")
SHIM(__rt_sdiv64, "shim_sdivmod")
/* 32-bit division, for the Cortex-A9. In: r0 divisor, r1 dividend. Out: r0 quotient, r1 remainder. */
u64 shim_udiv32(unsigned n, unsigned d)
{
  unsigned q = 0;
  if (!d) __builtin_trap();
  if (n >= d) {
    int s = __builtin_clz(d) - __builtin_clz(n);
    for (d <<= s; s >= 0; s--, d >>= 1) if (n >= d) { n -= d; q |= 1u << s; }
  }
  return (u64)n << 32 | q;
}
u64 shim_sdiv32(int n, int d)
{
  u64 u = shim_udiv32(n < 0 ? 0 - (unsigned)n : n, d < 0 ? 0 - (unsigned)d : d);
  unsigned q = (unsigned)u, r = (unsigned)(u >> 32);
  if ((n < 0) != (d < 0)) q = 0 - q;
  if (n < 0) r = 0 - r;
  return (u64)r << 32 | q;
}
#define SWAP(name, fn) __attribute__((naked)) void name(void) { __asm__("mov r12, r0\n mov r0, r1\n mov r1, r12\n b.w " fn "\n"); }
SWAP(__rt_udiv, "shim_udiv32")
SWAP(__rt_sdiv, "shim_sdiv32")
/* 64-bit <-> float helpers of the MSVC ARM runtime (hard-float register convention, as clang's Windows target uses) */
double __u64tod(u64 x) { return (double)(unsigned)(x >> 32) * 4294967296.0 + (double)(unsigned)x; }
double __i64tod(s64 x) { return x < 0 ? -__u64tod(0 - (u64)x) : __u64tod(x); }
float __u64tos(u64 x) { if (x >> 53) x = (x & ~0xFFFull) | ((x & 0xFFF) ? 0x800 : 0); return (float)__u64tod(x); }
float __i64tos(s64 x) { return x < 0 ? -__u64tos(0 - (u64)x) : __u64tos(x); }
u64 __dtou64(double d) { unsigned h; if (!(d > 0)) return 0; h = (unsigned)(d / 4294967296.0); return ((u64)h << 32) | (unsigned)(d - (double)h * 4294967296.0); }
s64 __dtoi64(double d) { return d < 0 ? (s64)(0 - __dtou64(-d)) : (s64)__dtou64(d); }
u64 __stou64(float f) { return __dtou64(f); }
s64 __stoi64(float f) { return __dtoi64(f); }
/* r4 = stack words wanted; touches each page down to there; returns r4 = bytes */
__attribute__((naked)) void __chkstk(void)
{
  __asm__("push {r0, r1}\n lsl r4, r4, #2\n mov r0, sp\n sub r1, r0, r4\n"
          "1: sub r0, r0, #4096\n cmp r0, r1\n blo 2f\n ldr r12, [r0]\n b 1b\n2: ldr r12, [r1]\n pop {r0, r1}\n bx lr\n");
}
