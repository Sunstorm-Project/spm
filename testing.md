# Testing

## GNU Chess on Solaris 7 SPARC

In a fresh Solaris package database with an empty SPM index and download cache, run:

```sh
spm update
spm install SSTgchss
```

A guest-local HTTPS fixture served the public catalog and original release bytes. The test root trusted the fixture CA and resolved the catalog and package hostnames to loopback. The normal client imported 134 entries, downloaded and verified all four package files, and installed SSTlsolc, SSTlgcc, SSTlstdc and SSTgchss in that order. The native database recorded GNU Chess VERSION 6.3.0 and PSTAMP linux1796805484. Direct GitHub access from this guest timed out during DNS resolution.

A separate upgrade check started with manually installed GNU Chess 6.3.0, PSTAMP linux1796804117. With the verified r2 datastream cached, `spm upgrade` installed r2 and a repeat invocation reported no available upgrades. Both checks used a native diagnostic CLI build.
