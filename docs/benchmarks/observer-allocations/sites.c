// CPython 3.14.2, single-threaded diagnostic worker only. Keep allocator
// callbacks allocation-free. Pin the code objects until the snapshot is read.
#define Py_BUILD_CORE_MODULE
#include <Python.h>
#include "internal/pycore_interpframe.h"
#include <emscripten.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    PyCodeObject *code;
    int offset;
    uint32_t calls[2], bytes[2];
} Entry;
enum { SIZE = 65536 };
static Entry entries[SIZE];
static PyThreadState *thread;
static PyMemAllocatorEx saved[2];
static unsigned lost;
static int installed;

static void record(size_t domain, size_t size) {
    _PyInterpreterFrame *frame = thread->current_frame;
    PyCodeObject *code = frame ? _PyFrame_SafeGetCode(frame) : NULL;
    if (!code) { lost++; return; }
    int offset = _PyFrame_SafeGetLasti(frame);
    uint32_t hash = ((uintptr_t)code >> 3) ^ (offset * 2654435761u);
    for (unsigned i = 0; i < SIZE; ++i) {
        Entry *slot = &entries[(hash + i) % SIZE];
        if (!slot->code) {
            Py_INCREF(code);
            slot->code = code;
            slot->offset = offset;
        }
        if (slot->code == code && slot->offset == offset) {
            slot->calls[domain]++;
            slot->bytes[domain] += size;
            return;
        }
    }
    lost++;
}

static void *allocate(void *ctx, size_t size) {
    PyMemAllocatorEx *a = ctx;
    record(a - saved, size);
    return a->malloc(a->ctx, size);
}
static void *zero(void *ctx, size_t n, size_t size) {
    PyMemAllocatorEx *a = ctx;
    record(a - saved, n * size);
    return a->calloc(a->ctx, n, size);
}
static void *resize(void *ctx, void *ptr, size_t size) {
    PyMemAllocatorEx *a = ctx;
    record(a - saved, size);
    return a->realloc(a->ctx, ptr, size);
}
static void release(void *ctx, void *ptr) {
    PyMemAllocatorEx *a = ctx;
    a->free(a->ctx, ptr);
}
EMSCRIPTEN_KEEPALIVE void start_sites(PyThreadState *t) {
    if (installed || !t) return;
    thread = t;
    lost = 0;
    for (int i = 0; i < 2; ++i) {
        PyMemAllocatorDomain domain = i ? PYMEM_DOMAIN_OBJ : PYMEM_DOMAIN_MEM;
        PyMem_GetAllocator(domain, saved + i);
        PyMemAllocatorEx wrapper = {saved + i, allocate, zero, resize, release};
        PyMem_SetAllocator(domain, &wrapper);
    }
    installed = 1;
}
EMSCRIPTEN_KEEPALIVE unsigned stop_sites(void) {
    if (installed) {
        PyMem_SetAllocator(PYMEM_DOMAIN_MEM, saved);
        PyMem_SetAllocator(PYMEM_DOMAIN_OBJ, saved + 1);
        installed = 0;
    }
    return lost;
}
EMSCRIPTEN_KEEPALIVE Entry *snapshot(void) { return entries; }
EMSCRIPTEN_KEEPALIVE void clear_sites(void) {
    if (installed) return;
    for (int i = 0; i < SIZE; ++i) Py_XDECREF(entries[i].code);
    memset(entries, 0, sizeof(entries));
}
