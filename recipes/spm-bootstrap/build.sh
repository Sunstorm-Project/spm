PKG_CODE="SSTspmbs"
VERSION="1.0.2"
# spm source comes from the spm GitHub repo, mounted at /opt/spm-src
# in the cross-compile container.
SPM_SRC_DEFAULT="/opt/spm-src"
SHA256=""  # Source is a live repo

# spm-bootstrap is a CLI-only build of spm with no openssl dlopen calls
# at startup.  It's installable on the bare Solaris snapshot via Solaris
# native pkgadd (compression=lzw enforced via traits).
#
# Why a separate package: the regular SSTspm depends on SSTossl (level 2+)
# for HTTPS via dlopen.  Bootstrap can't wait that long — users need a
# package manager available right after the bare snapshot is in place.

build_spm_bootstrap() {
    banner "Building: spm-bootstrap ${VERSION} (CLI-only)"

    local spm_source_dir="${SPM_SRC:-${SPM_SRC_DEFAULT}}"
    if [ ! -f "${spm_source_dir}/spm.c" ]; then
        log "  WARNING: spm source not found at ${spm_source_dir} — skipping"
        log "  Mount the spm repo via docker-compose or set SPM_SRC="
        return 0
    fi

    local dest="${STAGING}/spm-bootstrap"
    rm -rf "$dest"

    local spm_work_dir="${WORK}/spm-bootstrap-build"
    rm -rf "${spm_work_dir}"
    cp -a "${spm_source_dir}" "${spm_work_dir}"
    cd "${spm_work_dir}"

    # SPM uses native Solaris sockets with no emulated creation flags.
    local spm_cflags="${COMMON_CFLAGS} ${COMMON_CPPFLAGS} -Wall -D_REENTRANT -DSOLCOMPAT_NATIVE_SOCKET"
    local spm_ldflags="${COMMON_LDFLAGS} ${COMMON_LIBS}"

    log "  Building spm CLI (no GUI, no agent)..."
    logged_make "${LOGS}/spm-bootstrap-make.log" \
        CC="${CC}" \
        CFLAGS="${spm_cflags}" \
        LDFLAGS="${spm_ldflags}" \
        SSTDIR="${PREFIX}" \
        cli

    # Install ONLY the CLI binary, renamed to spm-bootstrap to avoid
    # colliding with the full SSTspm package.
    mkdir -p "${dest}${PREFIX}/bin" \
             "${dest}${PREFIX}/share/man/man1"

    cp spm "${dest}${PREFIX}/bin/spm-bootstrap"
    [ -f spm.1 ] && cp spm.1 "${dest}${PREFIX}/share/man/man1/spm-bootstrap.1"

    pkg_staging "${PKG_CODE}" "${VERSION}" "${dest}" "${PACKAGES_DIR}/spm-bootstrap"
}
