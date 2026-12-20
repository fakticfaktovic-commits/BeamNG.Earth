# Build and test

The portable core requires a C++17 compiler and CMake 3.16 or newer.

```sh
cmake -S . -B build -DREALIFE_BUILD_TESTS=ON
cmake --build build --config Release
ctest --test-dir build --build-config Release --output-on-failure
```

The test executable checks braking inertia, cornering lean, disabled-state reset, finite outputs, and hard output limits.

These tests do not validate the ATS plugin, SPF ABI compatibility, coordinate signs, or live camera behavior. Those require a Windows build with SPF Framework and an in-game ATS test.
