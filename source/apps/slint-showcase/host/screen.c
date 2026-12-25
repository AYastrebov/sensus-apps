/* SPDX-License-Identifier: MIT
 * Puts the app's RGB565 picture on the screen with OpenGL ES 2, on top of what Qt has just drawn and in Qt's own context.
 * Every setting it changes is put back. No function that takes a float by value is called. The library is loaded by
 * name while running, so that a unit without it gives a line in the log and not an app that does not start. */
#include <ihu/ihu.h>
#include <ihu/gles2.h>
#include "host.h"
enum { GL_CURRENT_PROGRAM = 0x8B8D, GL_ARRAY_BUFFER_BINDING = 0x8894, GL_ACTIVE_TEXTURE = 0x84E0, GL_TEXTURE_BINDING_2D = 0x8069,
       GL_VERTEX_ATTRIB_ARRAY_ENABLED = 0x8622 };         /* not in the SDK's header */

#define GL(X) \
  X(GLuint, glCreateShader, (GLenum)) X(void, glShaderSource, (GLuint, GLsizei, const char *const *, const GLint *)) \
  X(void, glCompileShader, (GLuint)) X(void, glGetShaderiv, (GLuint, GLenum, GLint *)) X(GLuint, glCreateProgram, (void)) \
  X(void, glAttachShader, (GLuint, GLuint)) X(void, glBindAttribLocation, (GLuint, GLuint, const char *)) \
  X(void, glLinkProgram, (GLuint)) X(void, glGetProgramiv, (GLuint, GLenum, GLint *)) X(void, glUseProgram, (GLuint)) \
  X(void, glGenTextures, (GLsizei, GLuint *)) X(void, glBindTexture, (GLenum, GLuint)) X(void, glActiveTexture, (GLenum)) \
  X(void, glTexParameteri, (GLenum, GLenum, GLint)) X(void, glPixelStorei, (GLenum, GLint)) \
  X(void, glTexImage2D, (GLenum, GLint, GLint, GLsizei, GLsizei, GLint, GLenum, GLenum, const void *)) \
  X(void, glTexSubImage2D, (GLenum, GLint, GLint, GLint, GLsizei, GLsizei, GLenum, GLenum, const void *)) \
  X(void, glViewport, (GLint, GLint, GLsizei, GLsizei)) X(void, glGetIntegerv, (GLenum, GLint *)) \
  X(GLboolean, glIsEnabled, (GLenum)) X(void, glEnable, (GLenum)) X(void, glDisable, (GLenum)) X(void, glBindBuffer, (GLenum, GLuint)) \
  X(void, glGetVertexAttribiv, (GLuint, GLenum, GLint *)) X(void, glEnableVertexAttribArray, (GLuint)) \
  X(void, glDisableVertexAttribArray, (GLuint)) X(void, glVertexAttribPointer, (GLuint, GLint, GLenum, GLboolean, GLsizei, const void *)) \
  X(void, glDrawArrays, (GLenum, GLint, GLsizei)) X(GLenum, glGetError, (void))
#define X(r, n, a) static r (*p_##n) a;
GL(X)
#undef X

static unsigned short pixels[SCREEN_W * SCREEN_H];
static int place_x, place_y, place_w, place_h;
static int dirty_from, dirty_to;                       /* lines that the texture does not have yet */
static int state;                                      /* 0 to be set up, 1 ready, -1 not possible */
static GLuint program, texture;

int screen_load(void)
{
  HANDLE dll = LoadLibraryW(L"libGLESv2.dll");
  if (!dll) { ihu_log(L"[screen] libGLESv2.dll: error %u", GetLastError()); return 0; }
#define X(r, n, a) if (!(p_##n = GetProcAddressW(dll, L## #n))) { ihu_log(L"[screen] libGLESv2.dll has no " L## #n); return 0; }
  GL(X)
#undef X
  return 1;
}

void screen_place(int x, int y, int w, int h) { place_x = x; place_y = y; place_w = w; place_h = h; dirty_from = 0; dirty_to = h; }

/* asks the app for what has changed; 1 if the window has to be drawn again */
int screen_refresh(void)
{
  int from, to;
  if (!app_draw(pixels, SCREEN_W, SCREEN_H, &from, &to)) return 0;
  if (dirty_from >= dirty_to) { dirty_from = from; dirty_to = to; }
  else { if (from < dirty_from) dirty_from = from; if (to > dirty_to) dirty_to = to; }
  return 1;
}

