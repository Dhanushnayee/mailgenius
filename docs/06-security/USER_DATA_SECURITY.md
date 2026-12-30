# MailGenius AI — User Data, Avatar & Account Security Controls

**Status:** `[IMPLEMENTED — PHASE 06]`  
**Related:** [`AUTHENTICATION_SECURITY.md`](./AUTHENTICATION_SECURITY.md) | [`../ACCOUNT_PRIVACY.md`](../ACCOUNT_PRIVACY.md)

---

## 1. Ownership & Access Isolation

- Every Phase 6 endpoint derives the target record **exclusively from `request.user`** resolved via verified HttpOnly JWT cookies (`CookieJWTAuthentication` + `IsVerifiedActiveUser`).
- No endpoint accepts a user ID path or body parameter to read, modify, stream, export, or delete another user's records.
- Attempting to include `user`, `user_id`, or `id` in PATCH payloads is rejected with HTTP `400`.
- Unauthenticated requests consistently receive HTTP `401`.
- Unsafe cookie-authenticated requests (`POST`, `PATCH`, `DELETE`) without a matching `X-CSRFToken` header are rejected with HTTP `403`.

---

## 2. Privilege Escalation & Mass Assignment Protection

- `User.role` is strictly backend-controlled (`individual` default).
- `UserManager.create_user(role="admin")` raises `ValueError`; only `create_superuser()` or Django Admin staff actions assign administrative roles.
- `_reject_restricted_fields()` explicitly rejects tampering with `role`, `is_staff`, `is_superuser`, `is_active`, `is_email_verified`, `email`, `groups`, `user_permissions`, and `deleted_at`.

---

## 3. Private Profile Picture Upload Security

Avatars are **never** served via public `/media/` static routing. `avatar_service.py` enforces defense in depth:

1. **Extension & MIME allowlists:** `.jpg`, `.jpeg`, `.png`, `.webp` and `image/jpeg`, `image/png`, `image/webp` only. `.svg`, `.gif`, `.html`, scripts, and executables are rejected.
2. **Size limit:** Enforced before full decode (`AVATAR_MAX_SIZE_BYTES = 2 MB` default).
3. **Image decoding & decompression-bomb protection:** Pillow decodes and verifies actual image signatures (`Image.MAX_IMAGE_PIXELS = 16_000_000`), rejecting text/PHP/HTML payloads renamed with `.jpg`.
4. **Full re-encoding & EXIF stripping:** Images are normalized, Lanczos-resized to fit within `512×512`, and re-encoded into clean output buffers — stripping GPS coordinates, camera model, software tags, and trailing junk bytes.
5. **Safe storage keys & path confinement:** Original filenames are discarded entirely. Files are written to `avatars/<user_id>/<uuid4_hex>.<ext>` via Django's `default_storage` (cloud-storage portable). On local filesystem storage, `Path.resolve()` verifies the target stays strictly within `MEDIA_ROOT`.
6. **Authenticated owner-only streaming:** `GET /api/v1/profile/avatar/` verifies key ownership, reads bounded sanitized bytes in a closed context manager, and emits `X-Content-Type-Options: nosniff`, `Cache-Control: private, max-age=300`, and `Content-Disposition: inline`.
7. **Deterministic cleanup:** Uploading a replacement avatar or deleting an avatar/account deletes the superseded file from storage.

---

## 4. Credential & Token Protection

- **Password changes** require verifying the current password, enforce length & complexity rules (`min_length=10` + upper/lower/digit/symbol), reject reusing the current password, store Argon2id hashes, and blacklist all prior SimpleJWT refresh tokens.
- **Email changes** require current password reauthentication, leave `User.email` unchanged until a 6-digit single-use **HMAC-SHA256 hashed OTP** sent to the new address is confirmed within expiry & attempt limits, fail closed (`503`) if no real email provider is configured, and dispatch security notices to the previous email address on both request and completion.
- **Account deletion** uses a password-reauthenticated, 15-minute single-use **HMAC-SHA256 hashed confirmation token** plus exact phrase `"DELETE MY ACCOUNT"`, scrubs PII, removes avatars, blacklists tokens, and clears HttpOnly cookies.
- **Browser storage discipline:** Only non-sensitive UI settings (`mg_theme`, `mg_sidebar_collapsed`) exist in `localStorage`. Zero tokens, passwords, or secrets are stored in browser storage.

---

## 5. Logging, Auditability & Data Redaction

- `core/logging.py` redacts `current_password`, `new_password`, `confirm_password`, `confirmation_token`, `otp`, `token`, `password`, and authorization headers from application logs.
- `audit_service.record_audit_event()` strips blocked credential keys before persisting JSON metadata into immutable `AccountAuditLog` records.
- `AccountAuditLogAdmin`, `EmailChangeRequestAdmin`, and `AccountDeletionRequestAdmin` are strictly read-only in Django Admin and exclude `code_hash`, `token_hash`, and `salt`.
- Dedicated user-scoped DRF throttles guard password change (`10/hour`), avatar mutations (`20/hour`), email change (`5/hour`), data export (`5/hour`), and account deletion (`5/hour`).
