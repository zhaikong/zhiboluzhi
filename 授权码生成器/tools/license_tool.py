import argparse
import base64
import json
import os
import time
import uuid


APP_ID = "langbocat"


def canonical_json(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def b64decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def generate_keys(out_dir: str) -> tuple[str, str]:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        NoEncryption,
        PrivateFormat,
        PublicFormat,
    )

    os.makedirs(out_dir, exist_ok=True)
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    private_path = os.path.join(out_dir, "license_private.pem")
    public_path = os.path.join(out_dir, "license_public.pem")

    with open(private_path, "wb") as f:
        f.write(
            private_key.private_bytes(
                encoding=Encoding.PEM,
                format=PrivateFormat.PKCS8,
                encryption_algorithm=NoEncryption(),
            )
        )

    with open(public_path, "wb") as f:
        f.write(
            public_key.public_bytes(
                encoding=Encoding.PEM,
                format=PublicFormat.SubjectPublicKeyInfo,
            )
        )

    return private_path, public_path


def load_private_key(private_key_path: str):
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    with open(private_key_path, "rb") as f:
        return load_pem_private_key(f.read(), password=None)


def issue_license(private_key_path: str, device_code: str, days: int, app_id: str, license_id: str | None) -> dict:
    private_key = load_private_key(private_key_path)
    issued_at = int(time.time())
    expires_at = issued_at + days * 24 * 60 * 60
    license_id = license_id or str(uuid.uuid4())

    payload = {
        "app_id": app_id,
        "license_id": license_id,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "device": device_code,
        "features": ["recording"],
    }

    signature = private_key.sign(canonical_json(payload))
    return {
        "payload": payload,
        "signature": b64encode(signature),
    }


def write_license(license_data: dict, out_path: str | None) -> None:
    license_json = json.dumps(license_data, ensure_ascii=False, indent=2)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(license_json)
    else:
        print(license_json)

    activation_code = b64encode(license_json.encode("utf-8"))
    print("\nActivation Code:\n" + activation_code)


def main() -> None:
    parser = argparse.ArgumentParser(description="LangboCat license tool")
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen_keys = subparsers.add_parser("gen-keys", help="Generate Ed25519 key pair")
    gen_keys.add_argument("--out-dir", default="keys", help="Output directory")

    issue = subparsers.add_parser("issue", help="Issue a license")
    issue.add_argument("--private-key", required=True, help="Path to private key PEM")
    issue.add_argument("--device", required=True, help="Device code")
    issue.add_argument("--days", type=int, default=365, help="License duration in days")
    issue.add_argument("--app-id", default=APP_ID, help="Application ID")
    issue.add_argument("--license-id", default=None, help="License ID (uuid)")
    issue.add_argument("--out", default=None, help="Output license file path")

    args = parser.parse_args()

    if args.command == "gen-keys":
        private_path, public_path = generate_keys(args.out_dir)
        print(f"Private key: {private_path}")
        print(f"Public key: {public_path}")
        return

    if args.command == "issue":
        license_data = issue_license(
            private_key_path=args.private_key,
            device_code=args.device,
            days=args.days,
            app_id=args.app_id,
            license_id=args.license_id,
        )
        write_license(license_data, args.out)


if __name__ == "__main__":
    main()
