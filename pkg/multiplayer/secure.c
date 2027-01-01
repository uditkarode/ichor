// AWS-LC owns the TLS state machine, peer verification, keys and record layer.
// Blood owns sockets. All arguments are borrowed only for the duration of a call.
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <openssl/crypto.h>
#include <openssl/err.h>
#include <openssl/pem.h>
#include <openssl/ssl.h>
#include <openssl/x509v3.h>

typedef struct {
    SSL_CTX *ctx;
    STACK_OF(X509) *denied;
    X509 *pinned;
    char hostname[254];
} Context;

void ichor_net_context_free(Context *c) {
    if (c) {
        SSL_CTX_free(c->ctx);
        sk_X509_pop_free(c->denied, X509_free);
        X509_free(c->pinned);
        free(c);
    }
}

static Context *context(void) {
    ERR_clear_error();
    Context *c = calloc(1, sizeof(*c));
    if (c && (c->ctx = SSL_CTX_new(TLS_method())) &&
        SSL_CTX_set_min_proto_version(c->ctx, TLS1_3_VERSION) &&
        SSL_CTX_set_max_proto_version(c->ctx, TLS1_3_VERSION) &&
        SSL_CTX_set_num_tickets(c->ctx, 0)) {
        SSL_CTX_set_max_cert_list(c->ctx, 128 * 1024);
        SSL_CTX_set_verify_depth(c->ctx, 12);
        SSL_CTX_set_session_cache_mode(c->ctx, SSL_SESS_CACHE_OFF);
        return c;
    }
    ichor_net_context_free(c);
    return NULL;
}

// Do not allow an encrypted key to cause a password prompt on the host.
static int no_password(char *buf, int size, int rw, void *data) {
    (void)buf; (void)size; (void)rw; (void)data;
    return 0;
}

Context *ichor_net_server(const uint8_t *chain, size_t nc, const uint8_t *key, size_t nk) {
    if (!nc || !nk || nc > INT_MAX || nk > INT_MAX) return NULL;
    Context *c = context();
    if (!c) return NULL;
    BIO *pem = BIO_new_mem_buf(chain, (int)nc);
    BIO *secret = BIO_new_mem_buf(key, (int)nk);
    EVP_PKEY *pk = secret ? PEM_read_bio_PrivateKey(secret, NULL, no_password, NULL) : NULL;
    X509 *cert = pem ? PEM_read_bio_X509(pem, NULL, no_password, NULL) : NULL;
    int ok = pk && cert && X509_cmp_current_time(X509_get0_notBefore(cert)) < 0 &&
             X509_cmp_current_time(X509_get0_notAfter(cert)) > 0 &&
             SSL_CTX_use_certificate(c->ctx, cert) &&
             SSL_CTX_use_PrivateKey(c->ctx, pk) && SSL_CTX_check_private_key(c->ctx);
    X509_free(cert);
    while (ok && BIO_ctrl_pending(pem)) {
        ERR_clear_error();
        cert = PEM_read_bio_X509(pem, NULL, no_password, NULL);
        if (!cert) {
            ok = ERR_GET_REASON(ERR_peek_last_error()) == PEM_R_NO_START_LINE;
            break;
        }
        ok = SSL_CTX_add1_chain_cert(c->ctx, cert);
        X509_free(cert);
    }
    EVP_PKEY_free(pk);
    BIO_free(secret);
    BIO_free(pem);
    if (ok) return c;
    ichor_net_context_free(c);
    return NULL;
}

static int extension(X509 *cert, int nid, const char *text) {
    X509_EXTENSION *ext = X509V3_EXT_conf_nid(NULL, NULL, nid, text);
    int ok = ext && X509_add_ext(cert, ext, -1);
    X509_EXTENSION_free(ext);
    return ok;
}

