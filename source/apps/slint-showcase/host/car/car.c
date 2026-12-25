/* SPDX-License-Identifier: MIT */
#include "../host.h"
#include "car.h"

static void *proc(HANDLE dll, const wchar_t *name)
{
  void *p = dll ? GetProcAddressW(dll, name) : 0;
  if (dll && !p) ihu_log(L"[car] no %s", name);
  return p;
}
static HANDLE library(const wchar_t *name)
{
  HANDLE h = LoadLibraryW(name);
  if (!h) ihu_log(L"[car] %s: error %u", name, GetLastError());
  return h;
}
static HANDLE framework(void)
{
  static HANDLE h; static int tried;
  if (!tried) { tried = 1; h = library(L"QtVictoriaIF.dll"); }
  return h;
}
#define FIND(f, dll, name) (*(void **)&(f) = proc(dll, name))
typedef void *(*Instance)(void);
typedef int (*Ask)(void *);
typedef int (*Listen)(void *, const void *);
#define YES(x) ((x) & 0xff)                             /* a C++ bool is the low byte only */

/* ---- day and night ---- */

int car_night(void)
{
  static void *(*make)(void *); static int (*get)(void *); static void (*drop)(void *);
  static int state;
  static unsigned settings[512];                         /* the unit's class; its size is not known, SensusAuto gets by with 256 bytes */
  if (!state) {
    HANDLE m = library(L"AppSettingLib.dll");
    state = FIND(make, m, L"??0APS_UserDataSetting@@QAA@XZ") && FIND(get, m, L"?GetNightMode@APS_UserDataSetting@@QAAEXZ") &&
            FIND(drop, m, L"??1APS_UserDataSetting@@UAA@XZ") ? 1 : 2;
    if (state == 1) ihu_log(L"[car] asks for the night setting");
  }
  if (state != 1) return -1;
  make(settings);
  int n = YES(get(settings));
  drop(settings);
  static int before = -1;
  if (n != before) ihu_log(L"[car] the night setting is %d", n);
  return before = n;
}

/* ---- driving: a listener is a pointer to a table of functions, a destructor first. The calls may come on any thread. What the other
 * entries bring is not logged: some of it may be private. ---- */

static volatile int drive_level, drive_told = -1;
static void drive_other(void *self) { (void)self; }
static void drive(void *self, int level, int restricted)
{
  (void)self;
  __atomic_store_n(&drive_level, level, __ATOMIC_SEQ_CST);
  __atomic_store_n(&drive_told, YES(restricted) != 0, __ATOMIC_SEQ_CST);
}
#define O (void *)drive_other
static void *const drive_table[24] = { O, O, (void *)drive, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O, O };
static const struct { void *const *table; } driver = { drive_table };
static struct { int state; Instance instance; Listen on, off; } hu;

int car_listen(void)
{
  if (!hu.state) {
    HANDLE m = framework();
    hu.state = FIND(hu.instance, m, L"?GetInstance@QVICIFHUInfo@@SAPAV1@XZ") && FIND(hu.on, m, L"?AddEventCallback@QVICIFHUInfo@@QAA_NPBVAbstractQVICIFHUInfoCallBack@@@Z") &&
               FIND(hu.off, m, L"?DeleteEventCallback@QVICIFHUInfo@@QAA_NPBVAbstractQVICIFHUInfoCallBack@@@Z") ? 1 : 2;
  }
  void *o = hu.state == 1 ? hu.instance() : 0;
  if (!o) return 0;
  drive_told = -1;
  ihu_log(L"[car] listens for driving");
  int ok = YES(hu.on(o, &driver));
  ihu_log(L"[car] heard: %d", ok);
  return ok != 0;
}
void car_unlisten(void)
{
  void *o = hu.state == 1 ? hu.instance() : 0;
  if (o) ihu_log(L"[car] listens no more: %d", YES(hu.off(o, &driver)));
}
int car_driving(int *level) { *level = __atomic_load_n(&drive_level, __ATOMIC_SEQ_CST); return __atomic_load_n(&drive_told, __ATOMIC_SEQ_CST); }

/* ---- the language. The function is only known from the DLL's export list; which number is which language is not known. ---- */

int car_language(void)
{
  static Instance instance; static Ask ask; static int state;
  if (!state) {
    HANDLE m = framework();
    state = FIND(instance, m, L"?GetInstance@QVICIFHUInfo@@SAPAV1@XZ") &&
            FIND(ask, m, L"?RequestGetSystemLanguage@QVICIFHUInfo@@QBA?AW4QVICIF_SYSTEM_LANGUAGE@QVICIFCommon@@XZ") ? 1 : 2;
  }
  void *o = state == 1 ? instance() : 0;
  if (!o) return -1;
  ihu_log(L"[car] asks for the language");
  int n = ask(o);
  ihu_log(L"[car] the language is number %d", n);
  return n;
}
