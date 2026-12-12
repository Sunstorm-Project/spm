"""Exercise CLI metadata lookup against SVR4 names and package codes."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InfoTests(unittest.TestCase):
    def test_info_by_alias_and_code(self):
        cli = (ROOT / "spm.c").read_text()
        db = (ROOT / "pkgdb.c").read_text()
        code = r"""
#include "pkgdb.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
static pkgdb_t data, *g_db = &data;
""" + db[db.index("static int ver_cmp("):db.index("/* ==", db.index("int pkgdb_find_by_code("))] + (
            db[db.index("int pkgdb_avail_is_installed("):db.index("int pkgdb_any_version_installed(")]
        ) + cli[cli.index("static int cmd_info("):cli.index("/* ==", cli.index("static int cmd_info("))] + r"""
int main(int argc, char **argv) {
    avail_pkg_t av[1] = {0};
    installed_pkg_t ip[2] = {0};
    data.available = av; data.avail_count = 1;
    data.installed = ip; data.inst_count = atoi(argv[2]);
    strcpy(av[0].name, "prngd"); strcpy(av[0].pkg_code, "SSTprngd");
    strcpy(av[0].version, "0.9.29-1"); strcpy(av[0].md5, "sha256:abc");
    strcpy(ip[0].name, "prngd"); strcpy(ip[0].pkg_code, "TGCprngd");
    strcpy(ip[0].version, "other");
    strcpy(ip[1].name, "prngd - entropy daemon"); strcpy(ip[1].pkg_code, "SSTprngd");
    strcpy(ip[1].version, "native");
    return cmd_info(argv[1]);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            source, binary = Path(tmp) / "info.c", Path(tmp) / "info"
            source.write_text(code)
            subprocess.run(["cc", "-I" + str(ROOT), str(source), "-o", str(binary)], check=True)
            for name in ("prngd", "SSTprngd"):
                with self.subTest(name=name):
                    output = subprocess.check_output([binary, name, "2"], text=True)
                    self.assertIn("Version:      native", output)
                    self.assertIn("Version:      0.9.29-1\n", output)
                    self.assertIn("SHA-256:      abc", output)
                    self.assertNotIn("other", output)
                    output = subprocess.check_output([binary, name, "1"], text=True)
                    self.assertIn("Status:       not installed", output)
