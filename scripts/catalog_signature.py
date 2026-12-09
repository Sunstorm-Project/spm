"""Ed25519 catalog signature over the exact JSON bytes with a zeroed signature field."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HEADER = b'{"signature":"'
SIGNATURE = re.compile(rb'^\{"signature":"([0-9a-f]{128})",\n')


def verify(document, public_key):
    match = SIGNATURE.match(document)
    if not match:
        raise ValueError("Missing or malformed catalog signature")
    key = bytes.fromhex(json.loads(public_key.read_text()))
    if len(key) != 32:
        raise ValueError("Invalid Ed25519 public key")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "key.der").write_bytes(bytes.fromhex("302a300506032b6570032100") + key)
        (root / "signature").write_bytes(bytes.fromhex(match[1].decode()))
        (root / "message").write_bytes(document[:match.start(1)] + b'0' * 128 + document[match.end(1):])
        subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-keyform", "DER",
                        "-inkey", str(root / "key.der"), "-rawin", "-in", str(root / "message"),
                        "-sigfile", str(root / "signature")], check=True, stdout=subprocess.DEVNULL)


def sign(catalog, private_key, public_key):
    if "signature" in catalog:
        raise ValueError("Expected unsigned catalog object")
    content = json.dumps(catalog, indent=2).encode() + b'\n'
    message = HEADER + b'0' * 128 + b'",\n' + content[1:]
    with tempfile.NamedTemporaryFile() as f:
        f.write(message)
        f.flush()
        signature = subprocess.check_output(["openssl", "pkeyutl", "-sign", "-inkey", "/dev/stdin",
                                             "-rawin", "-in", f.name], input=private_key)
    document = HEADER + signature.hex().encode() + message[len(HEADER) + 128:]
    verify(document, public_key)
    return document
