#ifndef ANDROID_ADAPTERS_H
#define ANDROID_ADAPTERS_H

#include <cstdint>
#include <ctype.h>
#include <cstdarg>
#include <errno.h>

#define ENGINE_API
#define PLATFORM_UNIX 1
#define USE_PORTABLE_C 1

static_assert(sizeof(void *) == sizeof(std::uintptr_t), "uintptr_t must represent native pointers");
static_assert(sizeof(void *) == 8, "OAgin Serious Sam Android runtime requires the AArch64 LP64 data model");

int64_t getTimeNsec();

unsigned int _rotl(unsigned int value, int shift);

char *strupr(char *string);

#include <AndroidAdapters/win-constants.h>

#endif // ANDROID_ADAPTERS_H