static GLuint shader(GLenum kind, const char *text)
{
  GLint ok = 0;
  GLuint s = p_glCreateShader(kind);
  p_glShaderSource(s, 1, &text, 0);
  p_glCompileShader(s);
  p_glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
  if (!ok) ihu_log(L"[screen] shader %x does not compile", kind);
  return ok ? s : 0;
}

static int set_up(void)
{
  GLint ok = 0;
  GLuint v = shader(GL_VERTEX_SHADER, "attribute highp vec4 p; varying highp vec2 at; void main() { at = p.zw; gl_Position = vec4(p.xy, 0.0, 1.0); }");
  GLuint f = shader(GL_FRAGMENT_SHADER, "uniform sampler2D t; varying highp vec2 at; void main() { gl_FragColor = vec4(texture2D(t, at).rgb, 1.0); }");
  if (!v || !f) return -1;
  program = p_glCreateProgram();
  p_glAttachShader(program, v);
  p_glAttachShader(program, f);
  p_glBindAttribLocation(program, 0, "p");
  p_glLinkProgram(program);
  p_glGetProgramiv(program, GL_LINK_STATUS, &ok);
  if (!ok) { ihu_log(L"[screen] the program does not link"); return -1; }
  p_glGenTextures(1, &texture);
  p_glBindTexture(GL_TEXTURE_2D, texture);
  p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
  p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
  p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
  p_glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, SCREEN_W, SCREEN_H, 0, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, pixels);
  return 1;
}

/* Qt's afterRendering signal */
void screen_draw(void)
{
  static const GLenum switches[] = { GL_BLEND, GL_DEPTH_TEST, GL_SCISSOR_TEST, GL_CULL_FACE, GL_STENCIL_TEST };
  static float quad[16];
  GLint view[4], prog, buffer, unit, bound, align, attrib;
  GLboolean on[5];
  int i, first = state == 0;
  if (state < 0 || place_w <= 0 || place_h <= 0) return;
  p_glGetIntegerv(GL_VIEWPORT, view);
  p_glGetIntegerv(GL_CURRENT_PROGRAM, &prog);
  p_glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &buffer);
  p_glGetIntegerv(GL_UNPACK_ALIGNMENT, &align);
  p_glGetIntegerv(GL_ACTIVE_TEXTURE, &unit);
  p_glActiveTexture(GL_TEXTURE0);
  p_glGetIntegerv(GL_TEXTURE_BINDING_2D, &bound);
  p_glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_ENABLED, &attrib);
  for (i = 0; i < 5; i++) if ((on[i] = p_glIsEnabled(switches[i]))) p_glDisable(switches[i]);
  p_glPixelStorei(GL_UNPACK_ALIGNMENT, 2);

  if (first) state = set_up();
  if (state > 0) {
    float u = (float)place_w / SCREEN_W, v = (float)place_h / SCREEN_H;
    const float q[16] = { -1, 1, 0, 0,  1, 1, u, 0,  -1, -1, 0, v,  1, -1, u, v };
    for (i = 0; i < 16; i++) quad[i] = q[i];
    p_glBindTexture(GL_TEXTURE_2D, texture);
    if (dirty_from < dirty_to)
      p_glTexSubImage2D(GL_TEXTURE_2D, 0, 0, dirty_from, SCREEN_W, dirty_to - dirty_from, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, pixels + dirty_from * SCREEN_W);
    dirty_from = dirty_to = 0;
    p_glUseProgram(program);
    p_glBindBuffer(GL_ARRAY_BUFFER, 0);
    p_glViewport(place_x, view[3] - place_y - place_h, place_w, place_h);      /* OpenGL counts from the bottom */
    p_glEnableVertexAttribArray(0);
    p_glVertexAttribPointer(0, 4, GL_FLOAT, 0, 0, quad);
    p_glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    if (first) ihu_log(L"[screen] first picture, window %d x %d, OpenGL error %u", view[2], view[3], p_glGetError());
  }

  if (!attrib) p_glDisableVertexAttribArray(0);
  for (i = 0; i < 5; i++) if (on[i]) p_glEnable(switches[i]);
  p_glPixelStorei(GL_UNPACK_ALIGNMENT, align);
  p_glBindTexture(GL_TEXTURE_2D, (GLuint)bound);
  p_glActiveTexture((GLenum)unit);
  p_glBindBuffer(GL_ARRAY_BUFFER, (GLuint)buffer);
  p_glUseProgram((GLuint)prog);
  p_glViewport(view[0], view[1], view[2], view[3]);
}
