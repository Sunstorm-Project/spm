"""Refresh the Sunstorm SPM catalog from published owner release assets."""
import base64
import argparse
import hashlib
import json
import os
from pathlib import Path
from catalog_signature import ROOT, sign, verify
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


KEY = ROOT / "catalog-key.inc"
# Last verified unsigned catalog. Only the publisher accepts this exact migration input.
UNSIGNED_BASELINE = "46a7ca7e1ddb46c61336f06ba3d233db6f46220d65f226c9b56376af6d4e0096"


def retire_midi_source(repositories):
    """Remove the old owner only when sparchw carries every identical package."""
    source = repositories.get("sparcmidi", [])
    if not source:
        return False
    def identity(asset):
        return {key: value for key, value in asset.items() if key != "browser_download_url"}
    replacements = [identity(asset) for release in repositories.get("sparchw", [])
                    for asset in release["assets"]]
    if not all(identity(asset) in replacements for release in source for asset in release["assets"]):
        return False
    del repositories["sparcmidi"]
    return True


def prune_withdrawn_builds(releases, published):
    """Keep each package available even if a release listing is incomplete."""
    assets = [asset for release in releases for asset in release["assets"]]
    available = {a["package_code"] for a in assets if a["browser_download_url"] in published}
    withdrawn = set()
    for asset in assets:
        url = asset["browser_download_url"]
        if url in published or asset["package_code"] not in available:
            continue
        # Check the public GitHub link itself. A redirect to storage is a live link.
        status = subprocess.check_output([
            "curl", "-qsS", "--proto", "=https", "--head", "--max-time", "30",
            "--output", os.devnull, "--write-out", "%{http_code}", url
        ])
        if status in (b"404", b"410"):
            withdrawn.add(url)
        elif not status.startswith((b"2", b"3")):
            raise ValueError(f"Could not confirm withdrawal of {url}: HTTP {status.decode()}")
    if not withdrawn:
        return False
    for release in releases:
        release["assets"] = [a for a in release["assets"] if a["browser_download_url"] not in withdrawn]
    releases[:] = [release for release in releases if release["assets"]]
    return True


def refresh(check_only, pending):
    record = json.loads(subprocess.check_output(["gh", "api", CONTENT + "?ref=catalog"]))
    original = base64.b64decode(record["content"])
    bootstrap = hashlib.sha256(original).hexdigest() == UNSIGNED_BASELINE
    if not bootstrap:
        verify(original, KEY)
    catalog = json.loads(original)
    catalog.pop("signature", None)
    repositories = catalog["repositories"]
    old = {a["browser_download_url"]: a for releases in repositories.values()
           for release in releases for a in release["assets"]}
    changed = bootstrap
    for repo in pages(f"orgs/{OWNER}/repos?type=public&per_page=100"):
        name = repo["name"]
        if repo["archived"] or name.lower() in {"sunstorm", "sparcmidi"}:
            continue
        endpoint = f"repos/{OWNER}/{name}/releases"
        published = set()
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
                published.add(url)
                existing = old.get(url)
                if existing is not None:
                    if digest and digest != existing["digest"]:
                        raise ValueError(f"Published digest changed for {url}")
                    if existing.get("pstamp"):
                        continue
                # Upstream forks may also publish installers for other systems.
                if existing is None and not (filename.endswith((".sst-sunos5.7-sparc.pkg", ".sst-sunos5.7-sparc.pkg.gz", ".sst-sunos5.7-sparc.pkg.Z"))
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
                if stamp and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,62}", stamp):
                    raise ValueError(f"Unsupported SVR4 build stamp for {url}")
                if existing is not None:
                    if code != existing["package_code"]:
                        raise ValueError(f"Package code mismatch for {url}")
                    if stamp:
                        existing["pstamp"] = stamp
                        changed = True
                    elif "pstamp" in existing:
                        del existing["pstamp"]
                        changed = True
                    continue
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
        changed = prune_withdrawn_builds(repositories.get(name, []), published) or changed
    changed = retire_midi_source(repositories) or changed
    if check_only:
        print("Catalog refresh has pending updates" if changed else "Catalog is current")
        return
    if changed:
        pending.write_text(json.dumps(dict(sha=record["sha"], catalog=catalog)))
    print("Catalog refresh prepared" if changed else "Catalog is current")


def publish(pending):
    private_key = os.environ.pop("CATALOG_SIGNING_KEY").encode()
    if not pending.exists():
        return
    candidate = json.loads(pending.read_text())
    data = sign(candidate["catalog"], private_key, KEY)
    update = dict(branch="catalog", sha=candidate["sha"], message="Publish signed Solaris package catalog",
                  content=base64.b64encode(data).decode())
    subprocess.run(["gh", "api", "--method", "PUT", CONTENT, "--input", "-"],
                   input=json.dumps(update).encode(), stdout=subprocess.DEVNULL, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", type=Path)
    mode.add_argument("--publish", type=Path)
    args = parser.parse_args()
    if args.publish:
        publish(args.publish)
    elif args.prepare or args.check:
        refresh(args.check, args.prepare)
    else:
        parser.error("specify --check, --prepare or --publish")
