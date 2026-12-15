/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Copyright (C) 2026 DDDIGITAL */
/* Solo per le prove nella radice usa e getta: con un solo uid mappato chown verso altri gruppi non può riuscire,
   e aspettare il disco a ogni pacchetto non serve. */
#include <sys/types.h>
int chown(const char *p, uid_t u, gid_t g) { return 0; }
int lchown(const char *p, uid_t u, gid_t g) { return 0; }
int fchown(int f, uid_t u, gid_t g) { return 0; }
int fchownat(int d, const char *p, uid_t u, gid_t g, int fl) { return 0; }
int fsync(int f) { return 0; }
int fdatasync(int f) { return 0; }
int sync_file_range(int f, long a, long b, unsigned int c) { return 0; }
void sync(void) {}
