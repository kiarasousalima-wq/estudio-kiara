"""Privately assemble an Android upgrade using CI code and verified 1.4 media.

The CI APK contains only synthetic media. This tool replaces every Kiara media
entry with the exact bytes of the signed 1.4 APK, then signs with the existing
release identity. Keep the baseline, signing key and password outside Git.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

BASE_SHA256 = "0f43fadea4cbbdbfa65e7759cb67f6b01a6b91c5ab947465791c75f6416188f2"
CERT_SHA256 = "40be774bdcfda4f76fee16a7e8d542e4133fdb46738af3fa3df0014a45ef2804"
MEDIA_PREFIX = "assets/kiara/"
CORE = ("classes.dex", "AndroidManifest.xml", "resources.arsc")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def verify_signature(signer, apk):
    result = subprocess.run(
        ["java", "-jar", str(signer), "verify", "--verbose", "--print-certs", str(apk)],
        check=True, capture_output=True, text=True,
    ).stdout
    require("Verified using v2 scheme (APK Signature Scheme v2): true" in result, "Missing v2 signature")
    require("Verified using v3 scheme (APK Signature Scheme v3): true" in result, "Missing v3 signature")
    match = re.search(r"Signer #1 certificate SHA-256 digest: ([0-9a-f]{64})", result)
    require(match is not None and match.group(1) == CERT_SHA256, "Release certificate changed")


def main():
    p = argparse.ArgumentParser()
    for name in ("ci-apk", "ci-badging", "stable-apk", "stable-report", "tools", "keystore", "password-file", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    require(not a.output.exists(), "Output already exists")
    badging = a.ci_badging.read_text(encoding="utf-8")
    require("name='br.com.kiara.online' versionCode='9' versionName='1.7-conecta-obs'" in badging,
            "Wrong compiled upgrade version")
    require("application-debuggable" not in badging, "Debuggable APK is not a release")
    require(a.password_file.is_file() and a.password_file.stat().st_size <= 128, "Invalid password file")
    require(digest(a.stable_apk.read_bytes()) == BASE_SHA256, "Wrong stable APK")
    report = json.loads(a.stable_report.read_text(encoding="utf-8"))
    require(report["sha256"] == BASE_SHA256 and report["certificate_sha256"] == CERT_SHA256,
            "Baseline report mismatch")
    expected = {entry["path"]: entry["sha256"] for entry in report["entries"]
                if entry["path"].startswith(MEDIA_PREFIX)}
    require(len(expected) == 31, "Expected 31 private media entries")
    signer = a.tools / "apksigner.jar"
    zipalign = a.tools / "zipalign"
    verify_signature(signer, a.stable_apk)

    a.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kiara-sign-", dir=a.output.parent) as temp:
        root = Path(temp)
        repacked, aligned, signed = (root / name for name in ("repacked.apk", "aligned.apk", "signed.apk"))
        with zipfile.ZipFile(a.stable_apk) as old, zipfile.ZipFile(a.ci_apk) as new, \
                zipfile.ZipFile(repacked, "w", allowZip64=False) as target:
            require(old.testzip() is None and new.testzip() is None, "Corrupt input APK")
            private = {n for n in old.namelist() if n.startswith(MEDIA_PREFIX)}
            require(private == set(expected), "Stable media inventory changed")
            require(private == {n for n in new.namelist() if n.startswith(MEDIA_PREFIX)},
                    "CI media inventory changed")
            require(set(CORE) <= set(new.namelist()), "Missing application code")
            for item in new.infolist():
                name = item.filename
                if name.startswith("META-INF/") and name.upper().endswith((".SF", ".RSA", ".DSA", ".EC", "/MANIFEST.MF")):
                    continue
                data = old.read(name) if name in private else new.read(name)
                if name in private:
                    require(digest(data) == expected[name], "Original media mismatch: " + name)
                    if name.endswith((".mp4", ".wav")):
                        item.compress_type = zipfile.ZIP_STORED
                item.extra = b""
                target.writestr(item, data)
        subprocess.run([str(zipalign), "-p", "-f", "4", str(repacked), str(aligned)], check=True)
        subprocess.run([
            "java", "-jar", str(signer), "sign", "--ks", str(a.keystore),
            "--ks-key-alias", "kiara-release",
            "--ks-pass", "file:" + str(a.password_file),
            "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
            "--v3-signing-enabled", "true", "--out", str(signed), str(aligned),
        ], check=True)
        subprocess.run([str(zipalign), "-c", "-p", "4", str(signed)], check=True)
        verify_signature(signer, signed)
        with zipfile.ZipFile(signed) as final, zipfile.ZipFile(a.ci_apk) as new:
            require(final.testzip() is None, "Corrupt signed APK")
            require({n for n in final.namelist() if n.startswith(MEDIA_PREFIX)} == set(expected),
                    "Signed media inventory changed")
            for name, sha in expected.items():
                require(digest(final.read(name)) == sha, "Media changed during signing: " + name)
            for name in CORE:
                require(digest(final.read(name)) == digest(new.read(name)), "Compiled code changed: " + name)
        os.replace(signed, a.output)
    print(json.dumps({
        "file": a.output.name, "bytes": a.output.stat().st_size,
        "sha256": digest(a.output.read_bytes()), "source_stable_sha256": BASE_SHA256,
        "media_entries_preserved": len(expected), "certificate_sha256": CERT_SHA256,
        "signature_v2_v3": True,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
