# Sunstorm Package Manager

SPM installs and manages SVR4 packages on Solaris 7 (SunOS 5.7) for SPARC.
It verifies the signed Sunstorm catalog and package SHA-256 digests, resolves
dependencies by package code, and uses Solaris package tools to install and
remove software.

## Install on Solaris 7

Download these files on a machine with HTTPS access and transfer them to one
directory on your Solaris system. The table lists the packages in install order.

| Package | Download |
| --- | --- |
| libsolcompat | [SSTlsolc-1.0.1.sst-sunos5.7-sparc.pkg](https://github.com/Sunstorm-Project/libsolcompat/releases/download/sunstorm-1.0.1/SSTlsolc-1.0.1.sst-sunos5.7-sparc.pkg) |
| zlib | [SSTzlib-1.3.2.sst-sunos5.7-sparc.pkg](https://github.com/Sunstorm-Project/zlib/releases/download/sunstorm-1.3.2/SSTzlib-1.3.2.sst-sunos5.7-sparc.pkg) |
| CA certificates | [SSTca-2026.11.05.sst-sunos5.7-sparc.pkg](https://github.com/Sunstorm-Project/curl/releases/download/sunstorm-ca-2026.11.05/SSTca-2026.11.05.sst-sunos5.7-sparc.pkg) |
| prngd | [SSTprngd-0.9.29-1.sst-sunos5.7-sparc.pkg](https://github.com/Sunstorm-Project/prngd/releases/download/sunstorm-0.9.29-1/SSTprngd-0.9.29-1.sst-sunos5.7-sparc.pkg) |
| OpenSSL | [SSTossl-3.5.9.sst-sunos5.7-sparc.pkg](https://github.com/Sunstorm-Project/openssl/releases/download/sunstorm-3.5.9/SSTossl-3.5.9.sst-sunos5.7-sparc.pkg) |
| SPM | [SSTspm-1.0.3.sst-sunos5.7-sparc.pkg.Z](https://github.com/Sunstorm-Project/spm/releases/download/v1.0.3/SSTspm-1.0.3.sst-sunos5.7-sparc.pkg.Z) |

From that directory, run these commands as root:

```sh
pkgadd -d "./SSTlsolc-1.0.1.sst-sunos5.7-sparc.pkg" SSTlsolc
pkgadd -d "./SSTzlib-1.3.2.sst-sunos5.7-sparc.pkg" SSTzlib
pkgadd -d "./SSTca-2026.11.05.sst-sunos5.7-sparc.pkg" SSTca
pkgadd -d "./SSTprngd-0.9.29-1.sst-sunos5.7-sparc.pkg" SSTprngd
pkgadd -d "./SSTossl-3.5.9.sst-sunos5.7-sparc.pkg" SSTossl
/etc/init.d/sst_prngd start
uncompress SSTspm-1.0.3.sst-sunos5.7-sparc.pkg.Z
pkgadd -d "./SSTspm-1.0.3.sst-sunos5.7-sparc.pkg" SSTspm
```

Set up your shell and refresh the catalog:

```sh
PATH=/opt/sst/bin:$PATH
export PATH
spm update
spm search bash
```

SPM uses DNS and HTTPS to refresh the catalog and download packages. Install,
upgrade, and remove packages as root.

### Bootstrap CLI

For a minimal CLI installation, install `SSTlsolc` from the table, then install
[SSTspmbs-1.0.3.sst-sunos5.7-sparc.pkg.Z](https://github.com/Sunstorm-Project/spm/releases/download/v1.0.3/SSTspmbs-1.0.3.sst-sunos5.7-sparc.pkg.Z).

```sh
uncompress SSTspmbs-1.0.3.sst-sunos5.7-sparc.pkg.Z
pkgadd -d "./SSTspmbs-1.0.3.sst-sunos5.7-sparc.pkg" SSTspmbs
/opt/sst/bin/spm-bootstrap --version
```

Install the OpenSSL runtime and its dependencies from the table for catalog
refreshes and package downloads. Use `SSTspm` for the standard CLI, Motif
interface, and background agent.

## Manage packages

| Command | Action |
| --- | --- |
| `spm update` | Refresh the package index |
| `spm search bash` | Search by name, description, or package code |
| `spm info bash` | Show package details |
| `spm deps bash` | Show package dependencies |
| `spm install bash` | Install Bash and its dependencies |
| `spm upgrade bash` | Upgrade Bash |
| `spm upgrade` | Upgrade installed packages |
| `spm rollback bash` | Restore a cached previous version of Bash |
| `spm remove bash` | Remove Bash |
| `spm list` | List available packages |
| `spm list --installed` | List installed packages |
| `spm repo list` | List configured repositories |
| `spm cache clean` | Clear downloaded package files |

Run `spm-gui` from a CDE session to browse and manage packages in Motif.
The background agent periodically checks for updates and writes its status to
`/opt/sst/var/update.status`. Run `spm-agent -s` to check the agent status.

## Configure SPM

SPM reads `/opt/sst/etc/repos.conf`. The standard package installs a configuration
for the signed Sunstorm catalog and preserves your settings across upgrades.

```ini
[ssl]
ca_bundle = /opt/sst/etc/ssl/cert.pem

[agent]
interval = 21600
notify = yes

[repo:sunstorm]
type = catalog
name = Sunstorm Distribution
url = https://raw.githubusercontent.com/Sunstorm-Project/spm/catalog/catalog.json
enabled = yes
```

SPM loads OpenSSL 3 from `/opt/sst/lib`. Set `ca_bundle` to the path of your CA
certificate bundle. The agent checks for updates every six hours by default.
Use `/etc/init.d/spm-agent reload` to reload its configuration.

## Build from source

On Solaris 7 SPARC with GCC and libsolcompat installed, build the CLI with:

```sh
make CC=/opt/sst/bin/gcc cli
```

Use the `gui` target with the Solaris Motif and X11 headers and libraries, or the
`agent` target for the background service. The `all` target builds all three.

The Sunstorm packaging build uses the
[SPARC cross-build recipes](recipes/) for the standard package and bootstrap CLI.

## License

MIT