// A player shares the exact public certificate. Only AWS-LC sees the key.
Context *ichor_net_invite(uint8_t *der, size_t cap, uint32_t *len) {
    Context *c = context();
    if (!c) return NULL;
    X509 *cert = X509_new();
    X509_NAME *name = cert ? X509_get_subject_name(cert) : NULL;
    EVP_PKEY_CTX *gen = EVP_PKEY_CTX_new_id(EVP_PKEY_EC, NULL);
    EVP_PKEY *pk = NULL;
    int ok = name && gen && EVP_PKEY_keygen_init(gen) == 1 &&
        EVP_PKEY_CTX_set_ec_paramgen_curve_nid(gen, NID_X9_62_prime256v1) == 1 &&
        EVP_PKEY_keygen(gen, &pk) == 1 && X509_set_version(cert, 2) &&
        ASN1_INTEGER_set(X509_get_serialNumber(cert), 1) &&
        X509_gmtime_adj(X509_get_notBefore(cert), -300) &&
        X509_gmtime_adj(X509_get_notAfter(cert), 7 * 86400) &&
        X509_NAME_add_entry_by_txt(name, "CN", MBSTRING_ASC,
            (const unsigned char *)"Ichor temporary host", -1, -1, 0) &&
        X509_set_issuer_name(cert, name) && X509_set_pubkey(cert, pk) &&
        extension(cert, NID_basic_constraints, "critical,CA:FALSE") &&
        extension(cert, NID_key_usage, "critical,digitalSignature") &&
        extension(cert, NID_ext_key_usage, "serverAuth") &&
        extension(cert, NID_subject_alt_name, "DNS:host.ichor.invalid") &&
        X509_sign(cert, pk, EVP_sha256()) > 0 &&
        SSL_CTX_use_certificate(c->ctx, cert) && SSL_CTX_use_PrivateKey(c->ctx, pk);
    int n = ok ? i2d_X509(cert, NULL) : 0;
    ok = n > 0 && (size_t)n <= cap && i2d_X509(cert, &der) == n;
    EVP_PKEY_CTX_free(gen);
    EVP_PKEY_free(pk);
    X509_free(cert);
    if (ok) { *len = (uint32_t)n; return c; }
    ichor_net_context_free(c);
    return NULL;
}

Context *ichor_net_client(const uint8_t *name, size_t n) {
    if (n == 0 || n > 253 || memchr(name, 0, n)) return NULL;
    Context *c = context();
    if (c) {
        memcpy(c->hostname, name, n);
        SSL_CTX_set_verify(c->ctx, SSL_VERIFY_PEER, NULL);
    }
    return c;
}

static int anchor(Context *c, X509 *cert) {
    ERR_clear_error();
    if (X509_STORE_add_cert(SSL_CTX_get_cert_store(c->ctx), cert)) return 1;
    return ERR_GET_REASON(ERR_peek_last_error()) == X509_R_CERT_ALREADY_IN_HASH_TABLE;
}

int32_t ichor_net_roots(Context *c, const uint8_t *in, size_t n) {
    if (!n || n > INT_MAX) return 0;
    BIO *pem = BIO_new_mem_buf(in, (int)n);
    if (!pem) return 0;
    int count = 0;
    X509 *cert;
    while ((cert = PEM_read_bio_X509(pem, NULL, no_password, NULL))) {
        count += anchor(c, cert);
        X509_free(cert);
    }
    BIO_free(pem);
    return count;
}

// A native root store may also contain explicitly distrusted certificates.
int32_t ichor_net_root(Context *c, const uint8_t *in, size_t n, int32_t policy) {
    if (!n || n > INT_MAX) return 0;
    const uint8_t *p = in;
    X509 *cert = d2i_X509(NULL, &p, (long)n);
    if (!cert || p != in + n) { X509_free(cert); return 0; }
    if (policy < 0) {
        if (!c->denied) c->denied = sk_X509_new_null();
        if (c->denied && sk_X509_push(c->denied, cert)) return 1;
        X509_free(cert);
        return 0;
    }
    if (policy == 2 && !c->pinned) {
        if (anchor(c, cert) && X509_VERIFY_PARAM_set_flags(SSL_CTX_get0_param(c->ctx), X509_V_FLAG_PARTIAL_CHAIN)) {
            c->pinned = cert;
            return 1;
        }
        X509_free(cert);
        return 0;
    }
    int ok = (policy == 0 || (X509_check_ca(cert) && X509_check_issued(cert, cert) == X509_V_OK)) &&
             anchor(c, cert);
    X509_free(cert);
    return ok;
}

