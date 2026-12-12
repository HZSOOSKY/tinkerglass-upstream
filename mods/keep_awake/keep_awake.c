/*
 * keep_awake — keep the DJI Goggles 3 screen awake when unworn.
 *
 * DJI's libapp_util.so drives screen sleep through ProximityManager::setAway(bool)
 * and gls_sysmode_{get,push}_proximity(). Interposing these keeps the reported
 * proximity state as "worn" (away = false / 0) while enabled, without touching
 * DJI's persistent user-settings database.
 *
 * SPDX-License-Identifier: AGPL-3.0-or-later
 */
#include <dlfcn.h>
#include <stdbool.h>
#include <stddef.h>

#include "tg.h"

TG_MOD("keep_awake");

typedef void (*set_away_fn)(void *self, bool away);
typedef void *(*get_inst_fn)(void);
typedef int (*get_prox_fn)(void);
typedef int (*push_prox_fn)(int away);

static const tg_host *H;
static int g_active;
static int g_enabled = 1;
static int g_suppressed_logged;

static set_away_fn g_real_set_away;
static get_inst_fn g_real_get_inst;
static get_prox_fn g_real_get_prox;
static push_prox_fn g_real_push_prox;

static set_away_fn real_set_away(void) {
    set_away_fn fn = __atomic_load_n(&g_real_set_away, __ATOMIC_RELAXED);
    if (!fn) {
        fn = (set_away_fn)dlsym(RTLD_NEXT, "_ZN16ProximityManager7setAwayEb");
        __atomic_store_n(&g_real_set_away, fn, __ATOMIC_RELAXED);
    }
    return fn;
}

static get_prox_fn real_get_prox(void) {
    get_prox_fn fn = __atomic_load_n(&g_real_get_prox, __ATOMIC_RELAXED);
    if (!fn) {
        fn = (get_prox_fn)dlsym(RTLD_NEXT, "gls_sysmode_get_proximity");
        __atomic_store_n(&g_real_get_prox, fn, __ATOMIC_RELAXED);
    }
    return fn;
}

static push_prox_fn real_push_prox(void) {
    push_prox_fn fn = __atomic_load_n(&g_real_push_prox, __ATOMIC_RELAXED);
    if (!fn) {
        fn = (push_prox_fn)dlsym(RTLD_NEXT, "gls_sysmode_push_proximity");
        __atomic_store_n(&g_real_push_prox, fn, __ATOMIC_RELAXED);
    }
    return fn;
}

static int read_enabled(void) {
    char v[16];
    if (H->cfg_get(NULL, "enabled", v, sizeof v) <= 0) return 1;
    return v[0] == '1';
}

static void note_suppressed(const char *where) {
    if (!__atomic_exchange_n(&g_suppressed_logged, 1, __ATOMIC_RELAXED) && H)
        TG_LOG(H, TG_INFO, "suppressed proximity-away via %s (screen kept awake)", where);
}

__attribute__((visibility("default")))
void _ZN16ProximityManager7setAwayEb(void *self, bool away) {
    if (__atomic_load_n(&g_active, __ATOMIC_ACQUIRE) &&
        __atomic_load_n(&g_enabled, __ATOMIC_RELAXED) && away) {
        note_suppressed("ProximityManager::setAway");
        away = false;
    }
    set_away_fn fn = real_set_away();
    if (fn) fn(self, away);
}

__attribute__((visibility("default")))
int gls_sysmode_get_proximity(void) {
    if (__atomic_load_n(&g_active, __ATOMIC_ACQUIRE) &&
        __atomic_load_n(&g_enabled, __ATOMIC_RELAXED)) {
        return 0;
    }
    get_prox_fn fn = real_get_prox();
    return fn ? fn() : 0;
}

__attribute__((visibility("default")))
int gls_sysmode_push_proximity(int away) {
    if (__atomic_load_n(&g_active, __ATOMIC_ACQUIRE) &&
        __atomic_load_n(&g_enabled, __ATOMIC_RELAXED) && away) {
        note_suppressed("gls_sysmode_push_proximity");
        away = 0;
    }
    push_prox_fn fn = real_push_prox();
    return fn ? fn(away) : 0;
}

__attribute__((visibility("default")))
void tg_mod_changed(int what) {
    if (!(what & TG_CHANGED_CONFIG) || !H) return;
    int en = read_enabled();
    int prev = __atomic_exchange_n(&g_enabled, en, __ATOMIC_RELAXED);
    if (en == prev) return;
    __atomic_store_n(&g_suppressed_logged, 0, __ATOMIC_RELAXED);
    TG_LOG(H, TG_INFO, "keep_awake %s", en ? "enabled" : "disabled");
    if (en) {
        set_away_fn fn = real_set_away();
        if (fn && g_real_get_inst) {
            void *mgr = g_real_get_inst();
            if (mgr) fn(mgr, false);
        }
    }
}

__attribute__((visibility("default")))
int tg_mod_init(const tg_host *host) {
    H = host;
    g_real_get_inst = (get_inst_fn)dlsym(RTLD_DEFAULT, "_ZN16ProximityManager11getInstanceEv");
    (void)real_set_away();
    (void)real_get_prox();
    (void)real_push_prox();
    int en = read_enabled();
    __atomic_store_n(&g_enabled, en, __ATOMIC_RELAXED);
    __atomic_store_n(&g_active, 1, __ATOMIC_RELEASE);
    TG_LOG(H, TG_INFO, "ready (enabled=%d, setAway=%d, getProx=%d, pushProx=%d)",
           en, g_real_set_away != NULL, g_real_get_prox != NULL, g_real_push_prox != NULL);
    return 0;
}
