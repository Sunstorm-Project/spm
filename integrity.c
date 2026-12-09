/* Streaming digests through runtime-loaded OpenSSL, like http.c. */
#include "integrity.h"
#include <ctype.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <dlfcn.h>
#include <sys/stat.h>

typedef struct evp_md_ctx_st EVP_MD_CTX;
typedef struct evp_md_st EVP_MD;

int spm_safe_component(const char *name)
{
    const unsigned char *p = (const unsigned char *)name;
    if (!p || !*p || !isalnum(*p)) return 0;
    for (; *p; p++) {
        if (!((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
              (*p >= '0' && *p <= '9') || strchr("._+-", *p))) return 0;
    }
    return 1;
}

int spm_verify_file(const char *path, const char *expected, int require_sha256)
{
    void *library = NULL;
    EVP_MD_CTX *ctx = NULL;
    EVP_MD_CTX *(*ctx_new)(void);
    void (*ctx_free)(EVP_MD_CTX *);
    const EVP_MD *(*method)(void);
    int (*init)(EVP_MD_CTX *, const EVP_MD *, void *);
    int (*update)(EVP_MD_CTX *, const void *, size_t);
    int (*finish)(EVP_MD_CTX *, unsigned char *, unsigned int *);
    unsigned char buffer[16384], digest[64];
    unsigned int digest_length = 0;
    size_t length, n, i;
    FILE *stream = NULL;
    char hex[129];
    const char *algorithm;
    int result = -1;
    int tagged_sha256 = 0, tagged_md5 = 0;
    if (!expected || !*expected) goto done;
    if (strncmp(expected, "sha256:", 7) == 0) { expected += 7; tagged_sha256 = 1; }
    else if (strncmp(expected, "md5:", 4) == 0) {
        if (require_sha256) goto done;
        expected += 4; tagged_md5 = 1;
    }
    length = strlen(expected);
    if ((tagged_sha256 && length != 64) || (tagged_md5 && length != 32)) goto done;
    if (length == 64) algorithm = "EVP_sha256";
    else if (length == 32 && !require_sha256) algorithm = "EVP_md5";
    else goto done;
    for (i = 0; i < length; i++)
        if (!isxdigit((unsigned char)expected[i])) goto done;

#ifdef SPM_TEST_CRYPTO_LIBRARY
    library = dlopen(SPM_TEST_CRYPTO_LIBRARY, RTLD_NOW | RTLD_LOCAL);
#else
    library = dlopen("/opt/sst/lib/libcrypto.so.3", RTLD_NOW | RTLD_LOCAL);
#endif
    if (!library) goto done;
    ctx_new = (EVP_MD_CTX *(*)(void))dlsym(library, "EVP_MD_CTX_new");
    ctx_free = (void (*)(EVP_MD_CTX *))dlsym(library, "EVP_MD_CTX_free");
    if (!ctx_new) ctx_new = (EVP_MD_CTX *(*)(void))dlsym(library, "EVP_MD_CTX_create");
    if (!ctx_free) ctx_free = (void (*)(EVP_MD_CTX *))dlsym(library, "EVP_MD_CTX_destroy");
    method = (const EVP_MD *(*)(void))dlsym(library, algorithm);
    init = (int (*)(EVP_MD_CTX *, const EVP_MD *, void *))dlsym(library, "EVP_DigestInit_ex");
    update = (int (*)(EVP_MD_CTX *, const void *, size_t))dlsym(library, "EVP_DigestUpdate");
    finish = (int (*)(EVP_MD_CTX *, unsigned char *, unsigned int *))dlsym(library, "EVP_DigestFinal_ex");
    if (!ctx_new || !ctx_free || !method || !init || !update || !finish) goto done;
    ctx = ctx_new();
    if (!ctx || init(ctx, method(), NULL) != 1) goto done;
    stream = spm_open_regular(path);
    if (!stream) goto done;
    while ((n = fread(buffer, 1, sizeof(buffer), stream)) > 0)
        if (update(ctx, buffer, n) != 1) goto done;
    if (ftell(stream) <= 0 || ferror(stream) || finish(ctx, digest, &digest_length) != 1 ||
        digest_length * 2 != length) goto done;
    for (i = 0; i < digest_length; i++) sprintf(hex + i * 2, "%02x", digest[i]);
    hex[length] = '\0';
    result = 0;
    for (i = 0; i < length; i++)
        if (hex[i] != tolower((unsigned char)expected[i])) result = -1;
done:
    if (stream) fclose(stream);
    if (ctx) ctx_free(ctx);
    if (library) dlclose(library);
    if (result) fprintf(stderr, "spm: package checksum missing, unsupported, or mismatched: %s\n", path);
    return result;
}

/* Solaris 7 lacks O_NOFOLLOW. Compare the opened object with the directory
 * entry before reading, and keep the same descriptor for the read. */
FILE *spm_open_regular(const char *path)
{
    struct stat opened, entry;
    FILE *file;
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd < 0) return NULL;
    if (fstat(fd, &opened) != 0 || !S_ISREG(opened.st_mode) ||
        lstat(path, &entry) != 0 || !S_ISREG(entry.st_mode) ||
        opened.st_dev != entry.st_dev || opened.st_ino != entry.st_ino) {
        close(fd);
        return NULL;
    }
    file = fdopen(fd, "rb");
    if (!file) close(fd);
    return file;
}

