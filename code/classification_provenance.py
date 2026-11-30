"""Verify saved classifier output bytes before accepting their contents."""

import hashlib


def verify_label_bytes(manifest, content):
    expected = manifest.get("outputs", {}).get("labels", {}).get("sha256")
    if not expected:
        raise ValueError("Classifier manifest has no labels.csv SHA-256; restore a fingerprinted "
                         "run or use the documented verified historical bundle workflow")
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError("labels.csv differs from the classifier run's recorded SHA-256; "
                         "restore the original labels rather than editing the fingerprint")
