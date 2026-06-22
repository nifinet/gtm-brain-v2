"""The reasoning layer's connection, in one place.

`judge` and `act` are identical whether the brain thinks with Claude or with an
Anthropic-compatible model like GLM-5.2 on Z.ai. The only thing that changes is
the endpoint and the credential, so that decision lives here and nowhere else.

Point it at GLM-5.2 (cheaper, 1M-token context) with three env vars:

    ANTHROPIC_BASE_URL=https://api.z.ai/api/anthropic
    ANTHROPIC_AUTH_TOKEN=your_zai_key      # get one at z.ai/manage-apikey/apikey-list
    GTM_BRAIN_MODEL=glm-5.2                 # or glm-5.2[1m] for the 1M-token window

Point it at Claude with the native key:

    ANTHROPIC_API_KEY=sk-ant-...
    GTM_BRAIN_MODEL=claude-sonnet-4-6

The brain doesn't care which. Same loop, same prompts, same memory.
"""

import os

DEFAULT_MODEL = "claude-sonnet-4-6"


def model_name() -> str:
    """The model the judge and drafter call. Override with GTM_BRAIN_MODEL."""
    return os.environ.get("GTM_BRAIN_MODEL", DEFAULT_MODEL)


def have_key() -> bool:
    """True if any usable credential is set.

    Native Claude uses ANTHROPIC_API_KEY; Z.ai/GLM and most gateways authenticate
    with a bearer token in ANTHROPIC_AUTH_TOKEN. Either one means we can go live;
    without one the brain runs its offline heuristic instead of failing.
    """
    return bool(os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("ANTHROPIC_API_KEY"))


def make_client():
    """Build an Anthropic SDK client pointed at whatever the env describes.

    The SDK already reads these env vars on its own, but we resolve them here so
    the GLM path is explicit and so a stray empty ANTHROPIC_API_KEY can't collide
    with a bearer token (the SDK rejects having both). A bearer token wins when
    present, because that is how the Anthropic-compatible gateways authenticate.
    """
    from anthropic import Anthropic

    kwargs = {}
    base_url = os.environ.get("ANTHROPIC_BASE_URL") or None
    if base_url:
        kwargs["base_url"] = base_url

    auth_token = os.environ.get("ANTHROPIC_AUTH_TOKEN") or None
    api_key = os.environ.get("ANTHROPIC_API_KEY") or None
    if auth_token:
        kwargs["auth_token"] = auth_token       # -> Authorization: Bearer (Z.ai/GLM)
    elif api_key:
        kwargs["api_key"] = api_key             # -> x-api-key (native Claude)

    return Anthropic(**kwargs)
