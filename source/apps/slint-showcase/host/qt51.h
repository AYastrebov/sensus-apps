/* SPDX-License-Identifier: MIT
 * The parts of Qt 5.1.0 and IVIExtension.dll that the host uses, declared by hand: the unit's DLLs are built with MSVC
 * 2008 and there are no headers for clang to use. Names and argument types make the DLLs' export names. The order of
 * QObject's virtual functions is that of qobject.h in 5.1.0, and must stay so. Idea: OpenIHU's qmlhost. */
#pragma once
#include <ihu/ihu.h>
typedef unsigned short ushort_t;
class QEvent; class QChildEvent; class QMetaMethod; class QObject; class QMessageLogContext;
namespace Qt {
enum ConnectionType { AutoConnection, DirectConnection };
enum TimerType { PreciseTimer, CoarseTimer };
enum GlobalColor { transparent = 19 };
}
class QTimerEvent { public: int timerId() const; };
class QString {
public:
  ~QString();
  static QString fromWCharArray(const ushort_t *s, int n);
  const ushort_t *utf16() const;
  void *d;
};
class QUrl { public: ~QUrl(); static QUrl fromLocalFile(const QString &path); void *d; };
class QVariant { public: QVariant(int v); ~QVariant(); alignas(8) char d[16]; };
class QColor { public: QColor(Qt::GlobalColor c); char d[16]; };
struct QByteArrayData { int ref, size; unsigned alloc; int offset; };

struct QMetaObject {
  enum Call { InvokeMetaMethod };
  class Connection { public: ~Connection(); void *d; };
  const QMetaObject *superdata;
  const void *stringdata;
  const unsigned *data;
  void (*metacall)(QObject *, Call, int, void **);
  const QMetaObject **related;
  void *extra;
};

class QObject {
public:
  virtual const QMetaObject *metaObject() const;
  virtual void *qt_metacast(const char *name);
  virtual int qt_metacall(QMetaObject::Call c, int id, void **a);
  explicit QObject(QObject *parent);
  virtual ~QObject();
  virtual bool event(QEvent *e);
  virtual bool eventFilter(QObject *o, QEvent *e);
  static QMetaObject::Connection connect(const QObject *from, const char *signal, const QObject *to, const char *slot, Qt::ConnectionType type);
  int startTimer(int ms, Qt::TimerType type);
  bool setProperty(const char *name, const QVariant &v);
protected:
  virtual void timerEvent(QTimerEvent *e);
  virtual void childEvent(QChildEvent *e);
  virtual void customEvent(QEvent *e);
  virtual void connectNotify(const QMetaMethod &m);
  virtual void disconnectNotify(const QMetaMethod &m);
  void *d_ptr;
};

class QWindow { public: void show(); void hide(); void requestActivate(); void resize(int w, int h); };
class QQuickItem;
class QQuickWindow { public: void setColor(const QColor &c); void update(); };
class QQuickView {                            /* its first base classes are QQuickWindow, QWindow, QObject: one address */
public:
  enum ResizeMode { SizeViewToRootObject, SizeRootObjectToView };
  explicit QQuickView(QWindow *parent);
  void setSource(const QUrl &url);
  void setResizeMode(ResizeMode mode);
  QQuickItem *rootObject() const;
  template <class T> T *as() { return reinterpret_cast<T *>(this); }
};
class QGuiApplication { public: QGuiApplication(int &argc, char **argv, int flags); static int exec(); };
enum QtMsgType { QtDebugMsg };
typedef void (*QtMessageHandler)(QtMsgType, const QMessageLogContext &, const QString &);
QtMessageHandler qInstallMessageHandler(QtMessageHandler h);

/* the layout the unit gives an app; "free" is where the part that no banner covers begins (sensus-sdk's secondaryX/Y) */
struct Layout { int x, y, w, h, free_x, free_y; unsigned state; };
inline void *operator new(unsigned int, void *p) { return p; }