static int decode_hex(const char *src, unsigned char *out, size_t length)
{
    static const char digits[] = "0123456789abcdef";
    size_t i;
    for (i = 0; i < length; i++) {
        const char *hi = strchr(digits, src[2*i]);
        const char *lo = strchr(digits, src[2*i+1]);
        if (!hi || !lo || !*hi || !*lo) return -1;
        out[i] = (unsigned char)(((hi - digits) << 4) | (lo - digits));
    }
    return 0;
}

int spm_verify_catalog(char *body, size_t length)
{
    static const char public_hex[] =
#include "catalog-key.inc"
        ;
    static const char prefix[] = "{\"signature\":\"";
    const size_t offset = sizeof(prefix) - 1;
    unsigned char pub[32], signature[64];
    char saved[128];
    void *library, *key = NULL;
    EVP_MD_CTX *ctx = NULL;
    void *(*new_key)(void *, const char *, const char *, const unsigned char *, size_t);
    void (*free_key)(void *);
    EVP_MD_CTX *(*new_ctx)(void);
    void (*free_ctx)(EVP_MD_CTX *);
    int (*init)(EVP_MD_CTX *, void **, const EVP_MD *, void *, void *);
    int (*verify)(EVP_MD_CTX *, const unsigned char *, size_t, const unsigned char *, size_t);
    int result = -1;

    if (!body || length < offset + sizeof(saved) + 3 || memchr(body, 0, length) ||
        memcmp(body, prefix, offset) || memcmp(body + offset + sizeof(saved), "\",\n", 3) ||
        sizeof(public_hex) != 65 || decode_hex(public_hex, pub, sizeof(pub)) ||
        decode_hex(body + offset, signature, sizeof(signature))) return -1;
#ifdef SPM_TEST_CRYPTO_LIBRARY
    library = dlopen(SPM_TEST_CRYPTO_LIBRARY, RTLD_NOW | RTLD_LOCAL);
#else
    library = dlopen("/opt/sst/lib/libcrypto.so.3", RTLD_NOW | RTLD_LOCAL);
#endif
    if (!library) return -1;
    new_key = dlsym(library, "EVP_PKEY_new_raw_public_key_ex");
    free_key = dlsym(library, "EVP_PKEY_free");
    new_ctx = dlsym(library, "EVP_MD_CTX_new");
    free_ctx = dlsym(library, "EVP_MD_CTX_free");
    init = dlsym(library, "EVP_DigestVerifyInit");
    verify = dlsym(library, "EVP_DigestVerify");
    if (!new_key || !free_key || !new_ctx || !free_ctx || !init || !verify) goto done;
    key = new_key(NULL, "ED25519", NULL, pub, sizeof(pub));
    ctx = new_ctx();
    if (!ctx || !key || init(ctx, NULL, NULL, NULL, key) != 1) goto done;
    memcpy(saved, body + offset, sizeof(saved));
    memset(body + offset, '0', sizeof(saved));
    if (verify(ctx, signature, sizeof(signature), (unsigned char *)body, length) == 1)
        result = 0;
    memcpy(body + offset, saved, sizeof(saved));
done:
    if (ctx) free_ctx(ctx);
    if (key) free_key(key);
    dlclose(library);
    return result;
}
