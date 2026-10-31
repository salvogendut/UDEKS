/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef UDEKS_ENGINE_SURFACE_PROTOCOL_H
#define UDEKS_ENGINE_SURFACE_PROTOCOL_H
#include "udeks/task_request.h"
#define ENGINE_SURFACE_VERSION 2u
#define ENGINE_SURFACE_ROWS 21u
#define ENGINE_SURFACE_COLUMNS 25u
/* Version 2: [2, REQUEST, job LE16, 5, row, offset, count].
 * Canonical offsets 0/8/16/24; counts 8/8/8/1. Reply is
 * [2, REPLY, job LE16, errno, row, offset, count, samples...]. */
#define ENGINE_SURFACE_VALIDATE(p,n) \
    (((n)!=8 || (p)[0]!=2 || (p)[1]!=1 || !((p)[2]|(p)[3]))?UDEKS_TREQ_EPROTO: \
     ((p)[4]!=5?UDEKS_TREQ_ENOSYS: \
      ((p)[5]>=21 || (p)[6]>24 || ((p)[6]&7) || \
       (p)[7]!=((p)[6]==24?1:8)?UDEKS_TREQ_EINVAL:0)))
#endif
