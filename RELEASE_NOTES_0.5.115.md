# OAgin 0.5.115

- Corrects Quake 4 native-log collection: openQ4 writes `logFileName logs/openq4.log` under `fs_savepath/baseoq4/logs/`, while OpenAL writes to the explicit `fs_savepath/logs/openal-soft.log` path.
- Captures both bounded log tails into `oagin.log` after SDL pauses or destroys, and refuses symlink components or paths outside the private Quake 4 profile.
- Keeps the verified Quake 4 Core #355 and all other independently verified Engine Core artifacts unchanged; this is a package-only APK update.
- App version: 0.5.115 / versionCode 123.
- The additional native trace should identify whether Android touch reaches SDL routing, the retained-menu pointer queue, EventLoop and MenuEvent. Physical menu activation remains unverified until the next device log shows a consumed menu command.
