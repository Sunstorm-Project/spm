# Testing

## GNU Chess on Solaris 7 SPARC

In a fresh Solaris package database with an empty SPM index and download cache, run:

```sh
spm update
spm install SSTgchss
```

A guest-local HTTPS fixture served the public catalog and original release bytes. The test root trusted the fixture CA and resolved the catalog and package hostnames to loopback. The normal client imported 134 entries, downloaded and verified all four package files, and installed SSTlsolc, SSTlgcc, SSTlstdc and SSTgchss in that order. The native database recorded GNU Chess VERSION 6.3.0 and PSTAMP linux1796805484. Direct GitHub access from this guest timed out during DNS resolution.

A separate upgrade check started with manually installed GNU Chess 6.3.0, PSTAMP linux1796804117. With the verified r2 datastream cached, `spm upgrade` installed r2 and a repeat invocation reported no available upgrades. Both checks used a native diagnostic CLI build.

## SPM 1.0.1 on Solaris 7 SPARC

Both distribution recipes used GCC 15.3.0 for the MicroSPARC II target at source revision d62e69004a2ad4685e0e9784daad9e8dc9c344a8. The build produced two staging archives in an empty output directory. The pipeline SVR4 finalizer produced the LZW-compressed release files.

A fresh scratch database in the Solaris 7 SPARC QEMU guest received the released libsolcompat dependency and the new bootstrap package. The installed bootstrap CLI reported 1.0.1. Native pkgadd then installed the full package from v1.0.0 and started its update agent. Before upgrading, the test disabled two external repositories and added a custom disabled repository. The full 1.0.1 package preserved the configuration byte-for-byte, stopped the old agent and started the updated agent with a new PID. Both installed CLIs reported 1.0.1. The GUI's shared libraries resolved, the CDE launcher and action were installed, and the two service links were present. Interactive GUI operation was outside this run.

Using the preserved configuration, the installed CLI fetched the 134-entry catalog over HTTPS and verified and installed libgcc, libstdc++ and GNU Chess r2. Libsolcompat was already installed. Native package records confirmed all four package IDs and GNU Chess PSTAMP linux1796805484. The guest used a loopback HTTPS fixture serving the public catalog and release bytes with a test CA. Direct GitHub DNS was unavailable in this guest.

All 38 host tests passed. GitHub CodeQL reported zero open PR findings. SHA256SUMS records the digests of the tested compressed files.

## Live GitHub and Motif on a physical SPARCstation 4

On Solaris 7, the host downloaded the published SPM 1.0.1 archive from GitHub and verified its SHA-256. Native pkgadd upgraded SPM and preserved the existing repository configuration byte-for-byte. The first update stopped at an obsolete repository that returned HTTP 404. After removing that entry, `spm update` succeeded with 136 packages from the live catalog and two from the other configured repositories.

With both libraries initially absent, `spm install SSTlvor` downloaded and installed libogg 1.3.5 followed by libvorbis 1.3.7. Both commands exited successfully. A native program initialized and cleared an Ogg stream and a Vorbis info structure and reported `Xiph.Org libVorbis 1.3.7`.

The harness launched the installed Motif client on the SPARCstation. A separate authenticated X11 display rendered its window. Selecting a package and clicking **Deps** displayed its dependency tree and a successful completion message. This exercised the GUI on the SPARC without taking over the physical console.

## Catalog build stamps

SPM 1.0.2 imported 142 package files from the signed catalog on an emulated Solaris 7 SPARCstation 4. The guest retrieved the catalog from a local HTTPS test server. The SHA-256 of the tested catalog was `a1fa98364833ac100fc5152c6c537682b0ec1bdd98e746dde67b80dd9e888d74`.

A host-side test exercised the SPM catalog importer, native package database reader, and installed-status lookup. For each of the 142 files, a fixture with the published package code and build stamp matched exactly that file. Replacing the stamp with an unknown value produced no match. All 284 checks passed.

On the Solaris guest, `spm upgrade omni` installed Omnispeak r2 from the verified package cache. Solaris `pkgchk SSTomni` succeeded and the installed build stamp matched the r2 catalog entry.

## Package lookup and core Solaris 7 upgrades

On an emulated Solaris 7 SPARCstation 4, SPM 1.0.2 imported the signed
catalog over local HTTPS and directly from GitHub. Guest DNS timed out,
so the direct check used a host entry. The catalog contained one stunnel
download, version 5.82-1. With PRNGD 0.9.29-1 installed, the 145-file
catalog selected the correct package but the summary reported it missing.
The upgrade also failed when the preinstall script requested an absent
XPG4 shell.

GCC 15.3 built both SPM 1.0.3 packages. The bootstrap package installed on
the core guest with libsolcompat. The full package upgraded from 1.0.2,
preserved repos.conf byte for byte and left one running agent and one
link each for startup and shutdown. Both clients recognized installed
PRNGD by its SVR4 code or catalog name. The full CLI reported the SHA-256
digest and the working stunnel URL. All 44 host tests passed.
