"""Cross-check publisher and client with an ephemeral signing key."""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from catalog_signature import sign, verify


class CatalogSignatureTests(unittest.TestCase):
    def test_signed_bytes_and_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key = subprocess.check_output(["openssl", "genpkey", "-algorithm", "ED25519"])
            der = subprocess.check_output(["openssl", "pkey", "-pubout", "-outform", "DER"], input=key)
            pub = root / "catalog-key.inc"
            pub.write_text(json.dumps(der[-32:].hex()))
            catalog = {"schema": 1, "owner": "Sunstorm-Project", "repositories": {}}
            document = sign(catalog, key, pub)
            self.assertEqual(json.loads(document)["repositories"], {})
            for name in ("integrity.c", "integrity.h"):
                shutil.copy(ROOT / name, root)
            lib = root / "verify.so"
            subprocess.run(["cc", "-shared", "-fPIC", "-o", str(lib),
                            '-DSPM_TEST_CRYPTO_LIBRARY="' + os.environ["SPM_TEST_CRYPTO_LIBRARY"] + '"',
                            str(root / "integrity.c"), "-ldl"], check=True)
            check = ctypes.CDLL(str(lib)).spm_verify_catalog
            check.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            for data, valid in [(document, True), (document.replace(b"Project", b"project"), False),
                                (document + b" ", False), (document + b"\0", False),
                                (document[1:], False), (json.dumps(catalog).encode(), False)]:
                buf = ctypes.create_string_buffer(data)
                self.assertEqual(check(buf, len(data)) == 0, valid)
                self.assertEqual(buf.raw[:-1], data)
            with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                verify(document, ROOT / "catalog-key.inc")