SSL *ichor_net_begin(Context *c) {
    ERR_clear_error();
    SSL *ssl = SSL_new(c->ctx);
    BIO *in = BIO_new(BIO_s_mem()), *out = BIO_new(BIO_s_mem());
    if (!ssl || !in || !out) {
        BIO_free(in); BIO_free(out); SSL_free(ssl);
        return NULL;
    }
    BIO_set_mem_eof_return(in, -1);
    SSL_set_bio(ssl, in, out);
    if (!c->hostname[0]) {
        // SSL_new owns its reference to SSL_CTX. A server can replace
        // its identity while handshakes using the old one finish.
        SSL_set_accept_state(ssl);
    } else {
        SSL_set_app_data(ssl, c);
        SSL_set_connect_state(ssl);
        X509_VERIFY_PARAM *params = SSL_get0_param(ssl);
        X509_VERIFY_PARAM_set_hostflags(params, X509_CHECK_FLAG_NEVER_CHECK_SUBJECT);
        if (!X509_VERIFY_PARAM_set1_ip_asc(params, c->hostname)) {
            if (!SSL_set1_host(ssl, c->hostname) || !SSL_set_tlsext_host_name(ssl, c->hostname)) {
                SSL_free(ssl); return NULL;
            }
        }
    }
    return ssl;
}

static int verify_chain(SSL *ssl) {
    if (SSL_is_server(ssl)) return 1;
    Context *ctx = SSL_get_app_data(ssl);
    if (!ctx || !ctx->hostname[0]) return 0;
    STACK_OF(X509) *chain = SSL_get0_verified_chain(ssl);
    if (!chain || !sk_X509_num(chain) || SSL_get_verify_result(ssl) != X509_V_OK) return 0;
    if (ctx->pinned && X509_cmp(sk_X509_value(chain, 0), ctx->pinned)) return 0;
    for (size_t i = 0; i < sk_X509_num(chain); i++)
        for (size_t j = 0; j < sk_X509_num(ctx->denied); j++)
            if (!X509_cmp(sk_X509_value(chain, i), sk_X509_value(ctx->denied, j))) return 0;
    return 1;
}

static int failure(SSL *ssl, int result) {
    int err = SSL_get_error(ssl, result);
    if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) return 0;
    if (err == SSL_ERROR_ZERO_RETURN) return -2;
    long reason = SSL_get_verify_result(ssl);
    if (reason == X509_V_ERR_INVALID_CALL) return -1;
    if (reason == X509_V_ERR_HOSTNAME_MISMATCH || reason == X509_V_ERR_IP_ADDRESS_MISMATCH) return -3;
    if (reason == X509_V_ERR_CERT_HAS_EXPIRED || reason == X509_V_ERR_CERT_NOT_YET_VALID) return -4;
    if (reason != X509_V_OK) return -5;
    return -1;
}

// Empty input drives the initial flight and drains buffered records. Neither
// BIO may grow indefinitely when its consumer stops reading.
int32_t ichor_net_read(SSL *ssl, const uint8_t *data, size_t n, uint8_t *out, size_t cap, bool *ready) {
    ERR_clear_error();
    BIO *in = SSL_get_rbio(ssl);
    if (n > 65536 || cap > INT_MAX || BIO_ctrl_pending(in) + n > 196608 ||
        BIO_ctrl_pending(SSL_get_wbio(ssl)) > 131072) return -6;
    if (n && BIO_write(in, data, (int)n) != (int)n) return -1;
    if (!*ready) {
        int r = SSL_do_handshake(ssl);
        if (r != 1) return failure(ssl, r);
        if (!verify_chain(ssl)) return -5;
        *ready = true;
    }
    size_t done = 0;
    while (done < cap) {
        int r = SSL_read(ssl, out + done, (int)(cap - done));
        if (r <= 0) {
            if (!done) return failure(ssl, r);
            break;
        }
        done += (size_t)r;
    }
    return (int32_t)done;
}

int32_t ichor_net_write(SSL *ssl, const uint8_t *in, size_t n, bool rotate) {
    ERR_clear_error();
    if (n > 65536 || BIO_ctrl_pending(SSL_get_wbio(ssl)) > 131072) return -6;
    if (rotate && !SSL_key_update(ssl, SSL_KEY_UPDATE_NOT_REQUESTED)) return -1;
    int r = SSL_write(ssl, in, (int)n);
    return r > 0 ? r : -1;
}

uint32_t ichor_net_pending(SSL *ssl) {
    return (uint32_t)BIO_ctrl_pending(SSL_get_wbio(ssl));
}

int32_t ichor_net_take(SSL *ssl, uint8_t *out, size_t n) {
    BIO *bio = SSL_get_wbio(ssl);
    if (!BIO_ctrl_pending(bio)) return 0;
    if (n > INT_MAX) return -1;
    return BIO_read(bio, out, (int)n);
}

void ichor_net_shutdown(SSL *ssl) {
    ERR_clear_error();
    if (SSL_is_init_finished(ssl)) SSL_shutdown(ssl);
}

void ichor_net_free(SSL *ssl) { SSL_free(ssl); }

