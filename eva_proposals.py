import json
import os
import secrets

from pathlib import Path

from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired
)


KEY_PATH = (
    Path.home()
    / ".config"
    / "moore-family-hub"
    / "eva_proposal_key"
)

MAX_AGE = 1800


def signing_key():

    KEY_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    try:

        with KEY_PATH.open("x") as file:

            os.fchmod(file.fileno(), 0o600)

            file.write(secrets.token_hex(32))

    except FileExistsError:

        pass

    key = KEY_PATH.read_text().strip()

    if len(key) != 64:

        raise RuntimeError(
            "Invalid EVA proposal signing key"
        )

    return key


def serializer():

    return URLSafeTimedSerializer(
        signing_key(),
        salt="moore-family-eva-proposal-v1"
    )


def sign_proposals(actions):

    return serializer().dumps({
        "proposal_id": secrets.token_hex(16),
        "actions": actions
    })


def verify_proposals(token, selected):

    if not isinstance(token, str):

        raise ValueError("Missing signed proposal")

    try:

        proposal = serializer().loads(
            token,
            max_age=MAX_AGE
        )

    except SignatureExpired:

        raise ValueError(
            "Proposal expired. Ask EVA again."
        ) from None

    except BadSignature:

        raise ValueError(
            "Invalid proposal authorization"
        ) from None

    if not isinstance(selected, list) or not selected:

        raise ValueError("No approved actions")

    def canonical(value):

        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":")
        )

    remaining = [
        canonical(action)
        for action in proposal["actions"]
    ]

    for action in selected:

        encoded = canonical(action)

        if encoded not in remaining:

            raise ValueError(
                "An approved action differs from the proposal"
            )

        remaining.remove(encoded)

    return proposal["proposal_id"]
