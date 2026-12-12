/* Diagnostic side module, loaded only in a disposable Pyodide worker. */
#include <Python.h>
#include <emscripten.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    PyMemAllocatorEx original;
    uint64_t counts[5];
} Meter;

static Meter meters[2];
static int active;

static void *count_malloc(void *ctx, size_t size) {
    Meter *m = ctx;
    m->counts[0]++;
    m->counts[4] += size;
    return m->original.malloc(m->original.ctx, size);
}

static void *count_calloc(void *ctx, size_t n, size_t size) {
    Meter *m = ctx;
    m->counts[1]++;
    m->counts[4] += n * size;
    return m->original.calloc(m->original.ctx, n, size);
}

static void *count_realloc(void *ctx, void *ptr, size_t size) {
    Meter *m = ctx;
    m->counts[2]++;
    m->counts[4] += size;
    return m->original.realloc(m->original.ctx, ptr, size);
}

static void count_free(void *ctx, void *ptr) {
    Meter *m = ctx;
    if (ptr != NULL) m->counts[3]++;
    m->original.free(m->original.ctx, ptr);
}

EMSCRIPTEN_KEEPALIVE void start_counts(void) {
    if (active) return;
    memset(meters, 0, sizeof(meters));
    for (int i = 0; i < 2; ++i) {
        PyMemAllocatorDomain domain = i ? PYMEM_DOMAIN_OBJ : PYMEM_DOMAIN_MEM;
        PyMem_GetAllocator(domain, &meters[i].original);
        PyMemAllocatorEx proxy = {&meters[i], count_malloc, count_calloc, count_realloc, count_free};
        PyMem_SetAllocator(domain, &proxy);
    }
    active = 1;
}

EMSCRIPTEN_KEEPALIVE void stop_counts(uint64_t *output) {
    if (!active) return;
    for (int i = 0; i < 2; ++i) {
        PyMem_SetAllocator(i ? PYMEM_DOMAIN_OBJ : PYMEM_DOMAIN_MEM, &meters[i].original);
        memcpy(output + i * 5, meters[i].counts, sizeof(meters[i].counts));
    }
    active = 0;
}
