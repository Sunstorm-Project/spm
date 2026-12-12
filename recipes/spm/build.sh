PKG_CODE="SSTspm"
VERSION="1.0.3"
# spm source lives at libs/spm (git submodule of this repo) and is
# bind-mounted into the cross-compile container at /opt/spm-src by
# scripts/cross-compile-package.sh.  The submodule pin in the outer
# commit uniquely identifies the spm source state consumed by this
# build — resolve-dag.py's pkg fingerprint folds in the outer commit
# (via compute_package_self_hash on packages/spm/) and the submodule
# gitlink SHA participates in that fingerprint transitively through
# the shared infrastructure hash that covers libs/spm/.gitmodules.
SPM_SRC_DEFAULT="/opt/spm-src"
SHA256=""  # source is a git submodule pin, not a tarball sha256

build_spm() {
    banner "Building: spm ${VERSION} (Sunstorm Package Manager)"

    local spm_source_dir="${SPM_SRC:-${SPM_SRC_DEFAULT}}"
    if [ ! -f "${spm_source_dir}/spm.c" ]; then
        log "  WARNING: spm source not found at ${spm_source_dir} — skipping"
        log "  Initialise the submodule with: git submodule update --init libs/spm"
        return 0
    fi

    local dest="${STAGING}/spm"
    rm -rf "$dest"

    local spm_work_dir="${WORK}/spm-build"
    rm -rf "${spm_work_dir}"
    cp -a "${spm_source_dir}" "${spm_work_dir}"
    cd "${spm_work_dir}"

    # spm uses a hand-written Makefile; invoke cross-compiler directly.
    # spm loads OpenSSL at runtime via dlopen — only needs headers at compile time.
    # SPM uses native Solaris sockets with no emulated creation flags.
    local spm_cflags="${COMMON_CFLAGS} ${COMMON_CPPFLAGS} -Wall -D_REENTRANT -DSOLCOMPAT_NATIVE_SOCKET"
    local spm_ldflags="${COMMON_LDFLAGS} ${COMMON_LIBS}"

    log "  Building the SPM CLI, GUI and agent..."
    logged_make "${LOGS}/spm-make.log" \
        CC="${CC}" \
        CFLAGS="${spm_cflags}" \
        LDFLAGS="${spm_ldflags}" \
        SSTDIR="${PREFIX}" \
        MOTIF_CFLAGS="-I${SYSROOT}/usr/dt/include -I${SYSROOT}/usr/openwin/include" \
        MOTIF_LDFLAGS="-L${SYSROOT}/usr/dt/lib -Wl,-R,/usr/dt/lib -L${SYSROOT}/usr/openwin/lib -Wl,-R,/usr/openwin/lib" \
        all

    # Install manually (Makefile targets are Solaris-native paths)
    mkdir -p "${dest}${PREFIX}/bin" \
             "${dest}${PREFIX}/share/man/man1" \
             "${dest}${PREFIX}/etc"

    cp spm spm-gui spm-agent "${dest}${PREFIX}/bin/"
    mkdir -p "${dest}/etc/init.d" "${dest}/etc/rc2.d" "${dest}/etc/rc0.d"
    install -m 755 spm-agent.init "${dest}/etc/init.d/spm-agent"
    ln -s ../init.d/spm-agent "${dest}/etc/rc2.d/S90spm-agent"
    ln -s ../init.d/spm-agent "${dest}/etc/rc0.d/K10spm-agent"
    [ -f spm.1 ]  && cp spm.1  "${dest}${PREFIX}/share/man/man1/"
    [ -f spm.1m ] && cp spm.1m "${dest}${PREFIX}/share/man/man1/"
    # CDE discovers actions, icons and application launchers in these system paths.
    local appconfig="${dest}/usr/dt/appconfig"
    mkdir -p "${appconfig}/types/C" "${appconfig}/icons/C" \
             "${appconfig}/appmanager/C/System_Admin" "${dest}${PREFIX}/share/dt"
    cp dt/types/spm.dt "${appconfig}/types/C/"
    cp dt/icons/Spm.* "${appconfig}/icons/C/"
    cp dt/types/spm.dt dt/icons/Spm.* "${dest}${PREFIX}/share/dt/"
    printf '%s\n' '#!/bin/sh' 'exec /usr/dt/bin/dtaction SpmGui' > "${appconfig}/appmanager/C/System_Admin/SpmGui"
    chmod 755 "${appconfig}/appmanager/C/System_Admin/SpmGui"
    cp repos.conf.example "${dest}${PREFIX}/etc/repos.conf.example"

    pkg_staging "${PKG_CODE}" "${VERSION}" "${dest}" "${PACKAGES_DIR}/spm"
}
