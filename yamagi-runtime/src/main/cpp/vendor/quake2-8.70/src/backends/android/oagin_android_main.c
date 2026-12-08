/* OAgin Android SDL entry point for the Yamagi Quake II client. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "../../common/header/common.h"

void setCustomCfgDir(const char *dir);

static int is_directory(const char *path)
{
    struct stat st;
    return path != NULL && stat(path, &st) == 0 && S_ISDIR(st.st_mode);
}

__attribute__((visibility("default"))) int SDL_main(int argc, char **argv)
{
    char *binary_dir = NULL;
    char *home_dir = NULL;
    char **filtered = (char **)calloc((size_t)argc + 1, sizeof(char *));
    int filtered_count = 0;
    if (filtered == NULL) return 1;

    for (int i = 0; i < argc; ++i) {
        if (strcmp(argv[i], "-oagin-libdir") == 0 || strcmp(argv[i], "-oagin-homedir") == 0) {
            if (i + 1 >= argc || argv[i + 1] == NULL || argv[i + 1][0] == '\0') {
                free(filtered); return 2;
            }
            if (strcmp(argv[i], "-oagin-libdir") == 0) binary_dir = argv[i + 1];
            else home_dir = argv[i + 1];
            ++i;
            continue;
        }
        filtered[filtered_count++] = argv[i];
    }

    if (binary_dir == NULL || !is_directory(binary_dir) || home_dir == NULL || !is_directory(home_dir)) {
        free(filtered); return 3;
    }
    if (setenv("OAGIN_YQ2_BINDIR", binary_dir, 1) != 0 || setenv("HOME", home_dir, 1) != 0) {
        free(filtered); return 4;
    }
    setenv("LC_ALL", "C", 1);

    for (int i = 0; i < filtered_count; ++i) {
        if (strcmp(filtered[i], "-datadir") == 0) {
            char resolved[MAX_OSPATH];
            if (i + 1 >= filtered_count || !is_directory(filtered[i + 1]) || realpath(filtered[i + 1], resolved) == NULL) {
                free(filtered); return 5;
            }
            Q_strlcpy(datadir, resolved, sizeof(datadir));
        } else if (strcmp(filtered[i], "-cfgdir") == 0) {
            if (i + 1 >= filtered_count || filtered[i + 1][0] == '\0' || strchr(filtered[i + 1], '/') != NULL
                    || strstr(filtered[i + 1], "..") != NULL) {
                free(filtered); return 6;
            }
            setCustomCfgDir(filtered[i + 1]);
        }
    }

    Sys_SetupFPU();
    Qcommon_Init(filtered_count, filtered);
    free(filtered);
    return 0;
}
