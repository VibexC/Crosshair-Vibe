# Building on Windows

Use Windows x64, Python 3.12 x64 on PATH and the Microsoft Visual C++ x64 runtime. Run Build_EXE.bat in a fresh checkout. Dependencies are installed into .build-env. Review build.log and the output of package_check.py. The packaging check reads the EXE archive and rejects unexpected Qt binaries. The output is in dist.

The Windows workflow builds on pushes to main or master, pull requests and manual runs. Its artifact contains an executable, third-party notices, a ZIP and SHA-256 checksums. The SHA256SUMS file in this checkout identifies only the local test build. Use the artifact's own checksums after rebuilding.

Install WebView2 Runtime. Run the EXE with --self-test in an empty directory. Check for cv-check-*/PASS.txt. This uses a separate profile. No game is launched.
