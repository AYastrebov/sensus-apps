/* SPDX-License-Identifier: MIT
 * Keeps an app that fails from taking the unit down at every start.
 *
 * The unit starts by itself only what a manifest names as a service, and ours name none. But Homebrew's "Start with car" can open any app
 * after each start of the unit. So a start within five minutes of the unit's own is counted in data\starts, and the count goes when
 * the app has run for half a minute. After three that did not get there, the app does nothing in those five minutes:
 * no Qt, no HMI, no drawing. Opened later, it is a person who tries again, and the app starts as always.
 * host.cpp includes this once, after g_base. */
enum { GUARD_BOOT = 300000, GUARD_SETTLE = 30000, GUARD_TRIES = 3 };
static DWORD guard_began;
static bool guard_armed;

static void guard_file(wchar_t *path) { wsprintfW(path, L"%sdata\\starts", g_base); }

/* CE may begin its clock up to three minutes before zero */
static DWORD guard_uptime() { DWORD t = GetTickCount(); return t >= (DWORD)-180000 ? 0 : t; }

/* true: this start is one too many */
static bool guard_holds()
{
  wchar_t path[320];
  char c = 0;
  DWORD n = 0;
  guard_file(path);
  HANDLE f = CreateFileW(path, GENERIC_READ, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f != INVALID_HANDLE_VALUE) {
    if (!ReadFile(f, &c, 1, &n, 0) || n != 1) c = 0;
    CloseHandle(f);
    guard_armed = true;
  }
  int tries = c > '0' && c <= '0' + GUARD_TRIES ? c - '0' : 0;
  guard_began = GetTickCount();
  if (guard_uptime() >= GUARD_BOOT) return false;
  if (tries >= GUARD_TRIES) return true;
  c = (char)('0' + tries + 1);
  f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | 0x80000000 /* FILE_FLAG_WRITE_THROUGH */, 0);
  if (f != INVALID_HANDLE_VALUE) {
    WriteFile(f, &c, 1, &n, 0);
    FlushFileBuffers(f);                                 /* the unit may be gone in a moment */
    CloseHandle(f);
    guard_armed = true;
  }
  return false;
}

/* Called now and then while the app runs */
static void guard_beat()
{
  if (!guard_armed || GetTickCount() - guard_began < GUARD_SETTLE) return;
  wchar_t path[320];
  guard_file(path);
  guard_armed = false;
  if (DeleteFileW(path)) ihu_log(L"[guard] this start went well");
  wsprintfW(path, L"%sdata\\held.log", g_base);
  DeleteFileW(path);
}

static int guard_wait()
{
  while (guard_uptime() < GUARD_BOOT) Sleep(1000);
  return 0;
}
