# OAgin 0.5.82

- Defer FTEQW native library loading and engine startup until Android reports a valid landscape Surface (width greater than height and ORIENTATION_LANDSCAPE); attach that same confirmed Surface after startup.
- Keep the existing Activity/config landscape lock, per-launch gl_screenangle 0 manifest override and detailed Surface/orientation diagnostics.
- Update the idempotent upstream FTEQW Activity hardener so future source imports retain the landscape Surface startup gate.
- Reuse FTEQW ARM64 Core #49090407738 unchanged; no FTEQW native rebuild is required.
- Pin the newly built and published DOOM 3 BFG ARM64 Core #50529736283 in the app-only Core artifact manifest. Reuse that Core; no second BFG build is required.
- Increment app version to 0.5.82 / versionCode 90.
- Physical-device verification is still pending. After installing the BFG Core, fully stop/restart OAgin before launching BFG again.
