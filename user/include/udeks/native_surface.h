/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef UDEKS_NATIVE_SURFACE_H
#define UDEKS_NATIVE_SURFACE_H
#include "udeks/native_ipc.h"
/* Task-private, nonrecursive asynchronous row transaction. begin returns
 * 0/error; poll returns 0 pending, 1 complete, 255 error (udeks_errno).
 * Poll performs at most one send/receive; caller sleeps between
 * polls and can process GUI close/resize meanwhile. Complete copies exactly
 * 25 bytes only AFTER authenticating all chunks and closing the endpoint.
 * Caller output is unchanged on pending/error. No accepted request replay,
 * peer rebinding, automatic direct-worker fallback, or retained caller pointer.
 * Each row has a total budget of 600 polls (not per-chunk retries).
 * abort is safe when idle. EXIT/CANCEL also retires the owned endpoint. */
unsigned char udeks_surface_begin(unsigned char row);
unsigned char udeks_surface_poll(signed char *output);
unsigned char udeks_surface_abort(void);
#endif
