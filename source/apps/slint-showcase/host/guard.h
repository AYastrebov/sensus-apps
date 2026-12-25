/* SPDX-License-Identifier: MIT
 * Keeps an app that fails from taking the unit down at every start.
 *
 * The unit starts by itself only what a manifest names as a service, and ours name none. But Homebrew's "Start with car" can open any app
 * after each start of the unit. So a start within five minutes of the unit's own is counted in data\starts, and the count goes when
 * the app has run for half a minute or was closed in good order. After three that did not get there, the app does nothing in those five minutes:
 * no Qt, no HMI, no drawing. Opened later, it is a person who tries again, and the app starts as always.
 * The count belongs to one build of the program, so an update gets its own tries. An empty file is a count that a full disk did not take: it holds too.
 * host.cpp includes this once, after g_base. */
enum { GUARD_BOOT = 300000, GUARD_SETTLE = 30000, GUARD_TRIES = 3 };
struct GuardCount { char tries; BYTE program[4]; };
static DWORD guard_began;
static bool guard_armed;

static void guard_file(wchar_t *path) { wsprintfW(path, L"%sdata\\starts", g_base); }

/* CE may begin its clock up to three minutes before zero */
static DWORD guard_uptime() { DWORD t = GetTickCount(); return t >= (DWORD)-180000 ? 0 : t; }

/* tells one build of the program from another: the link's own hash of it, and the size */
static DWORD guard_program()
{
  static BYTE head[1024];
  wchar_t path[320];
  DWORD n = 0, id = 0;
  int at;
  if (!GetModuleFileNameW(0, path, 320)) return 0;
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  if (ReadFile(f, head, sizeof head, &n, 0) && n == sizeof head) {
    memcpy(&at, head + 0x3c, 4);
    if (at > 0 && at < (int)sizeof head - 12) memcpy(&id, head + at + 8, 4);
  }
  id ^= GetFileSize(f, 0);
  CloseHandle(f);
  return id;
}

/* true: this start is one too many */
static bool guard_holds()
{
  wchar_t path[320];
  GuardCount c = {};
  DWORD n = 0, program = guard_program();
  int tries = 0;
  guard_file(path);
  HANDLE f = CreateFileW(path, GENERIC_READ, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f != INVALID_HANDLE_VALUE) {
    if (!ReadFile(f, &c, sizeof c, &n, 0)) n = 1;
    CloseHandle(f);
    guard_armed = true;
    if (!n) tries = GUARD_TRIES;
    else if (n == sizeof c && !memcmp(c.program, &program, 4) && c.tries > '0' && c.tries <= '0' + GUARD_TRIES) tries = c.tries - '0';
  }
  guard_began = GetTickCount();
  if (guard_uptime() >= GUARD_BOOT) return false;
  if (tries >= GUARD_TRIES) return true;
  c.tries = (char)('0' + tries + 1);
  memcpy(c.program, &program, 4);
  bool counted = false;
  f = CreateFileW(path, GENERIC_WRITE, 0, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL | 0x80000000 /* FILE_FLAG_WRITE_THROUGH */, 0);   /* in place: needs no room on a full disk */
  if (f != INVALID_HANDLE_VALUE) {
    counted = WriteFile(f, &c, sizeof c, &n, 0) && n == sizeof c;
    FlushFileBuffers(f);                                 /* the unit may be gone in a moment */
    CloseHandle(f);
    guard_armed = true;
  }
  if (!counted) {
    f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);     /* empty */
    if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
  }
  return false;
}

/* This start was no failure */
static void guard_clear()
{
  if (!guard_armed) return;
  wchar_t path[320];
  guard_file(path);
  guard_armed = false;
  if (DeleteFileW(path)) ihu_log(L"[guard] this start went well");
  wsprintfW(path, L"%sdata\\held.log", g_base);
  DeleteFileW(path);
}

/* Called now and then while the app runs */
static void guard_beat()
{
  if (GetTickCount() - guard_began >= GUARD_SETTLE) guard_clear();
}

static int guard_wait()
{
  while (guard_uptime() < GUARD_BOOT) Sleep(1000);
  return 0;
}
