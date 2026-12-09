"""Refresh the Sunstorm SPM catalog from published owner release assets."""
import base64
import argparse
import hashlib
import json
import re
import subprocess

OWNER = "Sunstorm-Project"
CONTENT = f"repos/{OWNER}/spm/contents/catalog.json"


def pages(endpoint):
    output = subprocess.check_output(["gh", "api", "--paginate", "--slurp", endpoint])
    return [item for page in json.loads(output) for item in page]


def sv_metadata(data):
    header, marker, _ = data.partition(b'# end of header\n')
    if not marker or not header.startswith(b'# PaCkAgE DaTaStReAm\n'):
        raise ValueError('invalid SVR4 header')
    lines = header.splitlines()
    if len(lines) != 2:
        raise ValueError('expected single-package stream')
    code, parts, _ = lines[1].split()
    offset = (len(header) + len(marker) + 511) & ~511
    deps = []
    info = {}
    for _ in range(int(parts) + 1):
        while True:
            start = offset
            magic = data[start:start + 6]
            if magic in (b'070701', b'070702'):
                size = int(data[start + 54:start + 62], 16)
                namesize = int(data[start + 94:start + 102], 16)
                name_at = start + 110
                body_at = (name_at + namesize + 3) & ~3
                offset = (body_at + size + 3) & ~3
            elif magic == b'070707':
                namesize = int(data[start + 59:start + 65], 8)
                size = int(data[start + 65:start + 76], 8)
                name_at = start + 76
                body_at = name_at + namesize
                offset = body_at + size
            else:
                raise ValueError(f'invalid cpio magic at {start}')
            name = data[name_at:name_at + namesize - 1]
            if name == b'TRAILER!!!':
                offset = (offset + 511) & ~511
                break
            if name == code + b'/pkginfo':
                for line in data[body_at:body_at + size].splitlines():
                    key, _, value = line.partition(b'=')
                    if key in (b'PKG', b'ARCH', b'PSTAMP'):
                        info[key] = value.strip().strip(b'"')
            if name.rsplit(b'/', 2)[-2:] == [b'install', b'depend']:
                deps.extend(line.split()[1].decode('ascii')
                            for line in data[body_at:body_at + size].splitlines()
                            if line.split()[:1] == [b'P'])
    if info.get(b'PKG') != code or info.get(b'ARCH') != b'sparc':
        raise ValueError('expected matching SPARC package metadata')
    return code.decode('ascii'), sorted(set(deps)), info.get(b'PSTAMP', b'').decode('ascii')


def refresh(check_only):
    record = json.loads(subprocess.check_output(["gh", "api", CONTENT + "?ref=catalog"]))
    catalog = json.loads(base64.b64decode(record["content"]))
    repositories = catalog["repositories"]
    old = {a["browser_download_url"]: a for releases in repositories.values()
           for release in releases for a in release["assets"]}
    changed = False
    for repo in pages(f"orgs/{OWNER}/repos?type=public&per_page=100"):
        name = repo["name"]
        if repo["archived"] or name.lower() == "sunstorm":
            continue
        endpoint = f"repos/{OWNER}/{name}/releases"
        for release in pages(endpoint + "?per_page=100"):
            if release["draft"]:
                continue
            tag = release["tag_name"]
            assets = release["assets"]
            if len(assets) >= 30:
                assets = pages(endpoint + f'/{release["id"]}/assets?per_page=100')
            for asset in assets:
                filename = asset["name"]
                if not re.fullmatch(r"[A-Za-z0-9_.+-]+\.pkg(?:\.gz|\.Z)?", filename):
                    continue
                url, digest = asset["browser_download_url"], asset.get("digest")
                if url in old:
                    if digest and digest != old[url]["digest"]:
                        raise ValueError(f"Published digest changed for {url}")
                    continue
                # Upstream forks may also publish installers for other systems.
                if not (filename.endswith((".sst-sunos5.7-sparc.pkg", ".sst-sunos5.7-sparc.pkg.gz", ".sst-sunos5.7-sparc.pkg.Z"))
                        or name.lower() in {"sparchw", "pizzafool", "sparccord", "mushclient"}
                        and any(a["package_code"] in filename or filename.startswith(a["name"].split("-")[0] + "-")
                                for r in repositories.get(name, []) for a in r["assets"])):
                    continue
                prefix = f"https://github.com/{OWNER}/{name}/releases/download/"
                if not url.startswith(prefix) or not re.fullmatch("sha256:[0-9a-f]{64}", digest or ""):
                    raise ValueError(f"Invalid release identity for {url}")
                data = subprocess.check_output(["curl", "-qfsSL", "--proto", "=https",
                                                "--proto-redir", "=https", "--retry", "2", url])
                if len(data) != asset["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"Asset verification failed for {url}")
                if filename.endswith((".gz", ".Z")):
                    data = subprocess.check_output(["gzip", "-dc"], input=data)
                code, deps, stamp = sv_metadata(data)
                item = dict(name=filename, size=asset["size"], browser_download_url=url,
                            digest=digest, package_code=code, dependencies=deps)
                if stamp:
                    item["pstamp"] = stamp
                releases = repositories.setdefault(name, [])
                entry = next((r for r in releases if r["tag_name"] == tag), None)
                if entry is None:
                    entry = dict(tag_name=tag, prerelease=release["prerelease"], assets=[])
                    releases.append(entry)
                entry["assets"].append(item)
                changed = True
    if check_only and changed:
        print("Catalog refresh has pending updates")
        return
    if changed:
        data = (json.dumps(catalog, indent=2) + "\n").encode()
        update = dict(branch="catalog", sha=record["sha"], message="Refresh Solaris package catalog",
                      content=base64.b64encode(data).decode())
        subprocess.run(["gh", "api", "--method", "PUT", CONTENT, "--input", "-"],
                       input=json.dumps(update).encode(), stdout=subprocess.DEVNULL, check=True)
    print("Catalog updated" if changed else "Catalog is current")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    refresh(parser.parse_args().check)
