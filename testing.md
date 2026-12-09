
## SPM 1.0.1 on Solaris 7 SPARC

Both distribution recipes used GCC 15.3.0 for the MicroSPARC II target at source revision d62e69004a2ad4685e0e9784daad9e8dc9c344a8. The build produced two staging archives in an empty output directory. The pipeline SVR4 finalizer produced the LZW-compressed release files.

A fresh scratch database in the Solaris 7 SPARC QEMU guest received the released libsolcompat dependency and the new bootstrap package. The installed bootstrap CLI reported 1.0.1. Native pkgadd then installed the full package from v1.0.0 and started its update agent. Before upgrading, the test disabled two external repositories and added a custom disabled repository. The full 1.0.1 package preserved the configuration byte-for-byte, stopped the old agent and started the updated agent with a new PID. Both installed CLIs reported 1.0.1. The GUI's shared libraries resolved, the CDE launcher and action were installed, and the two service links were present. Interactive GUI operation was outside this run.

Using the preserved configuration, the installed CLI fetched the 134-entry catalog over HTTPS and verified and installed libgcc, libstdc++ and GNU Chess r2. Libsolcompat was already installed. Native package records confirmed all four package IDs and GNU Chess PSTAMP linux1796805484. The guest used a loopback HTTPS fixture serving the public catalog and release bytes with a test CA. Direct GitHub DNS was unavailable in this guest.

All 38 host tests passed. GitHub CodeQL reported zero open PR findings. SHA256SUMS records the digests of the tested compressed files.
