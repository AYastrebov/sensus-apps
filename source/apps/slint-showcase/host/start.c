/* SPDX-License-Identifier: MIT
 * The C start-up, from OpenIHU's crt0.c, without its byte-by-byte memcpy and memset: Rust's compiler_builtins has faster
 * ones, and the drawing depends on them. */
#include <ihu/ihu.h>
HINSTANCE ihu_instance;
LPWSTR ihu_cmdline;
int WinMainCRTStartup(HINSTANCE inst, HINSTANCE prev, LPWSTR cmd, int show)
{
  (void)prev; (void)show;
  ihu_instance = inst;
  ihu_cmdline = cmd;
  return ihu_main();
}
size_t ihu_wcslen(const wchar_t *s) { size_t n = 0; while (s[n]) n++; return n; }
